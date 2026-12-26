r"""The checks of M24 Hear a chosen client: US-113 and US-114.

Each part starts and stops what it needs itself, once per repeat (`--repeat`), with no session running before it,
in the project `m24` of its own in the work folder. Its `tests\` holds the checks of `engineering/acceptance/m24/`;
its setups are `ded` (a dedicated server with two clients and the late client p3), `hc` (the same with a headless
client, which only refused requests name, so it never starts and a session holds at most four games) and `sp`
(singleplayer), each loading `@skd_fixture` alone, watched in a staged copy of its installed sources. A new `.sqf`
in the staged copy makes a reload `game-restart` and changes nothing in the installed copy.

Whether a client is silent is read from the options of its process, as INT-AR-02 gives them (M24, exit criterion 1):
`-noSound` on the command line or not. What is heard is the owner's, in the demo. A thread reads the command lines of
the game processes while a part runs, so a client that leaves before the part ends is judged too. A command line
holds the session's password, so only the options without a value, the machine and its start number are kept.

Per repeat:

- `refuse`, no game: every request of US-114 1 and 3 through the command line and through `shakedown mcp`.
- `named`: `run --setup ded --sound p2` of a check that hands over to p2; the requests of US-114 2 while that session
  runs, by command and by tool; `run US-113-rejoin` (p2 and p1 leave and join again, p3 joins); a `reload` at level
  `game-restart`; `session stop`.
- `late`: `session start --setup ded --sound p1 --sound p3`, `run US-113-late`, `session stop`.
- `silent`: `session start --setup ded`, `run US-113-late`, `session stop`; then `run --setup sp US-113-plain`.
- `sp`: `session start --setup sp --sound p1`, a `reload` at level `game-restart`, `session stop`.
- `tools`: `session_start` of `sp` with `sound` `["p1"]`, `session stop`; `run_start` of the hand over with `setup`
  `ded` and `sound` `["p2"]`, `session stop`.
"""

import re
import shutil
import threading
import time
import traceback
from pathlib import Path

from . import driver, win
from .core import check
from .m08 import game_folder
from .m11 import machines, result_of, status_of
from .m13 import mcp_json, need_quiet
from .m15 import machine_fault, only, session_pids, text_run, tidy, valid, value_of
from .mcp import Mcp, structured, tool_error

ACC = Path(__file__).resolve().parent.parent
HAND, REJOIN, LATE, PLAIN = "US-113-hand-over", "US-113-rejoin", "US-113-late", "US-113-plain"
MUTE = "-nosound"
OTHERS = sorted(["-filepatching", "-debug", "-window", "-nopause", "-nopauseaudio", "-skipintro", "-nosplash"])
DED, SP = ["p1", "p2", "p3"], ["p1"]

# The requests refused with exit 3 and `bad-arguments` with no session running (US-114 1): the command, the tool with
# its arguments, and the setup's game clients the refusal must name.
NOT_A_CLIENT = [
    (["session", "start", "--setup", "ded", "--sound", "server"],
     "session_start", {"setup": "ded", "sound": ["server"]}, DED),
    (["session", "start", "--setup", "hc", "--sound", "hc1"],
     "session_start", {"setup": "hc", "sound": ["hc1"]}, DED),
    (["session", "start", "--setup", "ded", "--sound", "p2", "--sound", "p9"],
     "session_start", {"setup": "ded", "sound": ["p2", "p9"]}, DED),
    (["session", "start", "--setup", "sp", "--sound", "p2"],
     "session_start", {"setup": "sp", "sound": ["p2"]}, SP),
    (["run", "--setup", "ded", "--sound", "server", HAND],
     "run_start", {"setup": "ded", "sound": ["server"], "ids": [HAND]}, DED),
    (["run", "--setup", "hc", "--sound", "hc1", HAND],
     "run_start", {"setup": "hc", "sound": ["hc1"], "ids": [HAND]}, DED),
    (["run", "--setup", "ded", "--sound", "p9", HAND],
     "run_start", {"setup": "ded", "sound": ["p9"], "ids": [HAND]}, DED),
    (["run", "--setup", "sp", "--sound", "server", PLAIN],
     "run_start", {"setup": "sp", "sound": ["server"], "ids": [PLAIN]}, SP),
]
# US-114 3: the same, with what the refusal must name to say why: the option, which the tool may write as its argument.
NO_SUCH_RUN = [
    (["run", "--each-setup", "--sound", "p1", PLAIN],
     "run_start", {"each_setup": True, "sound": ["p1"], "ids": [PLAIN]}, "--each-setup"),
    (["run", "--setup", "sp", "--parallel", "2", "--sound", "p1", PLAIN],
     "run_start", {"setup": "sp", "parallel": 2, "sound": ["p1"], "ids": [PLAIN]}, "--parallel"),
    (["run", "--sound", "p1", PLAIN],
     "run_start", {"sound": ["p1"], "ids": [PLAIN]}, "--setup"),
]
# US-114 2: refused with exit 4 and `session-exists` while the session of `ded` whose p2 has its sound on runs.
WHILE_RUNNING = [
    (["run", "--sound", "p1"], {"sound": ["p1"]}),
    (["run", "--setup", "ded", "--sound", "p1", LATE], {"setup": "ded", "sound": ["p1"], "ids": [LATE]}),
    (["run", "--setup", "ded", "--sound", "p2", LATE], {"setup": "ded", "sound": ["p2"], "ids": [LATE]}),
    (["run", "--setup", "sp", "--sound", "p1", PLAIN], {"setup": "sp", "sound": ["p1"], "ids": [PLAIN]}),
]


