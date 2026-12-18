r"""The checks of M22 Parallel singleplayer runs: US-108, US-109 and US-110.

Every part starts and stops what it needs itself, once, with no session running before it, in the project `m22` of its
own in the work folder. Its `tests\` holds the checks of `engineering/acceptance/m22/` and eight copies of
`templates/US-108-scene.sqf`, the scenes, each building a scene of a crate and ten boxes, waiting on a value the fixture
sets 3 s later and running a scheduled loop. Its `shakedown.toml` names `@skd_fixture` alone, with the setups `sp`
(singleplayer) and `ded` (a dedicated server with one client). Only this repository's fixture mods are used.

The parts, in order; each runs the command in the background and reads `status --json` twice a second while it runs,
and lists the game processes about once a second in a thread of its own:

- `p3`: `run --setup sp --parallel 3` of the eight scenes given three times (24 executions); once the three workers
  run checks, `status`, `status --json` and `session start --setup sp` (US-108 1, 4, 5).
- `single`: the same 24 executions with `run --setup sp`, no `--parallel` (US-108 2).
- `p4`: the same with `--parallel 4` (US-108 2, 5).
- `rep`: `--parallel 2 --repeat 4` of two scenes (US-108 3).
- `ctrlc`: `--parallel 2` of the 24 executions in a console of its own, Ctrl+C sent once both workers run checks
  (US-108 5).
- `refuse`: `--parallel` with `ded`, with `--each-setup`, without `--setup`, with 1 and 9, then with an `sp` session
  running (US-108 6).
- `kill`: `--parallel 3` of the 24 executions, `w2`'s game ended by its id with `taskkill /F` during a check (US-109 1).
- `startfail`: `--parallel 3` of two times the scenes, `w2`'s game ended by its id as soon as `status` lists it
  starting (US-109 2).
- `allbroke`: `--parallel 2` of the crash check twice and the scenes, so each worker's game crashes in turn
  (US-109 3).
- `mem3` and `mem1`: with a process of the harness, `hold_memory.py`, holding memory so that once `w1` is ready the
  free memory holds two more games, or none, by the working set `p3` measured; `--parallel 8` of two times the scenes,
  and `--parallel 4` of the scenes (US-110). The process is stopped by its id after each, passed or failed.

After each part every game process it saw that still runs is stopped by its id. A part whose game start is lost to
`Error 20 reading file` of a base-game file is started again, at most three times in all.
"""

import ctypes
import json
import math
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

from . import driver
from .core import check
from .m04 import message
from .m08 import Console, game_folder, steam_running
from .m13 import Procs, mcp_json

ACC = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
SCENES = [f"US-108-scene-{n}" for n in range(1, 9)]
CRASH, DED = "US-109-crash", "US-108-ded"
RESULT = re.compile(r"Result: (\S.*?result\.json)")
LINE = re.compile(r"^(pass|fail|invalid)\s+(\S+)(?:\s+#(\d+))?\s+\((\d+(?:\.\d+)?) s(?:, slow[^)]*)?, (w\d)\)")
SID = re.compile(r"^s-\d{8}-\d{6}-w[1-8]$")
GB = 1 << 30


# ================================================================ the project

def keep(ctx):
    if not hasattr(ctx, "m22_keep"):
        ctx.m22_keep = {}
    return ctx.m22_keep


def project(ctx):
    store = keep(ctx)
    if "project" in store:
        return store["project"]
    game = game_folder(ctx.project)
    root = ctx.work / "m22"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(ACC / "m22", root / "tests")
    template = (ACC / "templates" / "US-108-scene.sqf").read_text(encoding="utf-8")
    for n in range(1, 9):
        (root / "tests" / f"US-108-scene-{n}.sqf").write_text(template.replace("{N}", str(n)), encoding="utf-8")
    mcp_json(root)
    (root / "shakedown.toml").write_text(
        f"game = '{game}'\n\n[mods.fixture]\npath = '{game / '@skd_fixture'}'\npatch = \"skdfx_main\"\n\n"
        "[setups.sp]\nmode = \"singleplayer\"\nmods = [\"fixture\"]\n\n"
        "[setups.ded]\nmode = \"dedicated\"\nclients = 1\nmods = [\"fixture\"]\n", encoding="utf-8")
    store["project"] = (root, driver.Shakedown(ctx.sh.exe, root, ctx.log))
    return store["project"]


def machine_fault(ctx, since):
    root = ctx.work / "m22" / ".shakedown" / "sessions"
    for rpt in root.glob("*/machines/*/*.rpt") if root.is_dir() else []:
        if rpt.stat().st_mtime >= since - 1:
            for line in rpt.read_text(encoding="utf-8", errors="replace").splitlines():
                if "Error 20 reading file" in line:
                    return line.strip()[:200]
    return None


