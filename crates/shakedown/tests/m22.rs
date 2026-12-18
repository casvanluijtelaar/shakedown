//! M22's tests: a singleplayer selection run over several games at once (`US-108`, `RUN-08`), a
//! worker that fails to start or breaks during the run (`US-109`), and a run that asks for more
//! games than the machine's memory holds (`US-110`, `ENV-02`), and the demo's measurement. They
//! drive the installed `shakedown` and the game, so they run only on a Windows machine with Arma 3,
//! by hand, one at a time, with no runner running:
//!
//!     python tools/install.py
//!     cargo test -p shakedown --test m22 -- --ignored --nocapture --test-threads=1
//!
//! Every game process a test sees is ended by its id after the test.

#![cfg(windows)]

mod support;

use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use serde_json::Value;
use support::repo;

const GAME: &str = r"C:\Program Files (x86)\Steam\steamapps\common\Arma 3";

fn exe() -> PathBuf {
    let exe = repo().join("target").join("shakedown").join("shakedown.exe");
    assert!(exe.is_file(), "run `python tools/install.py` first");
    exe
}

fn cmd(dir: &Path, args: &[&str]) -> (i32, Value, String) {
    support::run_json(&exe(), dir, &[], args)
}

/// A check that passes after `seconds` of real time in a step.
fn waits(seconds: u32) -> String {
    format!(
        r#"// @check US-108 a check that passes after {seconds} s
// @timeout 60
["{seconds} s", {{
    private _t = diag_tickTime;
    waitUntil {{ diag_tickTime > _t + {seconds} }};
}}] call skd_fnc_step;
"#
    )
}