# ================================================================ the project

def keep(ctx):
    if not hasattr(ctx, "m24_keep"):
        ctx.m24_keep = {}
    return ctx.m24_keep


def project(ctx):
    store = keep(ctx)
    if "project" not in store:
        root = ctx.work / "m24"
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(ACC / "m24", root / "tests")
        mcp_json(root)
        game = game_folder(ctx.project)
        stage = root / "stage" / "skdfx" / "addons"
        shutil.copytree(Path(ctx.install) / "fixtures" / "skdfx" / "addons", stage)
        store["functions"] = stage / "main" / "functions"
        (root / "shakedown.toml").write_text(
            f"game = '{game}'\n\n[mods.fixture]\npath = '{game / '@skd_fixture'}'\npatch = \"skdfx_main\"\n"
            f"source = '{stage}'\nprefix = 'skdfx\\addons'\n\n"
            "[setups.ded]\nmode = \"dedicated\"\nclients = 2\nlate = 1\nmods = [\"fixture\"]\n\n"
            "[setups.hc]\nmode = \"dedicated\"\nclients = 2\nlate = 1\nheadless = 1\nmods = [\"fixture\"]\n\n"
            "[setups.sp]\nmode = \"singleplayer\"\nmods = [\"fixture\"]\n", encoding="utf-8")
        store["project"] = (root, driver.Shakedown(ctx.sh.exe, root, ctx.log))
    return store["project"]


def once(ctx, key, fn):
    """Runs a part once per repeat and keeps its value or its error; the checks of that repeat share it."""
    store = keep(ctx)
    k = (key, getattr(ctx, "repeat_n", 1))
    if k not in store:
        root, _ = project(ctx)
        for attempt in range(1, 4):
            began = time.time()
            try:
                store[k] = fn(ctx)
                break
            except Exception as e:  # noqa: BLE001
                ctx.log(f"M24 part {k}: {traceback.format_exc()}")
                store[k] = e
                fault = machine_fault(root, began)
                if not fault or attempt == 3:
                    break
                ctx.log(f"M24 part {k}: a game process could not read a base-game file ({fault}); the machine, "
                        f"not the framework. Starting the part again, attempt {attempt + 1} of 3")
    value = store[k]
    if isinstance(value, Exception):
        raise AssertionError(f"the M24 part {key} failed: {value!r}")
    return value


# ================================================================ the options of the game processes

