//! A parallel run (`RUN-08`): one run of a singleplayer selection spread over up to eight worker
//! sessions of one setup, `w1` to `wn`, started as the machine's memory allows (`ENV-02`). Each
//! check execution goes, in the order of `RUN-03`, to the next worker that is free, which runs it
//! as `P-05` does on its own session; the run writes one result file.

use std::collections::{BTreeMap, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime};

use serde_json::{Value, json};
use shakedown_protocol::result::{
    self, CheckExecution, Memory, NotRun, Reason, ResultFile, Run, SCHEMA, Selection, Session as RSession,
    Setup as RSetup, Summary, repeat_summaries,
};
use shakedown_protocol::time;
use tokio::sync::mpsc;

use super::Runner;
use super::run::{self, Control, Executed};
use super::session::{self, Session, SessionState};
use crate::checks::{self, CheckRef};
use crate::config::Mode;
use crate::error::CliError;
use crate::wire::{ParallelSpec, Request};

/// The fewest and most workers a parallel run takes (`RUN-08`).
pub const WORKERS: std::ops::RangeInclusive<u32> = 2..=8;
/// The memory a parallel run leaves free (`ENV-02`).
pub const RESERVE: u64 = 2 << 30;
const GB: f64 = (1u64 << 30) as f64;

/// The workers of the parallel run going, as `status` shows them and as the result file names
/// them.
pub struct Parallel {
    pub run_id: String,
    slots: Mutex<Vec<Slot>>,
}

#[derive(Default)]
struct Slot {
    name: String,
    session: Option<Arc<Session>>,
    /// `not-started`, `starting`, `running`, `finished`, `failed` or `broken`.
    state: &'static str,
    reason: Option<String>,
    executions: u32,
    check: Option<String>,
    machines: Vec<result::Machine>,
    logs: BTreeMap<String, String>,
}

impl Parallel {
    fn new(run_id: &str, n: u32) -> Parallel {
        Parallel {
            run_id: run_id.into(),
            slots: Mutex::new(
                (1..=n)
                    .map(|i| Slot {
                        name: format!("w{i}"),
                        state: "not-started",
                        ..Slot::default()
                    })
                    .collect(),
            ),
        }
    }

    /// The worker session whose id is `id`, for the hello of its game's extension.
    pub fn session(&self, id: &str) -> Option<Arc<Session>> {
        self.slots
            .lock()
            .unwrap()
            .iter()
            .filter_map(|s| s.session.clone())
            .find(|s| s.id == id)
    }

    /// `status`'s `workers`: each worker's name, session id and state, the check it runs and its
    /// `p1` (`RUN-08`).
    pub fn view(&self) -> Value {
        let slots = self.slots.lock().unwrap();
        json!(
            slots
                .iter()
                .map(|s| {
                    let state = match (&s.session, s.state) {
                        (Some(session), "starting" | "running") => session.state().as_str(),
                        (_, state) => state,
                    };
                    json!({
                        "name": s.name,
                        "session_id": s.session.as_ref().map(|x| x.id.clone()),
                        "state": state,
                        "check_id": s.check,
                        "p1": s.session.as_ref().and_then(|x| x.machine("p1")),
                    })
                })
                .collect::<Vec<_>>()
        )
    }

    fn with<T>(&self, i: usize, f: impl FnOnce(&mut Slot) -> T) -> T {
        f(&mut self.slots.lock().unwrap()[i])
    }
}

/// The refusal of a request that names the one session or one of its machines, or would start or
/// run another, while a parallel run's workers run (`SES-02`, `RUN-08`, `DEF-42`).
pub fn refuse(p: &Parallel, request: &Request) -> Option<CliError> {
    let what = match request {
        Request::SessionStart { .. } => "start a session",
        Request::Run { .. } => "start another run",
        Request::SessionStop => "stop a session",
        Request::Reset => "reset",
        Request::Reload { .. } => "reload",
        Request::Exec { .. } => "run code on a machine",
        Request::Wait { .. } => "wait on a machine",
        Request::Expect { .. } => "try an assertion on a machine",
        Request::Inspect { .. } => "inspect a machine",
        Request::Logs { .. } => "read a machine's logs",
        Request::Errors { .. } => "list a session's script errors",
        _ => return None,
    };
    let tag = match request {
        Request::SessionStart { .. } | Request::Run { .. } => "session-exists",
        _ => "session-busy",
    };
    Some(
        CliError::not_now(format!(
            "Parallel run {} runs its workers, so Shakedown cannot {what} now: each worker is a session of its own, and none can be asked while the run runs. Wait for the run to end, or stop it with `shakedown run stop`; the run's result file holds every worker's logs and script errors.",
            p.run_id
        ))
        .tag(tag),
    )
}