/// A project with the setup `sp` loading `@skd_fixture`, and the checks `ten` (passes after 10 s),
/// `quick` (passes at once), `exit` (ends its game's process with exit code 7) and `crash` (its
/// game faults and leaves crash dumps).
fn project(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("skd-m22-{name}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(dir.join("tests")).unwrap();
    let toml = format!(
        r#"game = '{GAME}'

[mods.fixture]
path = '{GAME}\@skd_fixture'
patch = "skdfx_main"

[setups.sp]
mode = "singleplayer"
mods = ["fixture"]

[setups.ded]
mode = "dedicated"
clients = 1
mods = ["fixture"]
"#
    );
    std::fs::write(dir.join("shakedown.toml"), toml).unwrap();
    let checks = [
        ("ten", waits(10)),
        (
            "quick",
            "// @check US-108 a check that passes at once\n[1, \"==\", 1, \"one\"] call skd_fnc_expect;\n".into(),
        ),
        (
            "exit",
            r#"// @check US-109 a check whose game ends under it
["p1", { [0.5, 7] call skdfx_fnc_exit }] call skd_fnc_on;
["p1", { false }, "the game ends first", 20] call skd_fnc_waitUntil;
"#
            .into(),
        ),
        (
            "crash",
            r#"// @check US-109 a check whose game crashes under it
["p1", { [0.5] call skdfx_fnc_crash }] call skd_fnc_on;
["p1", { false }, "the game crashes first", 20] call skd_fnc_waitUntil;
"#
            .into(),
        ),
    ];
    for (id, text) in checks {
        std::fs::write(dir.join("tests").join(format!("{id}.sqf")), text).unwrap();
    }
    dir
}

fn steam() {
    let steam = Command::new("tasklist")
        .args(["/FI", "IMAGENAME eq steam.exe", "/NH"])
        .output()
        .unwrap();
    assert!(
        String::from_utf8_lossy(&steam.stdout).contains("steam.exe"),
        "Steam must run before a game start"
    );
}

fn kill(pid: u64) {
    let _ = Command::new("taskkill").args(["/PID", &pid.to_string(), "/F"]).output();
}

fn runs(pid: u64) -> bool {
    let out = Command::new("tasklist")
        .args(["/FI", &format!("PID eq {pid}"), "/FO", "CSV", "/NH"])
        .output()
        .unwrap();
    String::from_utf8_lossy(&out.stdout).contains(&format!("\"{pid}\""))
}

fn validate(file: &Path) -> Value {
    let schema: Value = serde_json::from_str(
        &std::fs::read_to_string(repo().join("engineering/spec/contract/result.schema.json")).unwrap(),
    )
    .unwrap();
    let result: Value = serde_json::from_str(&std::fs::read_to_string(file).unwrap()).unwrap();
    let validator = jsonschema::validator_for(&schema).unwrap();
    let errors: Vec<String> = validator
        .iter_errors(&result)
        .map(|e| format!("{e} at {}", e.instance_path()))
        .collect();
    assert!(errors.is_empty(), "{errors:#?}");
    result
}

/// A `shakedown run` started in its own process group, its stdout to a file, so a Ctrl+Break
/// reaches it alone; it records every game process id `status` shows while it runs.
struct Background {
    child: std::process::Child,
    out: PathBuf,
    dir: PathBuf,
    pids: Vec<u64>,
}

impl Background {
    fn start(dir: &Path, args: &[&str], json: bool) -> Background {
        const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
        // Outside the project, which may be the repository's own e2e project.
        let out = std::env::temp_dir().join(format!("skd-m22-run-{}.out", std::process::id()));
        let mut command = Command::new(exe());
        command.arg("run").args(args);
        if json {
            command.arg("--json");
        }
        let child = command
            .current_dir(dir)
            .stdout(std::fs::File::create(&out).unwrap())
            .stderr(Stdio::inherit())
            .creation_flags(CREATE_NEW_PROCESS_GROUP)
            .spawn()
            .unwrap();
        Background {
            child,
            out,
            dir: dir.to_path_buf(),
            pids: vec![],
        }
    }

    /// `status`, keeping the process id of every worker's `p1` it names.
    fn status(&mut self) -> Value {
        let (_, s, _) = cmd(&self.dir, &["status"]);
        let machines = s["workers"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|w| &w["p1"])
            .chain(s["session"]["machines"].as_array().into_iter().flatten());
        for m in machines {
            if let Some(pid) = m["pid"].as_u64()
                && !self.pids.contains(&pid)
            {
                self.pids.push(pid);
            }
        }
        s
    }

    /// Polls `status` until `f` holds for it, within `ceiling`.
    fn until(&mut self, what: &str, ceiling: Duration, f: impl Fn(&Value) -> bool) -> Value {
        let clock = Instant::now();
        loop {
            let s = self.status();
            if f(&s) {
                return s;
            }
            if clock.elapsed() > ceiling || self.child.try_wait().unwrap().is_some() {
                panic!("{what} did not come within {ceiling:?}: {s}");
            }
            std::thread::sleep(Duration::from_millis(250));
        }
    }

    fn ctrl_break(&self) {
        use windows::Win32::System::Console::{CTRL_BREAK_EVENT, GenerateConsoleCtrlEvent};
        unsafe { GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, self.child.id()) }.expect("a Ctrl+Break to the run");
    }

    /// The exit code and what the command printed, within `ceiling`; every game process it saw
    /// ends with it (`STP-02`, `US-108` 5).
    fn wait(mut self, ceiling: Duration) -> (i32, String) {
        let clock = Instant::now();
        loop {
            if let Some(status) = self.child.try_wait().unwrap() {
                let text = std::fs::read_to_string(&self.out).unwrap_or_default();
                let left: Vec<u64> = self.pids.iter().copied().filter(|p| runs(*p)).collect();
                for p in &left {
                    kill(*p);
                }
                assert!(left.is_empty(), "game processes of the run still run: {left:?}");
                let (_, s, _) = cmd(&self.dir, &["status"]);
                assert!(s["workers"].is_null() && s["session"].is_null(), "{s}");
                return (status.code().unwrap_or(-1), text);
            }
            if clock.elapsed() > ceiling {
                let _ = self.child.kill();
                for p in &self.pids {
                    kill(*p);
                }
                panic!("the run did not end within {ceiling:?}");
            }
            std::thread::sleep(Duration::from_millis(250));
        }
    }
}

fn worker<'a>(status: &'a Value, name: &str) -> &'a Value {
    status["workers"]
        .as_array()
        .and_then(|w| w.iter().find(|x| x["name"] == name))
        .unwrap_or(&Value::Null)
}

/// The result file a `run --json` printed, checked against the schema, and its run folder.
fn result_of(printed: &str) -> (Value, PathBuf) {
    let answer: Value = serde_json::from_str(printed).unwrap_or_else(|e| panic!("{e}: {printed}"));
    let file = PathBuf::from(answer["result_file"].as_str().unwrap());
    (validate(&file), file.parent().unwrap().to_path_buf())
}