class Options:
    """Reads the command lines of the game processes about once a second in a thread of its own, at most `ceiling`
    s, and keeps for each start of a machine, such as ("p2", 1), its options without a value, in lower case. Windows
    gives an empty command line for a process that is just starting or ending, so `unnamed` keeps only the ids of
    game processes whose command line named no machine in any reading."""

    def __init__(self, ceiling=1200):
        self.starts, self.unnamed, self.pids = {}, set(), set()
        self.reads, self.ceiling = 0, ceiling
        self.named = set()
        self.done = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def read(self):
        for pid, (_, image, line) in win.processes().items():
            if image.lower() not in ("arma3_x64.exe", "arma3server_x64.exe"):
                continue
            self.pids.add(pid)
            name = re.search(r"-name=(\w+)", line)
            start = re.search(r'-profiles="?[^\"]*?machines[\\/](\w+)-(\d+)', line)
            if not name or not start or name[1] != start[1]:
                self.unnamed |= {pid} - self.named
                continue
            self.named.add(pid)
            self.unnamed.discard(pid)
            words = re.findall(r'(?:^|\s)"?(-[A-Za-z]+)"?(?=\s|$)', line)
            self.starts[(name[1], int(start[2]))] = sorted(w.lower() for w in words)
        self.reads += 1

    def _loop(self):
        began = time.monotonic()
        while not self.done.is_set() and time.monotonic() - began < self.ceiling:
            try:
                self.read()
            except Exception:  # noqa: BLE001 - one missed reading is not a verdict
                pass
            self.done.wait(1)

    def stop(self):
        self.done.set()
        self.thread.join(timeout=130)
        return self


def watched(ctx, fn):
    """Runs one session's work with the options read beside it, then stops what is left of the session."""
    _, sh = project(ctx)
    need_quiet(sh)
    options, pids, out = Options(), set(), {}
    out["options"] = options
    try:
        fn(sh, pids, out)
    finally:
        options.stop()
        tidy(ctx, sh, pids | options.pids)
        ctx.log(f"M24 options: {options.starts}")
    return out


def start(sh, pids, *args):
    answer = sh("session", "start", *args, "--json", ceiling=400)
    session = answer.json()
    pids |= {m["pid"] for m in session.get("machines", []) if m.get("pid")}
    assert answer.code == 0 and session.get("state") == "ready", \
        f"{answer}: {session.get('state')} {session.get('reason')}"
    return session


def restart(ctx, sh, pids):
    """A reload at level game-restart, asked for by a new `.sqf` in the staged copy."""
    new = keep(ctx)["functions"] / "fn_new.sqf"
    before = status_of(sh)
    new.write_text("true\n", encoding="utf-8")
    try:
        answer = sh("reload", "--json", ceiling=500)
    finally:
        new.unlink()
    after = status_of(sh)
    pids |= session_pids(before) | session_pids(after)
    return {"answer": answer, "before": before, "after": after}


# ================================================================ the parts

def refuse_part(ctx):
    root, sh = project(ctx)
    need_quiet(sh)
    sessions = root / ".shakedown" / "sessions"

    def made():
        return (sorted(p.name for p in sessions.iterdir()) if sessions.is_dir() else []), sh.run_folders()

    before, options, out = made(), Options(), {"cli": [], "tool": []}
    try:
        cases = NOT_A_CLIENT + NO_SUCH_RUN
        for args, _, _, _ in cases:
            a = sh(*args, ceiling=400)
            out["cli"].append(a)
            ctx.log(f"M24 refused: {a.stdout.strip()} {a.stderr.strip()}")
        with Mcp(root, ctx.install, ctx.log) as m:
            for _, tool, arguments, _ in cases:
                r = m.call(tool, arguments)[0]
                out["tool"].append(r)
                ctx.log(f"M24 refused: {r.get('content')}")
        out["status"] = status_of(sh)
        reads = options.reads
        for _ in range(60):  # one whole reading after the last refusal, so a process it started is seen
            if options.reads >= reads + 2:
                break
            time.sleep(0.5)
        out["read_after"] = options.reads - reads
        out["made"] = (before, made())
    finally:
        options.stop()
        tidy(ctx, sh, set(options.pids))
    out["options"] = options
    return out


def as_it_is(sh):
    """What a refusal must leave as it was: the session, its machines' processes and starts, p2's place, the runs."""
    st = status_of(sh)
    return {"id": st["session"]["id"], "state": st["session"]["state"], "run": st.get("run"),
            "machines": {n: (m["pid"], m["start"], m["state"]) for n, m in machines(st).items()},
            "p2": value_of(sh("exec", "--machine", "p2", "--code", "getPosASL player", "--json", ceiling=60), "p2"),
            "runs": sh.run_folders()}