/// The refusal of a parallel run's options before any game starts (`RUN-08`): `n` out of 2 to 8,
/// no setup, a dedicated setup, or a run over every setup.
pub fn check_options(parallel: u32, setup: Option<&crate::wire::SetupSpec>, each_setup: bool) -> Result<(), CliError> {
    if each_setup {
        return Err(CliError::wrong(
            "A parallel run takes one singleplayer setup, so --parallel does not go with --each-setup. Give --setup <a singleplayer setup>, or leave --parallel out.",
        )
        .tag("bad-arguments"));
    }
    if !WORKERS.contains(&parallel) {
        return Err(CliError::wrong(format!(
            "--parallel {parallel} is out of range: a parallel run takes 2 to 8 workers. Give a number from 2 to 8, or leave --parallel out to run on one game."
        ))
        .tag("bad-arguments"));
    }
    let Some(spec) = setup else {
        return Err(CliError::wrong(
            "A parallel run starts its own workers, so --parallel needs --setup <a singleplayer setup>. Give --setup, or leave --parallel out to run against the running session.",
        )
        .tag("bad-arguments"));
    };
    if spec.setup.mode != Mode::Singleplayer {
        return Err(CliError::wrong(format!(
            "Setup {} is dedicated, and a parallel run takes a singleplayer setup. Give --setup <a singleplayer setup>, or leave --parallel out to run it on one session.",
            spec.setup.name
        ))
        .tag("bad-arguments"));
    }
    Ok(())
}

/// How many more games fit in `free` bytes of free memory beside `w1`, each counted at `game`, the
/// working set of `w1`'s game at ready, plus a quarter, with `RESERVE` left free (`ENV-02`).
pub fn fits(free: u64, game: u64) -> u32 {
    let per = game + game / 4;
    if per == 0 {
        return 0;
    }
    u32::try_from(free.saturating_sub(RESERVE) / per).unwrap_or(u32::MAX)
}

/// What `ENV-02` read and decided, in the result file's shape.
pub fn memory(free: u64, game: u64) -> Memory {
    let round2 = |x: f64| (x * 100.0).round() / 100.0;
    Memory {
        free_gb: round2(free as f64 / GB),
        game_gb: round2(game as f64 / GB),
        per_game_gb: round2((game + game / 4) as f64 / GB),
        reserve_gb: round2(RESERVE as f64 / GB),
        fits: fits(free, game),
    }
}

/// The lines a parallel run prints once `w1` is ready (`ENV-02`): what it read, and the workers it
/// starts, or why it starts fewer than asked.
pub fn memory_lines(asked: u32, m: &Memory) -> Vec<String> {
    let more = m.fits.min(asked - 1);
    let mut lines = vec![format!(
        "w1's game holds {:.2} GB at ready; the machine has {:.2} GB free, room for {} more {} at {:.2} GB each with {:.0} GB left free",
        m.game_gb,
        m.free_gb,
        m.fits,
        if m.fits == 1 { "game" } else { "games" },
        m.per_game_gb,
        m.reserve_gb
    )];
    if more + 1 < asked {
        lines.push(format!(
            "{} of {asked} workers start: the machine holds no more ({:.2} GB free, {:.2} GB for one game)",
            more + 1,
            m.free_gb,
            m.game_gb
        ));
    }
    match more {
        0 => lines.push("the run runs on w1 alone".into()),
        1 => lines.push("starting w2".into()),
        _ => lines.push(format!("starting w2 to w{}", more + 1)),
    }
    lines
}

/// The runner ceiling of a parallel run (`RUN-06`, `RUN-08`): the sum of its executions'
/// timeouts divided by the workers, plus the longest timeout, plus 60 s.
pub fn ceiling(timeouts: &[u64], workers: u32) -> Duration {
    let sum: u64 = timeouts.iter().sum();
    let longest = timeouts.iter().copied().max().unwrap_or(0);
    Duration::from_secs_f64(sum as f64 / workers.max(1) as f64) + Duration::from_secs(longest) + run::CEILING_MARGIN
}

/// The selection a parallel run is given, as `Request::Run` carries it.
pub struct Selected {
    pub setups: Vec<String>,
    pub checks: Vec<CheckRef>,
    pub ids: Vec<String>,
    pub tags: Vec<String>,
    pub run_id: Option<String>,
    pub repeat: u32,
    pub slow_step: f64,
}

/// One execution in the queue: its place in the run's order, its check and its repeat.
#[derive(Debug, Clone, PartialEq)]
pub struct Item {
    pub index: usize,
    pub check: CheckRef,
    pub repeat: u32,
}

/// The run's executions in the order of `RUN-03`, each check `repeat` times in a row (`OUT-02`),
/// each with its repeat number.
pub fn queue(checks: &[CheckRef], repeat: u32) -> VecDeque<Item> {
    let mut times: BTreeMap<String, u32> = BTreeMap::new();
    checks
        .iter()
        .flat_map(|c| std::iter::repeat_n(c, repeat.max(1) as usize))
        .enumerate()
        .map(|(index, c)| {
            let n = times.entry(c.id.clone()).or_insert(0);
            *n += 1;
            Item {
                index,
                check: c.clone(),
                repeat: *n,
            }
        })
        .collect()
}

/// What the workers tell the run as they go.
enum Msg {
    Progress(String),
    Ran(usize, Box<CheckExecution>),
    NotRun(NotRun, usize),
}