/// `US-108` criteria 3 to 6, `RUN-08`, `SES-02`, `DEF-42`, `DM-09`: `--repeat 4 --parallel 2`
/// runs each check's four repeats over both workers and the summary counts all four; while it
/// runs, `status` lists each worker with its state and `p1`, and `session start` and `exec` are
/// refused naming the run; after it, nothing of it runs. The refusals of `--parallel` come first.
#[test]
#[ignore = "starts Arma 3; run by hand on a Windows machine with Arma 3"]
fn us_108_run_08_repeat_4_over_two_workers_with_status_and_refusals() {
    let dir = project("repeat");
    // Criterion 6: refused before any game starts.
    for (args, code, says) in [
        (
            vec!["run", "ten", "--setup", "ded", "--parallel", "2"],
            3,
            "is dedicated",
        ),
        (vec!["run", "ten", "--each-setup", "--parallel", "2"], 3, "--each-setup"),
        (vec!["run", "ten", "--parallel", "2"], 3, "needs --setup"),
        (
            vec!["run", "ten", "--setup", "sp", "--parallel", "1"],
            3,
            "out of range",
        ),
        (
            vec!["run", "ten", "--setup", "sp", "--parallel", "9"],
            3,
            "out of range",
        ),
    ] {
        let (c, _, err) = cmd(&dir, &args);
        assert_eq!(c, code, "{args:?}: {err}");
        assert!(err.contains(says), "{args:?}: {err}");
    }
    steam();
    let mut run = Background::start(
        &dir,
        &["ten", "quick", "--setup", "sp", "--parallel", "2", "--repeat", "4"],
        true,
    );
    let s = run.until("both workers running a check", Duration::from_secs(240), |s| {
        ["w1", "w2"].iter().all(|w| worker(s, w)["p1"]["pid"].is_u64()) && worker(s, "w2")["check_id"].is_string()
    });
    let run_id = s["run"]["id"].as_str().unwrap().to_string();
    assert!(s["session"].is_null(), "{s}");
    assert_eq!(s["workers"].as_array().unwrap().len(), 2);
    for w in ["w1", "w2"] {
        let w = worker(&s, w);
        assert!(
            w["session_id"].as_str().unwrap().ends_with(w["name"].as_str().unwrap()),
            "{w}"
        );
        assert_eq!(w["p1"]["name"], "p1");
        assert!(w["state"].is_string());
    }
    let (code, _, err) = cmd(&dir, &["session", "start", "--setup", "sp"]);
    assert!(
        code == 4 && err.contains(&run_id) && err.contains("shakedown run stop"),
        "{code}: {err}"
    );
    // Criterion 6 with a session running, as a parallel run's workers are: exit 4.
    let (code, _, err) = cmd(&dir, &["run", "quick", "--setup", "sp", "--parallel", "2"]);
    assert!(code == 4 && err.contains(&run_id), "{code}: {err}");
    let (code, _, err) = cmd(&dir, &["exec", "--machine", "p1", "--code", "1"]);
    assert!(code == 4 && err.contains(&run_id), "{code}: {err}");
    let (code, printed) = run.wait(Duration::from_secs(400));
    assert_eq!(code, 0, "{printed}");
    let (result, folder) = result_of(&printed);
    let p = &result["parallel"];
    assert_eq!((p["asked"].as_u64(), p["started"].as_u64()), (Some(2), Some(2)), "{p}");
    let checks = result["checks"].as_array().unwrap();
    assert_eq!(checks.len(), 8);
    for w in ["w1", "w2"] {
        assert!(checks.iter().any(|c| c["worker"] == w), "{w} ran nothing");
        let entry = p["workers"]
            .as_array()
            .unwrap()
            .iter()
            .find(|x| x["name"] == w)
            .unwrap();
        assert_eq!(entry["state"], "finished", "{entry}");
        assert!(folder.join(entry["logs"]["p1"].as_str().unwrap()).is_file(), "{entry}");
    }
    for r in result["repeats"].as_array().unwrap() {
        assert_eq!(r["outcome"], "pass", "{r}");
        assert_eq!(r["counts"]["pass"], 4, "{r}");
    }
}