def once(ctx, key, fn):
    """Runs a part once and keeps its value or its error; the checks share it."""
    store = keep(ctx)
    if key not in store:
        for attempt in range(1, 4):
            began = time.time()
            try:
                store[key] = fn(ctx)
                break
            except Exception as e:  # noqa: BLE001
                ctx.log(f"M22 part {key}: {traceback.format_exc()}")
                store[key] = e
                fault = machine_fault(ctx, began)
                if not fault or attempt == 3:
                    break
                ctx.log(f"M22 part {key}: a game process could not read a base-game file ({fault}); the machine, "
                        f"not the framework. Starting the part again, attempt {attempt + 1} of 3")
    value = store[key]
    if isinstance(value, Exception):
        raise AssertionError(f"the M22 part {key} failed: {value!r}")
    return value


# ================================================================ helpers

def quiet(sh):
    return driver.Shakedown(sh.exe, sh.project, lambda text: None)


def status_json(sh):
    a = quiet(sh)("status", "--json", ceiling=30)
    try:
        return json.loads(a.stdout)
    except ValueError:
        return {}


def need_quiet(sh):
    assert steam_running(), "no steam process runs; a game start would be refused"
    busy = driver.game_pids()
    assert not busy, f"game processes run before the part starts: {sorted(busy)}"
    st = status_json(sh)
    assert st.get("session") is None and not st.get("workers"), \
        f"status shows a session or workers before the part starts: {st.get('session')} {st.get('workers')}"


def worker_pids(st):
    return {w["p1"]["pid"] for w in (st.get("workers") or []) if w.get("p1") and w["p1"].get("pid")}


def workers_of(st):
    return {w["name"]: w for w in (st.get("workers") or [])}


def stop_seen(ctx, pids):
    """Every game process the part saw that still runs, stopped by its id."""
    for pid in set(pids):
        if driver.alive(pid) and driver.wait_gone(pid, 20) is None:
            ctx.log(f"M22: game process {pid} still runs; stopping it by id")
            driver.kill(pid)


def lines_of(text):
    return [(m.group(1), m.group(2), m.group(5)) for m in (LINE.match(ln.strip()) for ln in text.splitlines()) if m]


def result_from(sh, stdout, before):
    paths = RESULT.findall(stdout)
    if paths:
        folder = Path(paths[-1]).parent
    else:
        new = sorted(set(sh.run_folders()) - set(before))
        assert len(new) == 1, f"the command printed no result file and {len(new)} run folders are new: {new}"
        folder = sh.project / ".shakedown" / "runs" / new[0]
    return folder, json.loads((folder / "result.json").read_text(encoding="utf-8"))


def prun(ctx, sh, args, hook=None, ceiling=900):
    """`shakedown run <args>` in the background, its output read as it runs, `status --json` read twice a second
    while it runs, hook(status, out) called on each; returns what the part judges."""
    need_quiet(sh)
    before = sh.run_folders()
    procs = Procs(ceiling=ceiling + 120)
    out = {"statuses": [], "args": list(args)}
    seen = set()
    began = time.monotonic()
    bg = sh.start("run", *args)
    try:
        for _ in range(ceiling * 2):
            if bg.poll() is not None:
                break
            st = status_json(sh)
            out["statuses"].append((time.monotonic() - began, st))
            seen |= worker_pids(st)
            if hook:
                hook(st, out)
            time.sleep(0.5)
        try:
            stdout, stderr = bg.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            driver.kill(bg.pid)
            raise AssertionError(f"`shakedown run {' '.join(args)}` did not end within {ceiling} s; stopped it by id")
        out["seconds"] = time.monotonic() - began
        out["left"] = {p for p in (procs.pids() | seen | driver.game_pids()) if driver.alive(p)}
        procs.stop()
        out["pids"] = procs.pids() | seen
        out["answer"] = driver.Answer(["run", *args], bg.returncode, stdout, stderr, out["seconds"])
        ctx.log(f"M22: `shakedown run {' '.join(args)}` exit {bg.returncode} in {out['seconds']:.1f} s\n{stdout[-3000:]}"
                f"\n{stderr[-1500:]}")
        out["folder"], out["result"] = result_from(sh, stdout, before)
        out["lines"] = lines_of(stdout)
        return out
    finally:
        procs.stop()
        if bg.poll() is None:
            driver.kill(bg.pid)
        stop_seen(ctx, procs.pids() | seen)


def valid(ctx, result, what):
    errors = ctx.validate(result)
    assert not errors, f"{what}: the result file is not valid against result.schema.json: {errors[:5]}"


def by_worker(result):
    return {w["name"]: w for w in (result.get("parallel") or {}).get("workers", [])}