/// What every worker shares.
struct Ctx {
    runner: Arc<Runner>,
    parallel: Arc<Parallel>,
    run_id: String,
    folder: PathBuf,
    setups: Vec<String>,
    control: Arc<Control>,
    deadline: tokio::time::Instant,
    ceiling: Duration,
    repeated: bool,
    slow_step: f64,
    queue: Arc<Mutex<VecDeque<Item>>>,
    /// The number of the next execution handed out, for its folder `checks/<n>/`.
    handed: AtomicUsize,
    started: SystemTime,
    tx: mpsc::UnboundedSender<Msg>,
}

/// `run --parallel` and `run_start` with `parallel` (`RUN-08`, `ENV-02`): starts `w1`, measures
/// it, starts as many more workers as fit while `w1` runs executions, runs the queue over every
/// worker, stops each, and writes the run's one result file. A refusal before any game starts is
/// an error; everything after is in the result.
#[allow(clippy::too_many_arguments)]
pub async fn run(
    runner: &Arc<Runner>,
    project: PathBuf,
    spec: ParallelSpec,
    sel: Selected,
    started: &(dyn Fn(String, usize) + Sync),
    emit: &(dyn Fn(Value, String) + Sync),
    progress: &(dyn Fn(String) + Sync),
) -> Result<Value, CliError> {
    check_options(spec.workers, Some(&spec.spec), false)?;
    if let Some(s) = runner.session() {
        return Err(CliError::not_now(format!(
            "A session runs already: {} of setup {}, and a parallel run starts its own workers. Stop it with `shakedown session stop`, or run against it without --parallel.",
            s.id, s.spec.setup.name
        ))
        .tag("session-exists"));
    }
    let run_id = sel.run_id.clone().unwrap_or_else(|| run::new_run_id(runner));
    let parallel = Arc::new(Parallel::new(&run_id, spec.workers));
    {
        let mut slot = runner.parallel.lock().unwrap();
        if slot.is_some() {
            return Err(CliError::not_now(
                "Another parallel run runs its workers. Wait for it to end, or stop it with `shakedown run stop`.",
            )
            .tag("session-exists"));
        }
        *slot = Some(Arc::clone(&parallel));
    }
    let total = sel.checks.len() * sel.repeat.max(1) as usize;
    *runner.progress.lock().unwrap() = Some(run::progress_value(&run_id, 0, total, None));
    let answer = drive(runner, project, spec, sel, &run_id, &parallel, started, emit, progress).await;
    // Every worker is stopped, whatever happened (STP-02).
    let left: Vec<Arc<Session>> = parallel
        .slots
        .lock()
        .unwrap()
        .iter()
        .filter_map(|s| s.session.clone())
        .collect();
    for s in left {
        if !matches!(s.state(), SessionState::Stopped | SessionState::Failed) {
            s.stop(runner).await;
        }
    }
    *runner.parallel.lock().unwrap() = None;
    *runner.progress.lock().unwrap() = None;
    answer
}