/// `US-109` criteria 1, 2 and 4, `RUN-08`, `DM-05`, `SES-04`: in a run with `--parallel 3`, `w2`'s
/// game is ended while it starts and `w3`'s while it runs a check: `w2` is named with the reason
/// of its start, `w3`'s execution ends `invalid` / `machine-lost` naming `w3`, both are stopped,
/// `w1` runs every execution left, and nothing of the run runs after it.
#[test]
#[ignore = "starts Arma 3; run by hand on a Windows machine with Arma 3"]
fn us_109_run_08_a_worker_that_fails_to_start_and_one_that_breaks_cost_only_their_own() {
    let dir = project("broken");
    steam();
    let mut run = Background::start(
        &dir,
        &["ten", "--setup", "sp", "--parallel", "3", "--repeat", "9"],
        true,
    );
    // Ended once its extension has connected, past the game's own start with Steam: a game ended
    // while Steam starts another can fail that other one's start with exit code 53.
    let s = run.until("w2 starting, connected", Duration::from_secs(240), |s| {
        worker(s, "w2")["state"] == "starting" && worker(s, "w2")["p1"]["state"] == "connected"
    });
    kill(worker(&s, "w2")["p1"]["pid"].as_u64().unwrap());
    let s = run.until("w3 running a check", Duration::from_secs(240), |s| {
        worker(s, "w3")["check_id"].is_string() && worker(s, "w3")["p1"]["pid"].is_u64()
    });
    kill(worker(&s, "w3")["p1"]["pid"].as_u64().unwrap());
    let (code, printed) = run.wait(Duration::from_secs(400));
    assert_eq!(code, 2, "{printed}");
    let (result, _) = result_of(&printed);
    let workers = result["parallel"]["workers"].as_array().unwrap();
    assert_eq!(workers[1]["state"], "failed", "{}", workers[1]);
    assert!(
        workers[1]["reason"].as_str().unwrap().contains("exited"),
        "{}",
        workers[1]
    );
    assert_eq!(workers[2]["state"], "broken", "{}", workers[2]);
    assert!(workers[2]["reason"].is_string());
    assert_eq!(workers[0]["state"], "finished");
    let checks = result["checks"].as_array().unwrap();
    assert_eq!(checks.len(), 9, "every execution ran: {}", result["not_run"]);
    let lost: Vec<&Value> = checks.iter().filter(|c| c["outcome"] != "pass").collect();
    assert_eq!(lost.len(), 1, "{lost:?}");
    assert_eq!(lost[0]["worker"], "w3");
    assert_eq!(lost[0]["reason"]["kind"], "machine-lost");
    assert!(
        lost[0]["reason"]["message"].as_str().unwrap().contains("w3"),
        "{}",
        lost[0]
    );
    assert!(
        checks
            .iter()
            .filter(|c| c["outcome"] == "pass")
            .all(|c| c["worker"] != "w2")
    );
}

/// `US-109` criteria 3 and 4, `RES-04`: when every worker has broken, the executions not run are
/// listed `not-run` / `session-broken`, and the command exits 2. Each worker's game crashes, and
/// its dumps are in the run folder under `dumps/<worker>/p1/` alone, where both the execution's
/// reason and the result file's worker name them.
#[test]
#[ignore = "starts Arma 3; run by hand on a Windows machine with Arma 3"]
fn us_109_run_08_every_worker_broken_leaves_the_rest_not_run_and_exits_2() {
    let dir = project("every");
    steam();
    let mut run = Background::start(
        &dir,
        &["crash", "--setup", "sp", "--parallel", "2", "--repeat", "6"],
        true,
    );
    run.until("w1 running", Duration::from_secs(240), |s| {
        worker(s, "w1")["p1"]["pid"].is_u64()
    });
    let (code, printed) = run.wait(Duration::from_secs(400));
    assert_eq!(code, 2, "{printed}");
    let (result, folder) = result_of(&printed);
    let workers = result["parallel"]["workers"].as_array().unwrap();
    assert!(workers.iter().all(|w| w["state"] == "broken"), "{workers:?}");
    assert!(!folder.join("dumps").join("p1").exists(), "dumps/p1/ was written");
    for w in workers {
        let name = w["name"].as_str().unwrap();
        let dumps: Vec<&str> = w["machines"][0]["lost"]["dumps"]
            .as_array()
            .unwrap()
            .iter()
            .map(|d| d.as_str().unwrap())
            .collect();
        assert!(!dumps.is_empty(), "{w}");
        let lost = result["checks"]
            .as_array()
            .unwrap()
            .iter()
            .find(|c| c["worker"] == name && c["reason"]["kind"] == "machine-lost")
            .unwrap_or_else(|| panic!("no machine-lost execution on {name}"));
        let reason = lost["reason"]["message"].as_str().unwrap();
        for d in &dumps {
            assert!(d.starts_with(&format!("dumps/{name}/p1/")), "{d}");
            assert!(folder.join(d).is_file(), "{d}");
            assert!(reason.contains(d), "{reason}");
        }
    }
    let not_run = result["not_run"].as_array().unwrap();
    assert!(!not_run.is_empty());
    assert!(not_run.iter().all(|n| n["reason"] == "session-broken"), "{not_run:?}");
    assert_eq!(result["checks"].as_array().unwrap().len() + not_run.len(), 6);
}