def outcomes(result):
    return [(c["check_id"], c["outcome"], (c["reason"] or {}).get("kind"), c.get("worker")) for c in result["checks"]]


def all_passed(out, what, ids):
    """Every execution of `ids` ran once and passed, and the command exited 0."""
    r = out["result"]
    got = sorted((c["check_id"], c["repeat"]) for c in r["checks"])
    want = sorted((cid, n) for cid in set(ids) for n in range(1, ids.count(cid) + 1))
    assert got == want, f"{what}: the executions are {got}, expected {want}; not run {r['not_run']}"
    bad = [o for o in outcomes(r) if o[1] != "pass"]
    assert not bad, f"{what}: executions that did not pass: {bad[:6]}"
    assert out["answer"].code == 0, f"{what}: {out['answer']}, expected exit 0"


def nothing_left(out, what):
    assert not out["left"], f"{what}: game processes of the run still ran when the command returned: {sorted(out['left'])}"
    status = out.get("after") or {}
    assert not status.get("workers") and not status.get("session"), f"{what}: status after the run: {status}"


def free_gb():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
                   [(n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "aev")]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / GB


# ================================================================ the parts

def p3_part(ctx):
    root, sh = project(ctx)
    asked = {}

    def hook(st, out):
        ws = workers_of(st)
        if asked or len(ws) != 3 or not all(w["state"] == "running" and w.get("p1") for w in ws.values()):
            return
        asked["status"] = st
        asked["text"] = sh("status", ceiling=30)
        asked["start"] = sh("session", "start", "--setup", "sp", "--json", ceiling=120)
        asked["status_after"] = status_json(sh)
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "3", *(SCENES * 3)], hook)
    out["after"] = status_json(sh)
    out["asked"] = asked
    mem = (out["result"].get("parallel") or {}).get("memory") or {}
    if mem.get("game_gb"):
        keep(ctx)["game_gb"] = mem["game_gb"]
    return out


def single_part(ctx):
    root, sh = project(ctx)
    out = prun(ctx, sh, ["--setup", "sp", *(SCENES * 3)])
    out["after"] = status_json(sh)
    return out


def p4_part(ctx):
    root, sh = project(ctx)
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "4", *(SCENES * 3)])
    out["after"] = status_json(sh)
    return out


def rep_part(ctx):
    root, sh = project(ctx)
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "2", "--repeat", "4", SCENES[0], SCENES[1]])
    out["after"] = status_json(sh)
    return out


def ctrlc_part(ctx):
    root, sh = project(ctx)
    need_quiet(sh)
    before = sh.run_folders()
    procs = Procs(ceiling=900)
    con = Console(ctx, root, ctx.sh.exe, "c", ["run", "--setup", "sp", "--parallel", "2", *(SCENES * 3)], "m22-ctrlc")
    seen, met = set(), None
    try:
        for _ in range(1200):
            if not con.alive():
                break
            st = status_json(sh)
            seen |= worker_pids(st)
            ws = workers_of(st)
            if len(ws) == 2 and all(w["state"] == "running" for w in ws.values()):
                met = st
                con.send()
                break
            time.sleep(0.5)
        state, answer = con.finish(300)
        left = {p for p in (procs.pids() | seen | driver.game_pids()) if driver.alive(p)}
        procs.stop()
        ctx.log(f"M22 Ctrl+C: exit {answer.code}, sent {state.get('sent_at')}\n{answer.stdout[-2000:]}\n{answer.stderr[-800:]}")
        folder, result = result_from(sh, answer.stdout, before)
        return {"met": met, "answer": answer, "left": left, "pids": procs.pids() | seen, "result": result,
                "after": status_json(sh)}
    finally:
        procs.stop()
        stop_seen(ctx, procs.pids() | seen)


def refuse_part(ctx):
    root, sh = project(ctx)
    need_quiet(sh)
    procs = Procs(ceiling=600)
    out = {}
    pids = set()
    try:
        for key, argv in (("ded", ["run", "--setup", "ded", "--parallel", "2", DED]),
                          ("each", ["run", "--each-setup", "--parallel", "2", SCENES[0]]),
                          ("nosetup", ["run", "--parallel", "2", SCENES[0]]),
                          ("one", ["run", "--setup", "sp", "--parallel", "1", SCENES[0]]),
                          ("nine", ["run", "--setup", "sp", "--parallel", "9", SCENES[0]])):
            out[key] = sh(*argv, ceiling=120)
        out["games_before_session"] = procs.pids() | driver.game_pids()
        start = sh("session", "start", "--setup", "sp", "--json", ceiling=400)
        try:
            pids |= {m["pid"] for m in json.loads(start.stdout).get("machines", []) if m.get("pid")}
        except ValueError:
            pass
        assert start.code == 0, f"{start}: {start.stdout[-600:]} {start.stderr[-600:]}"
        runs = set(sh.run_folders())
        out["session"] = sh("run", "--setup", "sp", "--parallel", "2", SCENES[0], ceiling=120)
        out["session_runs"] = set(sh.run_folders()) - runs
        out["session_pids"] = pids
        out["games_with_session"] = driver.game_pids()
        stop = sh("session", "stop", "--json", ceiling=180)
        assert stop.code == 0, f"{stop}: {stop.stderr[-300:]}"
        return out
    finally:
        procs.stop()
        try:
            if status_json(sh).get("session"):
                sh("session", "stop", "--json", ceiling=180)
        except Exception as e:  # noqa: BLE001
            ctx.log(f"M22: status or session stop after the refusals: {e!r}")
        stop_seen(ctx, procs.pids() | pids)