#[allow(clippy::too_many_arguments)]
async fn drive(
    runner: &Arc<Runner>,
    project: PathBuf,
    spec: ParallelSpec,
    sel: Selected,
    run_id: &str,
    parallel: &Arc<Parallel>,
    started: &(dyn Fn(String, usize) + Sync),
    emit: &(dyn Fn(Value, String) + Sync),
    progress: &(dyn Fn(String) + Sync),
) -> Result<Value, CliError> {
    let asked = spec.workers;
    let setup = spec.spec.setup.clone();
    let control = run::control(runner, run_id);
    let clock = Instant::now();
    let begun = SystemTime::now();
    let folder = run::run_folder(&project, run_id)?;
    let order: Vec<String> = sel.checks.iter().map(|c| c.id.clone()).collect();
    let items = queue(&sel.checks, sel.repeat);
    let total = items.len();
    runner.log(&format!(
        "parallel run {run_id}: {total} executions over up to {asked} workers"
    ));
    progress(format!("parallel run {run_id}: starting w1 of {asked} workers"));
    // w1 alone first: a refusal of the environment (SES-03, ENV-01) refuses the run.
    let w1 = start_worker(runner, parallel, 0, &project, &spec, progress).await?;
    started(run_id.to_string(), total);
    let (tx, mut rx) = mpsc::unbounded_channel::<Msg>();
    let mut memory_read = None;
    let mut workers = 0u32;
    let timeouts: Vec<u64> = items
        .iter()
        .filter_map(|i| {
            let text = std::fs::read_to_string(&i.check.path).ok()?;
            let h = checks::parse_header_in(&text, Some(&sel.setups)).ok()?;
            h.setups
                .as_ref()
                .is_none_or(|s| s.contains(&setup.name))
                .then_some(h.timeout_s)
        })
        .collect();
    let mut to_start = 0u32;
    if let Some(w1) = &w1 {
        let game = w1.machine_pid("p1").and_then(crate::win::working_set);
        let free = crate::win::free_memory();
        let m = match (free, game) {
            (Some(free), Some(game)) => memory(free, game),
            _ => {
                progress("w1 is ready, but the machine's free memory or its game's working set could not be read, so the run runs on w1 alone".into());
                Memory {
                    free_gb: 0.0,
                    game_gb: 0.0,
                    per_game_gb: 0.0,
                    reserve_gb: RESERVE as f64 / GB,
                    fits: 0,
                }
            }
        };
        if free.is_some() && game.is_some() {
            for line in memory_lines(asked, &m) {
                progress(line);
            }
        }
        runner.log(&format!(
            "parallel run {run_id}: w1 ready; {:.2} GB free, its game {:.2} GB, room for {} more",
            m.free_gb, m.game_gb, m.fits
        ));
        to_start = m.fits.min(asked - 1);
        memory_read = Some(m);
        workers = 1 + to_start;
    }
    let reason_not_started = |i: usize| -> String {
        match &memory_read {
            None => "w1 did not start, so the run measured no game and started no other worker".into(),
            Some(m) if i as u32 > to_start => format!(
                "the machine's free memory holds no more: {:.2} GB free once w1 was ready, {:.2} GB counted for each further game, {:.0} GB left free",
                m.free_gb, m.per_game_gb, m.reserve_gb
            ),
            Some(_) => "the run was stopped before it started".into(),
        }
    };
    for i in 1..asked as usize {
        if i as u32 > to_start || w1.is_none() {
            let why = reason_not_started(i);
            parallel.with(i, |s| s.reason = Some(why));
        }
    }
    let left = Arc::new(Mutex::new(items));
    let ctx = Arc::new(Ctx {
        runner: Arc::clone(runner),
        parallel: Arc::clone(parallel),
        run_id: run_id.to_string(),
        folder: folder.clone(),
        setups: sel.setups.clone(),
        control: Arc::clone(&control),
        deadline: tokio::time::Instant::now() + ceiling(&timeouts, workers),
        ceiling: ceiling(&timeouts, workers),
        repeated: sel.repeat > 1,
        slow_step: sel.slow_step,
        queue: Arc::clone(&left),
        handed: AtomicUsize::new(0),
        started: begun,
        tx,
    });
    let mut tasks = Vec::new();
    if let Some(w1) = w1 {
        tasks.push(tokio::spawn(work(Arc::clone(&ctx), 0, w1)));
        for i in 1..=to_start as usize {
            let ctx = Arc::clone(&ctx);
            let project = project.clone();
            let spec = spec.clone();
            tasks.push(tokio::spawn(async move {
                if ctx.control.reason().is_some() {
                    let why = "the run was stopped before it started".to_string();
                    ctx.parallel.with(i, |s| s.reason = Some(why));
                    return;
                }
                let tx = ctx.tx.clone();
                let say = move |line: String| {
                    let _ = tx.send(Msg::Progress(line));
                };
                if let Ok(Some(session)) = start_worker(&ctx.runner, &ctx.parallel, i, &project, &spec, &say).await {
                    work(Arc::clone(&ctx), i, session).await;
                }
            }));
        }
    }
    // The channel closes once every worker task has ended and dropped its sender.
    let watcher = {
        let ctx = Arc::clone(&ctx);
        tokio::spawn(async move {
            for t in tasks {
                let _ = t.await;
            }
            drop(ctx);
        })
    };
    let mut executions: Vec<(usize, CheckExecution)> = Vec::new();
    let mut not_run: Vec<(usize, NotRun)> = Vec::new();
    drop(ctx);
    while let Some(msg) = rx.recv().await {
        match msg {
            Msg::Progress(line) => progress(line),
            Msg::Ran(n, e) => {
                emit(run::outcome_line(&e, &setup.name), run::outcome_text(&e));
                executions.push((n, *e));
                let done = executions.len() + not_run.len();
                if let Some(p) = runner.progress.lock().unwrap().as_mut() {
                    p["done"] = json!(done);
                }
            }
            Msg::NotRun(entry, index) => not_run.push((index, entry)),
        }
    }
    let _ = watcher.await;
    // Every worker has ended: what is left in the queue was not run.
    let ctx_queue: Vec<Item> = left.lock().unwrap().drain(..).collect();
    let slots_end: Vec<(&'static str, Option<String>)> = parallel
        .slots
        .lock()
        .unwrap()
        .iter()
        .map(|s| (s.state, s.reason.clone()))
        .collect();
    let stopped = control.reason();
    let (kind, message) = match stopped {
        Some(_) => ("run-stopped", None),
        None if slots_end.iter().any(|(s, _)| *s == "broken") => (
            "session-broken",
            slots_end
                .iter()
                .rev()
                .find(|(s, _)| *s == "broken")
                .and_then(|(_, r)| r.clone()),
        ),
        None => (
            "session-failed",
            slots_end
                .iter()
                .find(|(s, _)| *s == "failed")
                .and_then(|(_, r)| r.clone()),
        ),
    };
    for item in ctx_queue {
        not_run.push((
            item.index,
            NotRun {
                check_id: item.check.id.clone(),
                repeat: item.repeat,
                reason: kind.into(),
                message: message.clone(),
            },
        ));
    }
    executions.sort_by_key(|(n, _)| *n);
    not_run.sort_by_key(|(i, _)| *i);
    let executions: Vec<CheckExecution> = executions.into_iter().map(|(_, e)| e).collect();
    let not_run: Vec<NotRun> = not_run.into_iter().map(|(_, n)| n).collect();
    if let Some(reason) = stopped {
        runner.log(&format!("parallel run {run_id}: stopped, {reason}"));
    }
    let workers_end: Vec<result::Worker> = parallel
        .slots
        .lock()
        .unwrap()
        .iter_mut()
        .map(|s| result::Worker {
            name: s.name.clone(),
            session_id: s.session.as_ref().map(|x| x.id.clone()),
            state: match s.state {
                "starting" | "running" => "finished",
                other => other,
            }
            .into(),
            reason: if matches!(s.state, "finished" | "running" | "starting") {
                None
            } else {
                s.reason.clone()
            },
            executions: s.executions,
            machines: std::mem::take(&mut s.machines),
            logs: std::mem::take(&mut s.logs),
        })
        .collect();
    let result = ResultFile {
        schema: SCHEMA.into(),
        framework_version: shakedown_protocol::VERSION.into(),
        run: Run {
            id: run_id.to_string(),
            state: if stopped.is_some() { "stopped" } else { "finished" }.into(),
            started_at: time::format_system_time(begun),
            ended_at: time::now(),
            duration_s: run::round3(clock.elapsed().as_secs_f64()),
            selection: Selection {
                ids: sel.ids,
                tags: sel.tags,
            },
            repeat: sel.repeat.max(1),
            slow_step_s: sel.slow_step,
            stopped_reason: stopped.map(String::from),
        },
        session: RSession {
            id: None,
            setup: RSetup {
                name: setup.name.clone(),
                mode: setup.mode.as_str().into(),
                clients: setup.clients,
                headless: setup.headless,
                world: setup.world.clone(),
                mods: setup.mods.clone(),
            },
            machines: vec![],
        },
        summary: Summary::of(&executions, not_run.len()),
        repeats: (sel.repeat > 1).then(|| repeat_summaries(&order, &executions, &not_run)),
        checks: executions,
        not_run,
        reloads: vec![],
        logs: BTreeMap::new(),
        parallel: Some(result::Parallel {
            asked,
            started: workers_end
                .iter()
                .filter(|w| matches!(w.state.as_str(), "finished" | "broken"))
                .count() as u32,
            memory: memory_read,
            workers: workers_end,
        }),
    };
    let answer = write(runner, &control, &folder, &result)?;
    runner.log(&format!(
        "parallel run {run_id}: done, {}",
        folder.join("result.json").display()
    ));
    Ok(answer)
}

fn write(runner: &Runner, control: &Control, folder: &Path, result: &ResultFile) -> Result<Value, CliError> {
    run::write_result(runner, control, folder, result)
}

/// Starts worker `i` (`w1` is 0) and returns its session once `ready`, or `None` when its start
/// failed, with the reason in its slot. A refusal before any process starts is an error.
async fn start_worker(
    runner: &Arc<Runner>,
    parallel: &Arc<Parallel>,
    i: usize,
    project: &Path,
    spec: &ParallelSpec,
    progress: &(dyn Fn(String) + Sync),
) -> Result<Option<Arc<Session>>, CliError> {
    let name = format!("w{}", i + 1);
    parallel.with(i, |s| s.state = "starting");
    let register = |session: Arc<Session>| parallel.with(i, |s| s.session = Some(session));
    let started = session::start_as(
        runner,
        project.to_path_buf(),
        spec.spec.clone(),
        progress,
        Some(&name),
        &register,
    )
    .await;
    let session = match started {
        Ok(s) => s,
        Err(e) => {
            let why = e.message.clone();
            parallel.with(i, |s| {
                s.state = "failed";
                s.reason = Some(why.clone());
            });
            progress(format!("{name} did not start: {why}"));
            return if i == 0 { Err(e) } else { Ok(None) };
        }
    };
    if session.state() != SessionState::Ready {
        let why = session.view()["reason"]["message"]
            .as_str()
            .unwrap_or("its start failed")
            .to_string();
        parallel.with(i, |s| {
            s.state = "failed";
            s.reason = Some(why.clone());
        });
        progress(format!("{name} did not start, the run goes on without it: {why}"));
        runner.log(&format!("{} {name}: did not start: {why}", parallel.run_id));
        return Ok(None);
    }
    parallel.with(i, |s| s.state = "running");
    progress(format!("{name} is ready: session {}", session.id));
    Ok(Some(session))
}

/// One worker: takes the next execution until the queue is empty, the run stops or its session
/// breaks, then cuts its logs out and stops its session.
async fn work(ctx: Arc<Ctx>, i: usize, session: Arc<Session>) {
    let name = format!("w{}", i + 1);
    let runner = &ctx.runner;
    session.transition(SessionState::Ready, SessionState::Running);
    run::mark(&session, &ctx.run_id, "start", "").await;
    loop {
        if tokio::time::Instant::now() >= ctx.deadline {
            ctx.control.request(run::RUN_CEILING);
        }
        if ctx.control.reason().is_some() || session.state() == SessionState::Broken {
            break;
        }
        let Some(item) = ctx.queue.lock().unwrap().pop_front() else {
            break;
        };
        let n = ctx.handed.fetch_add(1, Ordering::SeqCst) + 1;
        ctx.parallel.with(i, |s| s.check = Some(item.check.id.clone()));
        if let Some(p) = runner.progress.lock().unwrap().as_mut() {
            p["current_check"] = json!(item.check.id);
        }
        let executed = run::execute_check(
            runner,
            &session,
            &ctx.run_id,
            &ctx.folder,
            n,
            &item.check,
            &ctx.setups,
            &ctx.control,
            (ctx.deadline, ctx.ceiling),
            (ctx.repeated, ctx.slow_step),
        )
        .await;
        ctx.parallel.with(i, |s| s.check = None);
        let mut execution = match executed {
            Executed::Ran(e) => *e,
            Executed::NotRun("setup") => {
                let entry = NotRun {
                    check_id: item.check.id.clone(),
                    repeat: item.repeat,
                    reason: "setup".into(),
                    message: None,
                };
                let _ = ctx.tx.send(Msg::NotRun(entry, item.index));
                continue;
            }
            // Broken before the check began: the execution goes back to the others.
            Executed::NotRun(_) => {
                ctx.queue.lock().unwrap().push_front(item);
                break;
            }
        };
        if execution.reason.as_ref().is_some_and(|r| r.kind == "session-broken") {
            ctx.queue.lock().unwrap().push_front(item);
            break;
        }
        execution.repeat = item.repeat;
        in_parallel(&mut execution, &name);
        ctx.parallel.with(i, |s| s.executions += 1);
        let _ = ctx.tx.send(Msg::Ran(n, Box::new(execution)));
    }
    let broken = session.state() == SessionState::Broken;
    if broken {
        let why = session.broken_reason();
        let _ = ctx
            .tx
            .send(Msg::Progress(format!("{name} broke and takes no further check: {why}")));
        runner.log(&format!("{} {name}: broken: {why}", ctx.run_id));
        ctx.parallel.with(i, |s| {
            s.state = "broken";
            s.reason = Some(why);
        });
    } else {
        ctx.parallel.with(i, |s| s.state = "finished");
    }
    // The worker's logs for the run, and its machines as the result file lists them (RES-02).
    run::mark(&session, &ctx.run_id, "end", "").await;
    let mut logs = BTreeMap::new();
    for machine in session.machine_names() {
        let rel = format!("logs/{name}/{machine}.log");
        if let Some((_, rel)) = run::excerpt(runner, &session, &machine, &ctx.run_id, &ctx.folder, &rel).await {
            logs.insert(machine, rel);
        }
    }
    for machine in session.machine_names() {
        if session.is_lost(&machine) {
            session.settled(&machine).await;
        }
    }
    let mut machines = session.result_machines(ctx.started);
    for m in machines.iter_mut() {
        if let Some(lost) = m.lost.as_mut() {
            let found: Vec<PathBuf> = lost.dumps.iter().map(PathBuf::from).collect();
            lost.dumps = run::copy_dumps(&ctx.folder, &session.dumps_folder(&m.name), &found);
        }
    }
    ctx.parallel.with(i, |s| {
        s.machines = machines;
        s.logs = logs;
    });
    session.stop(runner).await;
    let _ = ctx.tx.send(Msg::Progress(format!("{name} stopped")));
}

/// What a parallel run makes of an execution (`RUN-08`): it names its worker, its reason says
/// which worker it concerns, and a hand over, which needs a session that stays up, ends it
/// `fail` / `check-error`.
pub fn in_parallel(execution: &mut CheckExecution, worker: &str) {
    if execution.handed_over.take().is_some() {
        execution.outcome = "fail".into();
        execution.reason = Some(Reason {
            kind: "check-error".into(),
            message: "The check called skd_fnc_handOver, and a hand over needs a run without --parallel: every worker of a parallel run is stopped at its end, so no session stays up for a person. Run this check without --parallel.".into(),
            machine: Some("p1".into()),
            at: time::now(),
        });
    }
    if let Some(r) = execution.reason.as_mut() {
        r.message = format!("On worker {worker}: {}", r.message);
        if r.message.contains("`shakedown session stop`") {
            r.message.push_str(
                " In a parallel run the run stops a broken worker itself, so nothing is left to reload or stop.",
            );
        }
    }
    execution.worker = Some(worker.into());
}

#[cfg(test)]
mod tests {
    use super::*;

    const G: u64 = 1 << 30;

    /// `US-110`, `ENV-02`: the workers that fit are counted at the working set of `w1`'s game
    /// plus a quarter, with 2 GB left free.
    #[test]
    fn us_110_env_02_the_games_that_fit_are_counted_at_w1_plus_a_quarter_with_2_gb_free() {
        // 2 GB a game is 2.5 GB counted: 9.5 GB free leaves 7.5 GB, room for 3.
        assert_eq!(fits(9 * G + G / 2, 2 * G), 3);
        // Just under the room for one more.
        assert_eq!(fits(2 * G + 5 * G / 2 - 1, 2 * G), 0);
        assert_eq!(fits(2 * G + 5 * G / 2, 2 * G), 1);
        // Less free than the reserve holds no game, and an unread working set none.
        assert_eq!(fits(G, 2 * G), 0);
        assert_eq!(fits(10 * G, 0), 0);
        let m = memory(9 * G + G / 2, 2 * G);
        assert_eq!(
            (m.free_gb, m.game_gb, m.per_game_gb, m.reserve_gb, m.fits),
            (9.5, 2.0, 2.5, 2.0, 3)
        );
    }

    /// `US-110`: when fewer workers fit than asked, the run's lines give the workers started of
    /// those asked, the free memory, the working set of one game and that the machine holds no
    /// more; when only `w1` fits, that the run runs on `w1` alone.
    #[test]
    fn us_110_env_02_the_lines_name_the_workers_started_the_memory_and_that_no_more_fit() {
        let lines = memory_lines(8, &memory(9 * G + G / 2, 2 * G)).join("\n");
        for part in [
            "w1's game holds 2.00 GB at ready",
            "9.50 GB free",
            "room for 3 more games at 2.50 GB each with 2 GB left free",
            "4 of 8 workers start: the machine holds no more (9.50 GB free, 2.00 GB for one game)",
            "starting w2 to w4",
        ] {
            assert!(lines.contains(part), "{part}:\n{lines}");
        }
        let lines = memory_lines(3, &memory(3 * G, 2 * G)).join("\n");
        assert!(
            lines.contains("1 of 3 workers start: the machine holds no more"),
            "{lines}"
        );
        assert!(lines.contains("the run runs on w1 alone"), "{lines}");
        // Room for more than asked: no line about the machine holding no more.
        let lines = memory_lines(2, &memory(12 * G, 2 * G)).join("\n");
        assert!(
            !lines.contains("holds no more") && lines.contains("starting w2\n") || lines.ends_with("starting w2"),
            "{lines}"
        );
    }

    /// `US-108`, `RUN-08`, `RUN-03`: the queue holds each execution in the selection's order, a
    /// repeated check its repeats in a row with their numbers, an id given twice twice.
    #[test]
    fn us_108_run_08_the_queue_is_in_run_03_order_with_each_repeat_numbered() {
        let c = |id: &str| CheckRef {
            id: id.into(),
            path: PathBuf::from(format!("{id}.sqf")),
        };
        let q: Vec<(usize, String, u32)> = queue(&[c("a"), c("b"), c("a")], 2)
            .into_iter()
            .map(|i| (i.index, i.check.id, i.repeat))
            .collect();
        let want: Vec<(usize, String, u32)> = [("a", 1), ("a", 2), ("b", 1), ("b", 2), ("a", 3), ("a", 4)]
            .iter()
            .enumerate()
            .map(|(n, (id, r))| (n, id.to_string(), *r))
            .collect();
        assert_eq!(q, want);
    }

    /// `RUN-08`, `RUN-06`: the ceiling of a parallel run is the sum of the timeouts divided by the
    /// workers, plus the longest timeout, plus 60 s.
    #[test]
    fn run_08_run_06_the_ceiling_divides_the_timeouts_by_the_workers() {
        assert_eq!(ceiling(&[60, 60, 60, 120], 3), Duration::from_secs(100 + 120 + 60));
        assert_eq!(ceiling(&[], 4), Duration::from_secs(60));
    }

    fn spec(mode: &str) -> crate::wire::SetupSpec {
        let toml = format!(
            "game = 'C:\\\\Arma 3'\n[setups.s]\nmode = \"{mode}\"\nmods = []\n{}",
            if mode == "dedicated" { "clients = 1\n" } else { "" }
        );
        static N: AtomicUsize = AtomicUsize::new(0);
        let n = N.fetch_add(1, Ordering::SeqCst);
        let dir = std::env::temp_dir().join(format!("skd-parallel-{mode}-{}-{n}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("shakedown.toml"), toml).unwrap();
        let project = crate::config::load(&dir).unwrap();
        let spec = crate::ops::spec(&project, "s").unwrap();
        let _ = std::fs::remove_dir_all(&dir);
        spec
    }

    /// `US-108` criterion 6, `RUN-08`: `--parallel` with a dedicated setup, with `--each-setup`,
    /// without `--setup`, or with 1 or 9 is refused with exit code 3, saying why.
    #[test]
    fn us_108_run_08_parallel_is_refused_for_a_dedicated_setup_each_setup_no_setup_and_out_of_range() {
        let sp = spec("singleplayer");
        assert!(check_options(2, Some(&sp), false).is_ok());
        assert!(check_options(8, Some(&sp), false).is_ok());
        for (n, setup, each, says) in [
            (
                3,
                Some(&spec("dedicated")),
                false,
                "is dedicated, and a parallel run takes a singleplayer setup",
            ),
            (3, None, true, "does not go with --each-setup"),
            (3, None, false, "needs --setup"),
            (
                1,
                Some(&sp),
                false,
                "--parallel 1 is out of range: a parallel run takes 2 to 8 workers",
            ),
            (9, Some(&sp), false, "--parallel 9 is out of range"),
        ] {
            let e = check_options(n, setup, each).unwrap_err();
            assert_eq!((e.code, e.mcp_code()), (3, Some("bad-arguments")), "{}", e.message);
            assert!(e.message.contains(says), "{says}: {}", e.message);
        }
    }

    /// `US-108` criterion 4, `SES-02`, `DEF-42`: while a parallel run's workers run, a session start
    /// is refused naming the run, and so are the commands that name a machine; `status` and `run
    /// stop` are not.
    #[test]
    fn us_108_ses_02_def_42_a_session_start_and_machine_commands_are_refused_naming_the_run() {
        let p = Parallel::new("r-20261218-120000-1", 3);
        let start = refuse(
            &p,
            &Request::SessionStart {
                project: PathBuf::new(),
                spec: spec("singleplayer"),
            },
        )
        .unwrap();
        assert_eq!((start.code, start.mcp_code()), (4, Some("session-exists")));
        assert!(
            start.message.contains("r-20261218-120000-1") && start.message.contains("`shakedown run stop`"),
            "{}",
            start.message
        );
        let exec = refuse(
            &p,
            &Request::Exec {
                machine: "p1".into(),
                code: "1".into(),
                args: json!([]),
                ceiling: 10.0,
                source: "cli".into(),
            },
        )
        .unwrap();
        assert_eq!((exec.code, exec.mcp_code()), (4, Some("session-busy")));
        for r in [
            Request::Inspect {
                machine: "p1".into(),
                near: None,
                radius: 50.0,
            },
            Request::Errors {
                machine: None,
                run: None,
                check: None,
            },
            Request::SessionStop,
        ] {
            assert!(refuse(&p, &r).is_some_and(|e| e.code == 4), "{r:?}");
        }
        for r in [Request::Status, Request::RunStop { run_id: None }, Request::SessionInfo] {
            assert!(refuse(&p, &r).is_none(), "{r:?}");
        }
        let view = p.view();
        assert_eq!(view.as_array().unwrap().len(), 3);
        assert_eq!(view[2]["name"], "w3");
        assert_eq!(view[2]["state"], "not-started");
    }

    /// `RUN-08`, `MAN-01`: in a parallel run an execution names its worker, its reason says which
    /// worker, and a hand over ends it `fail` / `check-error`.
    #[test]
    fn run_08_man_01_an_execution_names_its_worker_and_a_hand_over_fails() {
        let mut e = super::run::tests::sample("pass").checks.remove(0);
        e.handed_over = Some(result::HandedOver {
            machine: "p1".into(),
            items: vec!["look".into()],
        });
        in_parallel(&mut e, "w2");
        assert_eq!(e.outcome, "fail");
        assert!(e.handed_over.is_none());
        let r = e.reason.as_ref().unwrap();
        assert_eq!(r.kind, "check-error");
        assert!(
            r.message.starts_with("On worker w2: ") && r.message.contains("a hand over needs a run without --parallel"),
            "{}",
            r.message
        );
        assert_eq!(e.worker.as_deref(), Some("w2"));
        let line = run::outcome_line(&e, "sp");
        assert_eq!(line["worker"], "w2");
        assert!(run::outcome_text(&e).contains(", w2)"), "{}", run::outcome_text(&e));
    }

    /// `US-108`, `US-109`, `RES-01`: a parallel run's result, with every execution naming its worker,
    /// a worker that broke and one not started, is valid against the schema, and `run_result`
    /// carries the workers.
    #[test]
    fn us_108_us_109_res_01_a_parallel_result_is_valid_against_the_schema() {
        let mut result = super::run::tests::sample("pass");
        let machines = std::mem::take(&mut result.session.machines);
        result.session.id = None;
        in_parallel(&mut result.checks[0], "w1");
        let mut broke = super::run::tests::sample("fail").checks.remove(0);
        broke.outcome = "invalid".into();
        broke.reason = Some(Reason {
            kind: "machine-lost".into(),
            message: "p1's process 1 exited unasked with exit code 1".into(),
            machine: Some("p1".into()),
            at: time::now(),
        });
        in_parallel(&mut broke, "w2");
        result.checks.push(broke);
        result.not_run.push(NotRun {
            check_id: "smoke".into(),
            repeat: 3,
            reason: "session-broken".into(),
            message: Some("p1 was lost".into()),
        });
        result.summary = Summary::of(&result.checks, 1);
        let worker = |name: &str, state: &str, reason: Option<&str>, machines: Vec<result::Machine>| result::Worker {
            name: name.into(),
            session_id: (state != "not-started").then(|| format!("s-20261218-120000-{name}")),
            state: state.into(),
            reason: reason.map(String::from),
            executions: u32::from(state != "not-started"),
            logs: if machines.is_empty() {
                BTreeMap::new()
            } else {
                BTreeMap::from([("p1".to_string(), format!("logs/{name}/p1.log"))])
            },
            machines,
        };
        result.parallel = Some(result::Parallel {
            asked: 3,
            started: 2,
            memory: Some(memory(7 * G, 2 * G)),
            workers: vec![
                worker("w1", "finished", None, machines.clone()),
                worker("w2", "broken", Some("p1 was lost"), machines),
                worker(
                    "w3",
                    "not-started",
                    Some("the machine's free memory holds no more"),
                    vec![],
                ),
            ],
        });
        super::run::tests::validate(&result);
        let value = serde_json::to_value(&result).unwrap();
        let answer = run::run_result_of(&value, Path::new("result.json"));
        assert_eq!(answer["outcomes"][1]["worker"], "w2");
        assert_eq!(answer["parallel"]["workers"][1]["state"], "broken");
        assert_eq!(crate::ops::exit_of(&answer), 2);
    }
}