/// `US-108` criterion 5, `RUN-05`, `STP-02`: a Ctrl+Break to a parallel run stops it with its
/// result file, and every worker's game with it.
#[test]
#[ignore = "starts Arma 3; run by hand on a Windows machine with Arma 3"]
fn us_108_run_05_ctrl_break_stops_a_parallel_run_and_every_worker() {
    let dir = project("break");
    steam();
    let mut run = Background::start(
        &dir,
        &["ten", "--setup", "sp", "--parallel", "2", "--repeat", "8"],
        true,
    );
    run.until("both workers running a check", Duration::from_secs(240), |s| {
        worker(s, "w2")["check_id"].is_string() && worker(s, "w1")["p1"]["pid"].is_u64()
    });
    run.ctrl_break();
    let (code, printed) = run.wait(Duration::from_secs(180));
    assert_eq!(code, 2, "{printed}");
    let (result, _) = result_of(&printed);
    assert_eq!(result["run"]["state"], "stopped");
    assert_eq!(result["run"]["stopped_reason"], "by-hand");
    assert!(
        result["not_run"]
            .as_array()
            .unwrap()
            .iter()
            .any(|n| n["reason"] == "run-stopped")
    );
}

/// Holds about `bytes` of the machine's memory, touched page by page, until dropped.
fn hold(bytes: u64) -> Vec<Vec<u8>> {
    const CHUNK: usize = 64 << 20;
    (0..bytes / CHUNK as u64).map(|_| vec![1u8; CHUNK]).collect()
}

const GB: u64 = 1 << 30;

/// `US-110` criteria 1 to 3, `ENV-02`: with a process of the test holding memory so that, once
/// `w1` is ready, the free memory holds no further game, `--parallel 8` runs on `w1` alone and
/// says so; with less held, it starts the workers that fit and names the free memory, the game's
/// working set and that the machine holds no more. No execution ends `invalid` / `unhealthy`.
#[test]
#[ignore = "starts Arma 3; run by hand on a Windows machine with Arma 3"]
fn us_110_env_02_more_games_than_the_memory_holds() {
    let dir = project("memory");
    steam();
    // A game of this setup holds about 1.9 GB at ready (SPK-26); counted with a quarter more.
    let game = 19 * GB / 10;
    for (left_after_w1, want) in [(2 * GB + game, 1u64), (2 * GB + game * 25 / 8, 3)] {
        let free = shakedown::win::free_memory().unwrap();
        let held = hold(free.saturating_sub(game + left_after_w1));
        println!(
            "US-110: holding {:.2} GB of {:.2} GB free, to leave {:.2} GB once w1 is ready",
            held.len() as f64 / 16.0,
            free as f64 / GB as f64,
            left_after_w1 as f64 / GB as f64
        );
        let mut run = Background::start(
            &dir,
            &["ten", "quick", "--setup", "sp", "--parallel", "8", "--repeat", "3"],
            false,
        );
        run.until("w1 running", Duration::from_secs(240), |s| {
            worker(s, "w1")["p1"]["pid"].is_u64()
        });
        let (code, printed) = run.wait(Duration::from_secs(400));
        drop(held);
        println!("{printed}");
        assert_eq!(code, 0, "{printed}");
        let file = printed
            .lines()
            .find_map(|l| l.split("Result: ").nth(1))
            .unwrap()
            .trim()
            .to_string();
        let result = validate(Path::new(&file));
        let p = &result["parallel"];
        println!("US-110: {}", p["memory"]);
        assert_eq!(p["asked"], 8);
        assert_eq!(p["started"].as_u64(), Some(want), "{p}");
        assert!(
            printed.contains(&format!("{want} of 8 workers start: the machine holds no more")),
            "{printed}"
        );
        if want == 1 {
            assert!(printed.contains("the run runs on w1 alone"), "{printed}");
        }
        let not_started = &p["workers"][want as usize];
        assert_eq!(not_started["state"], "not-started");
        assert!(
            not_started["reason"]
                .as_str()
                .unwrap()
                .contains("free memory holds no more"),
            "{not_started}"
        );
        assert!(
            result["checks"]
                .as_array()
                .unwrap()
                .iter()
                .all(|c| c["outcome"] == "pass"),
            "an execution did not pass: {}",
            result["summary"]
        );
    }
}