def kill_part(ctx):
    root, sh = project(ctx)
    done = {}

    def hook(st, out):
        if done:
            return
        w2 = workers_of(st).get("w2")
        if w2 and w2["state"] == "running" and w2.get("check_id") and (w2.get("p1") or {}).get("pid"):
            pid = w2["p1"]["pid"]
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30)
            done.update(pid=pid, check_id=w2["check_id"], at=time.time(), status=st)
            ctx.log(f"M22: ended w2's game, pid {pid}, by its id with taskkill /F during {w2['check_id']}")
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "3", *(SCENES * 3)], hook)
    out["after"] = status_json(sh)
    out["killed"] = done
    return out


def startfail_part(ctx):
    root, sh = project(ctx)
    done = {}

    def hook(st, out):
        if done:
            return
        w2 = workers_of(st).get("w2")
        if w2 and w2["state"] == "starting" and (w2.get("p1") or {}).get("pid"):
            pid = w2["p1"]["pid"]
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30)
            done.update(pid=pid, at=time.time(), status=st)
            ctx.log(f"M22: ended w2's game, pid {pid}, by its id with taskkill /F during its start")
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "3", *(SCENES * 2)], hook)
    out["after"] = status_json(sh)
    out["killed"] = done
    return out


def allbroke_part(ctx):
    root, sh = project(ctx)
    out = prun(ctx, sh, ["--setup", "sp", "--parallel", "2", CRASH, CRASH, *SCENES])
    out["after"] = status_json(sh)
    return out