def named_part(ctx):
    root, _ = project(ctx)

    def work(sh, pids, out):
        first = text_run(sh, "--setup", "ded", "--sound", "p2", HAND, ceiling=900)
        out["first"] = first
        ctx.log(f"M24 hand over: {first['answer'].stdout} {first['answer'].stderr}")
        out["status"] = status_of(sh)
        pids |= session_pids(out["status"])
        out["before"] = as_it_is(sh)
        out["cli"], out["tool"] = [], []
        for args, _ in WHILE_RUNNING:
            a = sh(*args, ceiling=900)
            out["cli"].append(a)
            ctx.log(f"M24 refused: {a.stdout.strip()} {a.stderr.strip()}")
        with Mcp(root, ctx.install, ctx.log) as m:
            for _, arguments in WHILE_RUNNING:
                r = m.call("run_start", arguments)[0]
                out["tool"].append(r)
                ctx.log(f"M24 refused: {r.get('content')}")
        out["after"] = as_it_is(sh)
        out["rejoin"] = result_of(sh("run", REJOIN, "--json", ceiling=900))
        out["reload"] = restart(ctx, sh, pids)

    return watched(ctx, work)


def late_part(ctx):
    def work(sh, pids, out):
        start(sh, pids, "--setup", "ded", "--sound", "p1", "--sound", "p3")
        out["late"] = result_of(sh("run", LATE, "--json", ceiling=600))
    return watched(ctx, work)


def silent_part(ctx):
    def ded(sh, pids, out):
        start(sh, pids, "--setup", "ded")
        out["late"] = result_of(sh("run", LATE, "--json", ceiling=600))

    def sp(sh, pids, out):
        out["run"] = result_of(sh("run", "--setup", "sp", PLAIN, "--json", ceiling=600))
    return {"ded": watched(ctx, ded), "sp": watched(ctx, sp)}


def sp_part(ctx):
    def work(sh, pids, out):
        start(sh, pids, "--setup", "sp", "--sound", "p1")
        out["reload"] = restart(ctx, sh, pids)
    return watched(ctx, work)


def tools_part(ctx):
    root, _ = project(ctx)

    def by_session_start(sh, pids, out):
        with Mcp(root, ctx.install, ctx.log) as m:
            session = structured(m.call("session_start", {"setup": "sp", "sound": ["p1"]})[0])
            for _ in range(200):
                if session["state"] != "starting":
                    break
                time.sleep(1)
                session = structured(m.call("status")[0])["session"]
            out["session"] = session

    def by_run_start(sh, pids, out):
        with Mcp(root, ctx.install, ctx.log) as m:
            begun = structured(m.call("run_start", {"setup": "ded", "sound": ["p2"], "ids": [HAND]})[0])
            for _ in range(12):
                state = structured(m.call("run_status", {"run_id": begun["run_id"], "wait_s": 45})[0])
                if state["state"] in ("finished", "stopped"):
                    break
            out["result"] = structured(m.call("run_result", {"run_id": begun["run_id"]})[0])
            out["status"] = structured(m.call("status")[0])
    return {"session_start": watched(ctx, by_session_start), "run_start": watched(ctx, by_run_start)}


PARTS = {"refuse": refuse_part, "named": named_part, "late": late_part, "silent": silent_part, "sp": sp_part,
         "tools": tools_part}


def part(ctx, key):
    return once(ctx, key, PARTS[key])


# ================================================================ judging

def heard(options, want, what, every=True):
    """`want` gives each start of a game client and whether its sound is on; with `every`, those are all the starts
    the part saw. The other options of INT-AR-02 stay, `-noPauseAudio`, which keeps the sound on without the focus,
    among them."""
    assert not options.unnamed, f"{what}: the command lines of {sorted(options.unnamed)} name no machine"
    got = {k: v for k, v in options.starts.items() if re.fullmatch(r"p\d+", k[0])}
    if every:
        assert set(got) == set(want), \
            f"{what}: the starts of game clients seen are {sorted(got)}, expected {sorted(want)}"
    for k, on in want.items():
        assert k in got, f"{what}: no process of {k[0]}, start {k[1]}, was seen: {sorted(got)}"
        assert [w for w in got[k] if w != MUTE] == OTHERS, \
            f"{what}: {k[0]}, start {k[1]}, has the options {got[k]}, expected {OTHERS} beside {MUTE}"
        assert (MUTE not in got[k]) == on, \
            f"{what}: {k[0]}, start {k[1]}, runs {'silent' if on else 'with its sound on'}"


def all_pass(r, cid, what):
    ex = only(r["result"], cid)
    assert ex["outcome"] == "pass", f"{what}: {cid} ended {ex['outcome']} {ex.get('reason')}"