/// The milestone's demo (`US-108` criteria 1 and 2): the eight checks of `e2e/tests/parallel/` in
/// setup `sp-cba`, each given three times, 24 executions, with `--parallel 4` and then on one
/// game: the parallel run names its workers, its verdicts match the one game's, and its whole
/// command takes under 60 % of the other's.
#[test]
#[ignore = "starts Arma 3 for several minutes; run by name for the milestone's demo"]
fn us_108_demo_24_executions_over_four_games_against_one() {
    let dir = repo().join("e2e");
    steam();
    let mut ids: Vec<String> = Vec::new();
    for _ in 0..3 {
        for c in [
            "crate",
            "drop",
            "event",
            "expected-error",
            "flag",
            "flag-later",
            "keybind",
            "versions",
        ] {
            ids.push(format!("parallel/US-108-{c}"));
        }
    }
    let mut verdicts = Vec::new();
    let mut times = Vec::new();
    for parallel in [Some("4"), None] {
        let mut args: Vec<&str> = ids.iter().map(String::as_str).collect();
        args.extend(["--setup", "sp-cba"]);
        if let Some(n) = parallel {
            args.extend(["--parallel", n]);
        }
        let clock = Instant::now();
        let mut run = Background::start(&dir, &args, false);
        run.until("a game running", Duration::from_secs(240), |s| {
            worker(s, "w1")["p1"]["pid"].is_u64() || s["session"]["machines"][0]["pid"].is_u64()
        });
        let (code, printed) = run.wait(Duration::from_secs(900));
        let took = clock.elapsed().as_secs_f64();
        println!("demo, --parallel {parallel:?}: exit {code} in {took:.1} s\n{printed}");
        assert_eq!(code, 0, "{printed}");
        let lines: Vec<&str> = printed.lines().filter(|l| l.starts_with("pass ")).collect();
        assert_eq!(lines.len(), 24, "{printed}");
        if parallel.is_some() {
            assert!(lines.iter().all(|l| l.contains(", w")), "{printed}");
        }
        let file = printed
            .lines()
            .find_map(|l| l.split("Result: ").nth(1))
            .unwrap()
            .trim()
            .to_string();
        let result = validate(Path::new(&file));
        if parallel.is_some() {
            println!(
                "demo: {} workers of 4 started; memory {}",
                result["parallel"]["started"], result["parallel"]["memory"]
            );
        }
        let mut v: Vec<(String, u64, String)> = result["checks"]
            .as_array()
            .unwrap()
            .iter()
            .map(|c| {
                (
                    c["check_id"].as_str().unwrap().to_string(),
                    c["repeat"].as_u64().unwrap(),
                    c["outcome"].as_str().unwrap().to_string(),
                )
            })
            .collect();
        v.sort();
        verdicts.push(v);
        times.push(took);
    }
    assert_eq!(verdicts[0], verdicts[1], "the verdicts differ");
    let share = times[0] / times[1];
    println!(
        "demo: --parallel 4 took {:.1} s, one game {:.1} s: {:.0} %",
        times[0],
        times[1],
        share * 100.0
    );
    assert!(
        share < 0.6,
        "the parallel run took {:.0} % of the one game's time",
        share * 100.0
    );
}