def held_run(ctx, gb, args):
    """Holds `gb` GB with hold_memory.py, runs `run <args>` and stops the holder by its id, passed or failed."""
    root, sh = project(ctx)
    ready = ctx.work / "m22-hold-ready.txt"
    ready.unlink(missing_ok=True)
    free0 = free_gb()
    holder = subprocess.Popen([sys.executable, "-I", str(HERE / "hold_memory.py"), f"{gb:.2f}", str(ready), "1500"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ctx.log(f"M22: holding {gb:.2f} GB in process {holder.pid}; {free0:.2f} GB free before")
    try:
        for _ in range(240):
            if ready.exists() or holder.poll() is not None:
                break
            time.sleep(0.5)
        assert ready.exists(), f"the memory holder {holder.pid} did not get ready (exit {holder.poll()})"
        free1 = free_gb()
        ctx.log(f"M22: {free1:.2f} GB free with the holder")
        out = prun(ctx, sh, args)
        out["after"] = status_json(sh)
        out["free_before"], out["free_held"], out["held_gb"] = free0, free1, gb
        return out
    finally:
        driver.kill(holder.pid)
        try:
            holder.wait(timeout=30)
        except subprocess.TimeoutExpired:
            ctx.log(f"M22: the memory holder {holder.pid} did not end")
        ctx.log(f"M22: stopped the memory holder, process {holder.pid}, by its id")


def hold_for(ctx, target_free_at_ready):
    """The GB to hold so that, once w1's game holds its memory, `target_free_at_ready` GB are free."""
    game = keep(ctx).get("game_gb", 1.9)
    return max(0.25, free_gb() - game - target_free_at_ready)


def mem3_part(ctx):
    game = keep(ctx).get("game_gb", 1.9)
    per = game * 1.25
    target = 2 + 2.5 * per  # the middle of the free memory that holds exactly two more games
    out = None
    for attempt in (1, 2):
        out = held_run(ctx, hold_for(ctx, target) if out is None else max(0.25, out["held_gb"] + miss),
                       ["--setup", "sp", "--parallel", "8", *(SCENES * 2)])
        mem = (out["result"].get("parallel") or {}).get("memory") or {}
        out["attempt"] = attempt
        if mem.get("fits") == 2 or not mem.get("free_gb"):
            break
        # The free memory the run read missed the window of two more games: hold the difference more.
        miss = mem["free_gb"] - (2 + 2.5 * mem["per_game_gb"])
        ctx.log(f"M22: the run read {mem['free_gb']} GB free, {mem['fits']} more games; holding {miss:+.2f} GB more")
    return out


def mem1_part(ctx):
    game = keep(ctx).get("game_gb", 1.9)
    return held_run(ctx, hold_for(ctx, 2 + 0.5 * game * 1.25), ["--setup", "sp", "--parallel", "4", *SCENES])


def part(ctx, key):
    fn = {"p3": p3_part, "single": single_part, "p4": p4_part, "rep": rep_part, "ctrlc": ctrlc_part,
          "refuse": refuse_part, "kill": kill_part, "startfail": startfail_part, "allbroke": allbroke_part,
          "mem3": mem3_part, "mem1": mem1_part}[key]
    return once(ctx, key, fn)


# ================================================================ US-108

@check("US-108 RUN-08 SES-02 STP-02 RES-01 run --setup sp --parallel 3 of 24 passing executions starts w1 to w3, runs each once, prints a line per execution naming its worker, exits 0, and its one result file names every execution's worker and three workers asked and started", "start")
def us108_three(ctx):
    out = part(ctx, "p3")
    r, what = out["result"], "--parallel 3"
    valid(ctx, r, what)
    all_passed(out, what, SCENES * 3)
    workers = {c.get("worker") for c in r["checks"]}
    assert workers == {"w1", "w2", "w3"}, f"{what}: the executions name the workers {workers}, expected w1 to w3"
    p = r.get("parallel") or {}
    assert p.get("asked") == 3 and p.get("started") == 3, f"{what}: parallel asked {p.get('asked')}, started {p.get('started')}"
    ws = by_worker(r)
    assert sorted(ws) == ["w1", "w2", "w3"] and all(w["state"] == "finished" and SID.match(w["session_id"] or "")
                                                     for w in ws.values()), f"{what}: the workers {ws}"
    assert sum(w["executions"] for w in ws.values()) == 24, f"{what}: the workers' executions {[(n, w['executions']) for n, w in ws.items()]}"
    for name, w in ws.items():
        for machine, path in w["logs"].items():
            assert (out["folder"] / path).is_file(), f"{what}: {name}'s log of {machine}, {path}, is not in the run folder"
        assert w["logs"], f"{what}: {name} keeps no logs"
    lines = out["lines"]
    assert len(lines) == 24, f"{what}: {len(lines)} lines name an execution and its worker, expected 24:\n{out['answer'].stdout[-2500:]}"
    assert sorted((cid, w) for _, cid, w in lines) == sorted((c["check_id"], c["worker"]) for c in r["checks"]), \
        f"{what}: the lines' workers differ from the result file's"
    others = [ln for ln in out["answer"].stdout.splitlines() if not LINE.match(ln.strip())]
    for name in ("w1", "w2", "w3"):
        assert any(name in ln for ln in others), f"{what}: no line beside the executions' names the worker {name} it starts"
    nothing_left(out, what)


@check("US-108 RUN-08 with --parallel 4 the 24 executions take the whole command under 60 % of the time the same command takes without --parallel, with the same verdicts", "start")
def us108_faster(ctx):
    single, p4 = part(ctx, "single"), part(ctx, "p4")
    all_passed(single, "no --parallel", SCENES * 3)
    all_passed(p4, "--parallel 4", SCENES * 3)
    valid(ctx, p4["result"], "--parallel 4")
    started = (p4["result"].get("parallel") or {}).get("started")
    ratio = p4["seconds"] / single["seconds"]
    ctx.log(f"M22: --parallel 4 took {p4['seconds']:.1f} s, one game {single['seconds']:.1f} s: {ratio:.0%}, "
            f"{started} workers started, memory {(p4['result'].get('parallel') or {}).get('memory')}")
    assert started == 4, f"the machine did not hold four games: {p4['result'].get('parallel')}"
    assert ratio < 0.60, f"--parallel 4 took {p4['seconds']:.1f} s, {ratio:.0%} of one game's {single['seconds']:.1f} s"
    nothing_left(p4, "--parallel 4")
    nothing_left(single, "no --parallel")


@check("US-108 RUN-08 DM-09 --repeat 4 with --parallel 2 runs each check's four repeats over both workers, and the summary counts all four", "start")
def us108_repeat(ctx):
    out = part(ctx, "rep")
    r, what = out["result"], "--parallel 2 --repeat 4"
    valid(ctx, r, what)
    all_passed(out, what, [SCENES[0]] * 4 + [SCENES[1]] * 4)
    assert {c.get("worker") for c in r["checks"]} == {"w1", "w2"}, f"{what}: the workers {[c.get('worker') for c in r['checks']]}"
    reps = {x["check_id"]: x for x in r.get("repeats") or []}
    for cid in SCENES[:2]:
        x = reps.get(cid)
        assert x and x["outcome"] == "pass" and x["counts"]["pass"] == 4, f"{what}: the repeat summary of {cid}: {x}"
    summary = [ln for ln in out["answer"].stdout.splitlines() if not LINE.match(ln.strip())]
    for cid in SCENES[:2]:
        assert any(cid in ln and "pass" in ln and "4" in ln for ln in summary), f"{what}: no summary line of {cid}"
    nothing_left(out, what)


@check("US-108 RUN-08 SES-02 while a parallel run runs, status lists each worker with its session's state and its p1, and session start is refused with exit 4 naming the run", "start")
def us108_status(ctx):
    out = part(ctx, "p3")
    asked = out["asked"]
    assert asked, "status never showed the three workers running checks at once"
    st = asked["status"]
    assert st.get("session") is None, f"status gives a session while the workers run: {st.get('session')}"
    ws = workers_of(st)
    for name, w in ws.items():
        assert SID.match(w.get("session_id") or ""), f"{name}'s session id {w.get('session_id')!r}"
        assert w["p1"]["name"] == "p1" and w["p1"]["pid"], f"{name}'s p1: {w['p1']}"
    text = asked["text"].stdout
    for name in ("w1", "w2", "w3"):
        assert name in text and "p1" in text, f"`status` does not list {name} with its p1:\n{text}"
    start, run_id = asked["start"], (st.get("run") or {}).get("id") or out["result"]["run"]["id"]
    assert start.code == 4, f"{start}, expected exit 4: {message(start)[:400]}"
    assert run_id in message(start), f"session start does not name the run {run_id}: {message(start)[:400]}"
    assert len(workers_of(asked["status_after"])) == 3, f"status after the refused start: {asked['status_after']}"


@check("US-108 RUN-08 STP-02 after a parallel run, stopped with Ctrl+C or not, no game process of the run runs", "start")
def us108_nothing_left(ctx):
    for key in ("p3", "p4"):
        nothing_left(part(ctx, key), f"--parallel of {key}")
    out = part(ctx, "ctrlc")
    assert out["met"], "status never showed both workers running checks, so no Ctrl+C was sent"
    assert out["result"]["run"]["state"] == "stopped", f"the run after Ctrl+C: {out['result']['run']}"
    assert out["answer"].code == 2, f"the run stopped by Ctrl+C exited {out['answer'].code}, expected 2"
    assert len(out["pids"]) >= 2, f"the run's game processes seen: {out['pids']}"
    nothing_left(out, "--parallel 2 stopped by Ctrl+C")


@check("US-108 RUN-08 --parallel with a dedicated setup, with --each-setup, without --setup, or with 1 or 9 is refused with exit 3 saying why, and with a session running with exit 4", "start")
def us108_refused(ctx):
    out = part(ctx, "refuse")
    whys = {"ded": "singleplayer", "each": "each-setup", "nosetup": "--setup", "one": "8", "nine": "8"}
    for key, why in whys.items():
        a = out[key]
        assert a.code == 3, f"{a}, expected exit 3: {message(a)[:400]}"
        assert why in message(a), f"{a} does not say why ({why!r}): {message(a)[:400]}"
    assert not out["games_before_session"], f"the refused runs started game processes: {out['games_before_session']}"
    a = out["session"]
    assert a.code == 4, f"{a} with a session running, expected exit 4: {message(a)[:400]}"
    assert out["games_with_session"] <= out["session_pids"], \
        f"the refused run started game processes: {out['games_with_session'] - out['session_pids']}"


# ================================================================ US-109

@check("US-109 RUN-08 DM-05 SES-04 when w2's game is ended during an execution of --parallel 3, that execution ends invalid machine-lost naming w2, w2 is stopped, w1 and w3 run every execution left, and the result file names w2 and why it stopped", "start")
def us109_broken(ctx):
    out = part(ctx, "kill")
    r, k, what = out["result"], out["killed"], "--parallel 3, w2 ended"
    assert k, "status never showed w2 running a check with its p1, so nothing was ended"
    valid(ctx, r, what)
    lost = [c for c in r["checks"] if c.get("worker") == "w2" and c["outcome"] != "pass"]
    assert len(lost) == 1, f"{what}: w2's executions that did not pass: {[(c['check_id'], c['outcome']) for c in lost]}"
    c = lost[0]
    assert c["check_id"] == k["check_id"] and c["outcome"] == "invalid" and c["reason"]["kind"] == "machine-lost", \
        f"{what}: {c['check_id']} ended {c['outcome']} / {c['reason']}, expected {k['check_id']} invalid / machine-lost"
    assert "w2" in c["reason"]["message"], f"{what}: the reason does not name w2: {c['reason']['message']}"
    later = [x for x in r["checks"] if x.get("worker") == "w2" and x["started_at"] > c["started_at"]]
    assert not later, f"{what}: w2 took executions after it broke: {[x['check_id'] for x in later]}"
    bad = [o for o in outcomes(r) if o[1] != "pass" and o[3] != "w2"]
    assert not bad and not r["not_run"] and len(r["checks"]) == 24, \
        f"{what}: the others {bad}, not run {r['not_run']}, {len(r['checks'])} executions"
    w2 = by_worker(r).get("w2") or {}
    assert w2.get("state") == "broken" and w2.get("reason"), f"{what}: the result file's w2: {w2}"
    assert {by_worker(r)[n]["state"] for n in ("w1", "w3")} == {"finished"}, f"{what}: {by_worker(r)}"
    assert out["answer"].code == 2, f"{what}: {out['answer']}, expected exit 2 for one invalid"
    assert re.search(r"w2.*(broke|stopp)", out["answer"].stdout), f"{what}: no line says w2 broke or stopped"
    nothing_left(out, what)


@check("US-109 RUN-08 SES-04 when w2 fails its start, the result file names it with the reason of its start, and the run runs on the workers that started", "start")
def us109_start_failed(ctx):
    out = part(ctx, "startfail")
    r, what = out["result"], "--parallel 3, w2's start ended"
    assert out["killed"], "status never showed w2 starting with its p1, so nothing was ended"
    valid(ctx, r, what)
    ws = by_worker(r)
    w2 = ws.get("w2") or {}
    assert w2.get("state") == "failed" and w2.get("reason") and w2.get("executions") == 0, f"{what}: the result file's w2: {w2}"
    started = {n for n, w in ws.items() if w["state"] == "finished"}
    assert "w1" in started, f"{what}: the workers {ws}"
    all_passed(out, what, SCENES * 2)
    assert {c.get("worker") for c in r["checks"]} <= started, f"{what}: executions on {[c.get('worker') for c in r['checks']]}"
    assert (r.get("parallel") or {}).get("started") == len(started), f"{what}: parallel {r.get('parallel')}"
    assert "w2" in out["answer"].stdout and "fail" in out["answer"].stdout, f"{what}: no line names w2's failed start"
    nothing_left(out, what)


@check("US-109 RUN-08 OUT-02 when every worker has failed or broken, the executions not run are listed not-run session-broken and the command exits 2", "start")
def us109_all_gone(ctx):
    out = part(ctx, "allbroke")
    r, what = out["result"], "--parallel 2, every worker's game crashed"
    valid(ctx, r, what)
    ws = by_worker(r)
    assert ws and all(w["state"] in ("broken", "failed") for w in ws.values()) and ws["w1"]["state"] == "broken", \
        f"{what}: the workers {[(n, w['state'], w['reason']) for n, w in ws.items()]}"
    ran = outcomes(r)
    assert ran and all(o[0] == CRASH and o[1] == "invalid" and o[2] == "machine-lost" for o in ran), f"{what}: ran {ran}"
    nr = r["not_run"]
    assert len(ran) + len(nr) == 10, f"{what}: {len(ran)} ran and {len(nr)} not run, expected 10 in all"
    assert nr and all(n["reason"] == "session-broken" for n in nr), f"{what}: not run {[(n['check_id'], n['reason']) for n in nr]}"
    assert out["answer"].code == 2, f"{what}: {out['answer']}, expected exit 2"
    nothing_left(out, what)


@check("US-109 RUN-08 RES-04 the crash dumps of each worker's lost game are in the run folder under dumps/<worker>/<machine>/, where the result file names them", "start")
def us109_dumps(ctx):
    out = part(ctx, "allbroke")
    r, what = out["result"], "--parallel 2, every worker's game crashed"
    named = {}
    for name, w in by_worker(r).items():
        for m in w["machines"]:
            for path in (m.get("lost") or {}).get("dumps") or []:
                named[path] = name
    assert named, f"{what}: the result file names no crash dump of a worker's machine: {[(n, w['machines']) for n, w in by_worker(r).items()]}"
    missing = sorted(p for p in named if not (out["folder"] / p).is_file())
    stray = sorted(str(p.relative_to(out["folder"]).as_posix()) for p in (out["folder"] / "dumps").rglob("*")
                   if p.is_file() and not re.match(r"^dumps/w[1-8]/", p.relative_to(out["folder"]).as_posix()))
    assert not missing and not stray, \
        f"{what}: dumps the result file names that are not in the run folder: {missing}; dumps outside dumps/<worker>/: {stray}"
    for c in r["checks"]:
        for path in re.findall(r"dumps/\S+?\.(?:mdmp|bidmp)", (c["reason"] or {}).get("message", "")):
            assert path in named and named[path] == c["worker"], \
                f"{what}: {c['check_id']} on {c['worker']} names the dump {path}, which the result file does not list for that worker"


@check("US-109 STP-02 after a worker broke, failed its start, or every worker was gone, no game process of the run runs", "start")
def us109_nothing_left(ctx):
    for key in ("kill", "startfail", "allbroke"):
        nothing_left(part(ctx, key), key)


# ================================================================ US-110

def memory_lines(out, mem, what):
    text = out["answer"].stdout
    for value in (mem["free_gb"], mem["game_gb"]):
        assert f"{value:.2f}" in text, f"{what}: the run's lines do not give {value:.2f} GB:\n{text[:2500]}"


@check("US-110 ENV-02 RUN-08 with free memory for two more games once w1 is ready, --parallel 8 starts w1 to w3 and no other, and its lines and result file give 3 of 8 started, the free memory, one game's working set and that the machine holds no more", "start")
def us110_three(ctx):
    out = part(ctx, "mem3")
    r, what = out["result"], "--parallel 8 with memory held"
    valid(ctx, r, what)
    p = r.get("parallel") or {}
    mem = p.get("memory") or {}
    ctx.log(f"M22: held {out['held_gb']:.2f} GB, {out['free_held']:.2f} GB free; the run read {mem}")
    assert mem.get("fits") == 2, f"{what}: the harness missed the free memory of two more games: the run read {mem} " \
                                 f"(held {out['held_gb']:.2f} GB, {out['free_held']:.2f} GB free before the run)"
    assert mem["per_game_gb"] == round(mem["game_gb"] * 1.25, 2) or abs(mem["per_game_gb"] - mem["game_gb"] * 1.25) < 0.02, \
        f"{what}: {mem}"
    assert mem["fits"] == math.floor((mem["free_gb"] - mem["reserve_gb"]) / mem["per_game_gb"] + 1e-9), f"{what}: {mem}"
    assert p.get("asked") == 8 and p.get("started") == 3, f"{what}: asked {p.get('asked')}, started {p.get('started')}"
    ws = by_worker(r)
    assert sorted(ws) == [f"w{n}" for n in range(1, 9)], f"{what}: the workers {sorted(ws)}"
    assert all(ws[f"w{n}"]["state"] == "finished" for n in (1, 2, 3)), f"{what}: {ws}"
    assert all(ws[f"w{n}"]["state"] == "not-started" and ws[f"w{n}"]["reason"] for n in range(4, 9)), \
        f"{what}: {[(n, w['state'], w['reason']) for n, w in ws.items()]}"
    assert len(out["pids"]) == 3, f"{what}: {len(out['pids'])} game processes were seen: {sorted(out['pids'])}"
    text = out["answer"].stdout
    assert "3 of 8" in text and "holds no more" in text, f"{what}: the lines do not say 3 of 8 and that the machine holds no more:\n{text[:2500]}"
    memory_lines(out, mem, what)
    all_passed(out, what, SCENES * 2)
    nothing_left(out, what)


@check("US-110 ENV-02 RUN-08 when the free memory holds no game beside w1, the run runs on w1 alone, says so, and exits as a run without --parallel would", "start")
def us110_alone(ctx):
    out = part(ctx, "mem1")
    r, what = out["result"], "--parallel 4 with little memory free"
    valid(ctx, r, what)
    p = r.get("parallel") or {}
    mem = p.get("memory") or {}
    ctx.log(f"M22: held {out['held_gb']:.2f} GB, {out['free_held']:.2f} GB free; the run read {mem}")
    assert mem.get("fits") == 0, f"{what}: the harness missed a free memory of no further game: the run read {mem}"
    assert p.get("started") == 1 and {c.get("worker") for c in r["checks"]} == {"w1"}, f"{what}: {p}"
    assert len(out["pids"]) == 1, f"{what}: {len(out['pids'])} game processes were seen"
    assert "w1 alone" in out["answer"].stdout, f"{what}: the lines do not say the run runs on w1 alone:\n{out['answer'].stdout[:2000]}"
    memory_lines(out, mem, what)
    all_passed(out, what, SCENES)
    nothing_left(out, what)


@check("US-110 HLT-01 no execution of the two runs with memory held ends invalid unhealthy", "start")
def us110_healthy(ctx):
    for key in ("mem3", "mem1"):
        r = part(ctx, key)["result"]
        bad = [o for o in outcomes(r) if o[2] == "unhealthy"]
        assert not bad, f"{key}: executions ended invalid / unhealthy: {bad}"