def restarted(r, names, what):
    a, out = r["answer"], r["answer"].json()
    assert a.code == 0 and out["state"] == "done" and out["level"] == "game-restart", f"{what}: {a}: {a.stdout[:600]}"
    before, after = machines(r["before"]), machines(r["after"])
    for n in names:
        assert after[n]["pid"] != before[n]["pid"] and after[n]["start"] == before[n]["start"] + 1, \
            f"{what}: {n} went from start {before[n]['start']} to {after[n]['start']}: not a game restart"


def says(text, words, what):
    missing = [w for w in words if not re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", text)]
    assert not missing, f"{what}: the refusal does not name {missing}: {text!r}"


# ================================================================ US-113

@check("US-113 MAN-03 MAN-01 run --setup ded --sound p2 of a check that hands over to p2 leaves the session up and ready with p2's game started with its sound on and p1's with -noSound, both with -noPauseAudio (what is heard is the owner's)", "start", repeat=True)
def us113_run(ctx):
    d = part(ctx, "named")
    a = d["first"]["answer"]
    assert a.code == 0 and d["first"]["result"], f"{a}: {a.stdout[-600:]} {a.stderr[-400:]}"
    valid(ctx, d["first"]["result"], "the hand over's run")
    ex = only(d["first"]["result"], HAND)
    assert ex["outcome"] == "pass" and (ex.get("handed_over") or {}).get("machine") == "p2", \
        f"{HAND} ended {ex['outcome']} {ex.get('reason')}, handed_over {ex.get('handed_over')}"
    s = d["status"]["session"]
    assert s and s["state"] == "ready", f"the session after the hand over: {s and s['state']}"
    heard(d["options"], {("p1", 1): False, ("p2", 1): True}, "run --setup ded --sound p2", every=False)


@check("US-113 MAN-03 MCH-01 session start --setup ded --sound p1 --sound p3 starts p1 with its sound on and p2 silent, and the late p3 has its sound on when it joins", "start", repeat=True)
def us113_late(ctx):
    d = part(ctx, "late")
    all_pass(d["late"], LATE, "the late join")
    heard(d["options"], {("p1", 1): True, ("p2", 1): False, ("p3", 1): True}, "session start --sound p1 --sound p3")


@check("US-113 MAN-03 AGT-01 the tools session_start with sound p1 in singleplayer and run_start with sound p2 on ded, which hands over to p2, start those clients with their sound on and p1 of ded silent", "start", repeat=True)
def us113_tools(ctx):
    d = part(ctx, "tools")
    s = d["session_start"]["session"]
    assert s["state"] == "ready", f"session_start: {s['state']} {s.get('reason')}"
    heard(d["session_start"]["options"], {("p1", 1): True}, "session_start of sp with sound p1")
    r = d["run_start"]
    assert (r["result"].get("handed_over") or {}).get("machine") == "p2", f"run_result: {str(r['result'])[:500]}"
    assert r["status"]["session"] and r["status"]["session"]["state"] == "ready", f"status: {r['status']['session']}"
    heard(r["options"], {("p1", 1): False, ("p2", 1): True}, "run_start of ded with sound p2")


@check("US-113 MAN-03 without --sound every game client is silent: p1, p2 and the late p3 of session start --setup ded, and p1 of run --setup sp", "start", repeat=True)
def us113_silent(ctx):
    d = part(ctx, "silent")
    all_pass(d["ded"]["late"], LATE, "the late join")
    heard(d["ded"]["options"], {("p1", 1): False, ("p2", 1): False, ("p3", 1): False}, "session start --setup ded")
    all_pass(d["sp"]["run"], PLAIN, "run --setup sp")
    heard(d["sp"]["options"], {("p1", 1): False}, "run --setup sp")


@check("US-113 MAN-03 MCH-01 RLD-01 in the session of --sound p2, p2 has its sound on again after it leaves and joins and after a reload that restarts the game, while p1 and the late p3 stay silent", "start", repeat=True)
def us113_again(ctx):
    d = part(ctx, "named")
    all_pass(d["rejoin"], REJOIN, "the rejoins")
    # p3 is in the session until the reset before the next check, so the reload starts it again too.
    restarted(d["reload"], ["server", "p1", "p2", "p3"], "the reload")
    heard(d["options"], {("p1", 1): False, ("p2", 1): True, ("p2", 2): True, ("p1", 2): False, ("p3", 1): False,
                         ("p1", 3): False, ("p2", 3): True, ("p3", 2): False}, "the session of --sound p2")


@check("US-113 MAN-03 RLD-01 in singleplayer session start --setup sp --sound p1 starts the game with its sound on, and it has it on again after a reload that restarts the game", "start", repeat=True)
def us113_sp(ctx):
    d = part(ctx, "sp")
    restarted(d["reload"], ["p1"], "the reload")
    heard(d["options"], {("p1", 1): True, ("p1", 2): True}, "session start --setup sp --sound p1")


# ================================================================ US-114

def nothing_started(d):
    assert d["read_after"] >= 2, f"the game processes were read {d['read_after']} times after the last refusal"
    assert not d["options"].pids, f"game processes started: {sorted(d['options'].pids)}"
    assert d["status"].get("session") is None, f"status shows a session: {d['status']['session']}"
    before, after = d["made"]
    assert before == after, f"the refusals left session or run folders: {before} before, {after} after"


@check("US-114 MAN-03 session start and run --setup with --sound naming server, a headless client or a machine the setup does not have exit 3 before any game process starts, naming the setup's game clients, the late p3 included", "start", repeat=True)
def us114_not_a_client(ctx):
    d = part(ctx, "refuse")
    for (_, _, _, clients), a in zip(NOT_A_CLIENT, d["cli"]):
        text = a.stdout + a.stderr
        assert a.code == 3, f"{a}: {text[:500]}"
        says(text, clients, str(a))
    nothing_started(d)


@check("US-114 MAN-03 RUN-08 run --sound p1 with --each-setup, with --parallel, or with no --setup and no session exits 3 and says why, with no game process started", "start", repeat=True)
def us114_no_such_run(ctx):
    d = part(ctx, "refuse")
    for (_, _, _, word), a in zip(NO_SUCH_RUN, d["cli"][len(NOT_A_CLIENT):]):
        text = a.stdout + a.stderr
        assert a.code == 3, f"{a}: {text[:500]}"
        says(text, ["--sound", word], str(a))
    nothing_started(d)


@check("US-114 MAN-03 AGT-02 session_start and run_start refuse the same requests with bad-arguments, naming the setup's game clients or saying why, with no game process started", "start", repeat=True)
def us114_tools(ctx):
    d = part(ctx, "refuse")
    for n, (_, tool, arguments, want) in enumerate(NOT_A_CLIENT + NO_SUCH_RUN):
        text = tool_error(d["tool"][n], "bad-arguments")
        if n < len(NOT_A_CLIENT):
            says(text, want, f"{tool} {arguments}")
        else:
            for word in ("sound", want.strip("-").replace("-", "[-_]")):
                assert re.search(rf"(?<![\w-])(--)?{word}(?![\w-])", text), \
                    f"{tool} {arguments}: the refusal does not name {word}: {text!r}"
    nothing_started(d)


def sound_at_start(text, stop, what):
    assert re.search(r"sound\b.*\b(chosen|choose)\b.*\bsession starts", text, re.I | re.S), \
        f"{what}: the refusal does not say that sound is chosen when a session starts: {text!r}"
    assert re.search(stop, text), f"{what}: the refusal does not name session stop: {text!r}"


@check("US-114 MAN-03 SES-02 run --sound while a session runs, with no --setup, with its own setup and the client it has on or another, or with another setup, exits 4 saying that sound is chosen when a session starts and naming shakedown session stop; run_start returns session-exists; the session, its processes, p2's place and the runs stay as they were", "start", repeat=True)
def us114_running(ctx):
    d = part(ctx, "named")
    for a in d["cli"]:
        text = a.stdout + a.stderr
        assert a.code == 4, f"{a}: {text[:500]}"
        sound_at_start(text, "shakedown session stop", str(a))
    for (_, arguments), r in zip(WHILE_RUNNING, d["tool"]):
        sound_at_start(tool_error(r, "session-exists"), "session[_ ]stop", f"run_start {arguments}")
    before, after = dict(d["before"]), dict(d["after"])
    away = max(abs(x - y) for x, y in zip(before.pop("p2"), after.pop("p2")))
    assert away < 0.1, f"p2 moved {away:.2f} m over the refusals"
    assert before == after, f"the refusals changed the session: {before} before, {after} after"
