r"""The checks of M20 One project file, many machines: US-099, US-100, US-101 and the milestone's exit criteria 2 and 4.

Every check starts and stops what it needs itself, once, with no session running before it, in projects of its own
in the work folder. Each project's `tests\` holds the checks of `engineering/acceptance/m20/`, and its `shakedown.toml`
declares CBA (`patch = "cba_main"`) and the setups `sp` (singleplayer with CBA), `ded` (a dedicated server with one
client and CBA) and `plain` (singleplayer with no mod). Which of the two files names `game`, CBA's `path` and
`base_port` differs per project.

- US-099: one singleplayer session with both folders in `shakedown.local.toml` alone; one with folders in
  `shakedown.toml` that do not exist and the right ones in the local file, with CBA's version pinned in
  `shakedown.toml`; one dedicated session with `base_port` in both files; one singleplayer session with no local file.
- US-100: the four wrong local files, each against three commands and three tools.
- US-101: a mod with no folder beside a held port, refused by command and tool, then the setup without the mod
  started; no `game` in either file; and the file each gap names.
- Exit criterion 4: the messages of the pages, each made again with a file written so that the line numbers are the
  page's own and compared as printed; and the quickstarts of `README.md` and `docs/quickstart.md` followed from an
  empty folder, with their files, checks and commands taken out of the pages themselves.

A page's sample output and the command's are compared with ids, process ids, times, numbers and paths masked.
"""

import json
import re
import shutil
import socket
import subprocess
from pathlib import Path

from . import driver
from .core import check
from .m04 import message
from .m08 import game_folder
from .m12 import cba_folder
from .m13 import Procs, mcp_json, need_quiet
from .m16 import start, tidy
from .mcp import Mcp, structured, tool_error

ACC = Path(__file__).resolve().parent.parent
LOCAL = "shakedown.local.toml"
MOD_CHECK, WORLD_CHECK, PLAIN_CHECK = "US-099-mod", "US-099-world", "US-101-plain"
SHARED_PORT, LOCAL_PORT = 2702, 2802


# ================================================================ the projects

def shared(game=None, cba=None, base_port=None, version=None):
    """The shakedown.toml of a project, with only the folders given."""
    out = f"game = '{game}'\n" if game else ""
    out += f"base_port = {base_port}\n" if base_port else ""
    out += "tests = \"tests\"\n\n[mods.cba]\npatch = \"cba_main\"\n"
    out += f"path = '{cba}'\n" if cba else ""
    out += f"version = \"{version}\"\n" if version else ""
    return out + ("\n[setups.sp]\nmode = \"singleplayer\"\nmods = [\"cba\"]\n\n"
                  "[setups.ded]\nmode = \"dedicated\"\nclients = 1\nmods = [\"cba\"]\nworld = \"Stratis\"\n"
                  "start_timeout = 300\n\n[setups.plain]\nmode = \"singleplayer\"\nmods = []\n")


def local(game=None, cba=None, base_port=None):
    out = f"game = '{game}'\n" if game else ""
    out += f"base_port = {base_port}\n" if base_port else ""
    return out + (f"\n[mods.cba]\npath = '{cba}'\n" if cba else "")


def make(ctx, name, toml, local_toml=None, tests=True):
    """A fresh project: (root, its command line)."""
    root = ctx.work / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir()
    if tests:
        shutil.copytree(ACC / "m20", root / "tests")
    mcp_json(root)
    (root / "shakedown.toml").write_text(toml, encoding="utf-8")
    if local_toml is not None:
        (root / LOCAL).write_text(local_toml, encoding="utf-8")
    return root, driver.Shakedown(ctx.sh.exe, root, ctx.log)


def folders(ctx):
    return game_folder(ctx.project), cba_folder(ctx.project)


def held(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", port))
    return s


def udp_ports(pid):
    out = subprocess.run(["netstat", "-ano", "-p", "UDP"], capture_output=True, text=True, timeout=60).stdout
    return {int(r[1].rsplit(":", 1)[1]) for r in (line.split() for line in out.splitlines())
            if len(r) == 4 and r[0] == "UDP" and r[3] == str(pid)}


def session(ctx, sh, setup, act):
    """Starts a session, which must end ready, calls act(Session JSON), and stops it. A start lost to
    `Error 20 reading file` of a base-game file starts again, at most three times in all."""
    need_quiet(sh)
    pids = set()
    try:
        for attempt in range(1, 4):
            answer, s = start(sh, setup, pids)
            reason = json.dumps((s or {}).get("reason") or {})
            if answer.code == 0 or "Error 20 reading file" not in reason or attempt == 3:
                break
            ctx.log("M20: a game process could not read a base-game file; the machine, not the framework. Again")
            sh("session", "stop", "--json", ceiling=180)
        assert answer.code == 0 and s and s.get("state") == "ready", \
            f"{answer}: {s and s.get('state')} {reason[:600]} {answer.stderr[-600:]}"
        act(s)
        stop = sh("session", "stop", "--json", ceiling=180)
        assert stop.code == 0, f"{stop}: {stop.stderr[-300:]}"
    finally:
        tidy(ctx, sh, pids)


def run_checks(sh, ids):
    """Runs the checks, all of which must pass; returns {machine: {mod: entry}} of the result file."""
    answer = sh("run", *ids, "--json", ceiling=600)
    result = json.loads(Path(answer.json()["result_file"]).read_text(encoding="utf-8"))
    ended = {c["check_id"]: c["outcome"] for c in result["checks"]}
    assert answer.code == 0 and ended == {i: "pass" for i in ids}, \
        f"{answer}: {ended} {[c.get('reason') for c in result['checks']]}"
    return {m["name"]: {x["mod"]: x for x in m["mods"]} for m in result["session"]["machines"]}


def no_games(before, procs, what):
    procs.stop()
    started = (procs.pids() | driver.game_pids()) - before
    assert not started, f"{what}: game processes started: {sorted(started)}"


# ================================================================ US-099

@check("US-099 CFG-03 CFG-01 a shakedown.toml with no game and no path for CBA and a shakedown.local.toml with both: session start of sp ends ready, a run passes and its result file records CBA's version", "start")
def us099_local_names(ctx):
    game, cba = folders(ctx)
    _, sh = make(ctx, "m20local", shared(), local(game, cba))

    def act(_):
        mods = run_checks(sh, [MOD_CHECK])
        assert mods["p1"]["cba"].get("version"), f"the result file records {mods['p1']}"
        ctx.m20_version = mods["p1"]["cba"]["version"]
        ctx.log(f"M20: CBA {ctx.m20_version} recorded on p1")
    session(ctx, sh, "sp", act)


@check("US-099 CFG-03 a shakedown.toml whose game and CBA path do not exist and a shakedown.local.toml with the right ones: session start of sp ends ready, and the patch of shakedown.toml still gives CBA's version in the result file", "start")
def us099_local_wins(ctx):
    game, cba = folders(ctx)
    nowhere = ctx.work / "m20-nowhere"
    version = getattr(ctx, "m20_version", None)  # pinned where the first US-099 check found it
    _, sh = make(ctx, "m20wins", shared(nowhere / "Arma 3", nowhere / "cba", version=version), local(game, cba))

    def act(_):
        mods = run_checks(sh, [MOD_CHECK])
        assert mods["p1"]["cba"].get("patch") == "cba_main" and mods["p1"]["cba"].get("version"), f"{mods['p1']}"
    session(ctx, sh, "sp", act)


@check("US-099 CFG-03 with base_port in both files the server of a dedicated session holds the port of shakedown.local.toml and none of shakedown.toml's, and the game, CBA's path and patch and the world of shakedown.toml hold", "start")
def us099_port(ctx):
    game, cba = folders(ctx)
    _, sh = make(ctx, "m20port", shared(game, cba, SHARED_PORT), local(base_port=LOCAL_PORT))

    def act(s):
        server = {m["name"]: m for m in s["machines"]}["server"]
        ports = udp_ports(server["pid"])
        ctx.log(f"M20: the server, pid {server['pid']}, holds the UDP ports {sorted(ports)}")
        assert LOCAL_PORT in ports, f"the server holds {sorted(ports)}, not {LOCAL_PORT}"
        assert not ports & set(range(SHARED_PORT, SHARED_PORT + 5)), f"the server holds {sorted(ports)}"
        mods = run_checks(sh, [MOD_CHECK, WORLD_CHECK])
        assert all(mods[m]["cba"].get("version") for m in ("server", "p1")), f"{mods}"
    session(ctx, sh, "ded", act)


@check("US-099 CFG-03 M20 EC2 with no shakedown.local.toml a shakedown.toml that names every folder works alone: session start of sp ends ready and a run passes", "start")
def us099_alone(ctx):
    root, sh = make(ctx, "m20alone", shared(*folders(ctx)))
    session(ctx, sh, "sp", lambda _: run_checks(sh, [MOD_CHECK]))
    assert not (root / LOCAL).exists(), "the framework wrote a shakedown.local.toml (CFG-02)"


# ================================================================ US-100, and US-101 3

def refused_everywhere(ctx, name, toml, local_toml, wants):
    """session start, run and list exit 3 and the three tools answer config-error, each text matching every
    pattern of wants, and no game process starts."""
    root, sh = make(ctx, name, toml, local_toml)
    before = driver.game_pids()
    procs = Procs()
    try:
        said = {}
        for argv in (("session", "start", "--setup", "sp"), ("run", "--setup", "sp"), ("run", PLAIN_CHECK), ("list",)):
            a = sh(*argv, ceiling=120)
            assert a.code == 3, f"{name}: {a}, expected exit 3: {message(a)[:400]}"
            said[" ".join(argv)] = message(a)
        with Mcp(root, ctx.install, ctx.log) as m:
            for tool, args in (("session_start", {"setup": "sp"}), ("run_start", {"ids": [PLAIN_CHECK]}),
                               ("list_checks", {})):
                said[tool] = tool_error(m.call(tool, args)[0], "config-error")
    finally:
        procs.stop()
    ctx.log(f"M20 {name}: {said['list']}")
    for who, text in said.items():
        for want in wants:
            assert re.search(want, text), f"{name}: `{who}` does not say /{want}/: {text}"
    no_games(before, procs, name)


KEYS = [r"`game`", r"`base_port`", r"mods\.\S*path"]


@check("US-100 CFG-03 NFR-US-01 a shakedown.local.toml with a [setups.sp] table, or with a mods.cba.version, makes session start, run and list exit 3 naming the file, the key, its line and the keys the file takes, the tools return config-error, and no game starts", "start")
def us100_key(ctx):
    game, cba = folders(ctx)
    refused_everywhere(ctx, "m20setups", shared(), local(game, cba) + "\n[setups.sp]\nmode = \"singleplayer\"\nmods = []\n",
                       [re.escape(LOCAL), r"\bsetups\b", r"\bline 6\b", *KEYS])
    refused_everywhere(ctx, "m20version", shared(), local(game, cba) + "version = \"1.0\"\n",
                       [re.escape(LOCAL), r"\bversion\b", r"\bline 5\b", *KEYS])


@check("US-100 CFG-03 NFR-US-01 a shakedown.local.toml that names a mod shakedown.toml does not declare is refused the same way, naming the mod, its line and the mods shakedown.toml declares, and no game starts", "start")
def us100_mod(ctx):
    game, cba = folders(ctx)
    refused_everywhere(ctx, "m20mod", shared(), local(game, cba) + f"\n[mods.tfar]\npath = '{cba}'\n",
                       [re.escape(LOCAL), r"\btfar\b", r"\bline [67]\b", r"declares: cba\b"])


@check("US-100 CFG-03 NFR-US-01 a shakedown.local.toml with base_port = 80 is refused the same way, naming the key, its line and the range 1024 to 65530, and no game starts", "start")
def us100_port(ctx):
    game, cba = folders(ctx)
    refused_everywhere(ctx, "m20base", shared(), local(game, cba, 80),
                       [re.escape(LOCAL), r"\bbase_port\b", r"\bline 2\b", r"\b1024\b", r"\b65530\b"])


@check("US-101 CFG-03 NFR-US-01 with no game in either file, with and without a shakedown.local.toml, session start, run and list exit 3 naming game and shakedown.local.toml, the tools return config-error, and no game starts", "start")
def us101_no_game(ctx):
    _, cba = folders(ctx)
    for name, text in (("m20nogame", None), ("m20nogame-local", local(cba=cba))):
        refused_everywhere(ctx, name, shared(), text, [r"`game`", re.escape(LOCAL)])


# ================================================================ US-101 1, 2 and 4

@check("US-101 CFG-03 SES-03 NFR-US-01 with a mod whose path neither file names and a held port, session start of the dedicated setup that loads it exits 4 naming the mod, mods.cba.path, shakedown.local.toml and the port in one message, session_start returns precondition-failed with the same text, and no game starts", "start")
def us101_gap(ctx):
    game, _ = folders(ctx)
    root, sh = make(ctx, "m20gap", shared(), local(game, base_port=LOCAL_PORT))
    need_quiet(sh)
    before, procs, taken = driver.game_pids(), Procs(), held(LOCAL_PORT + 2)
    try:
        a = sh("session", "start", "--setup", "ded", ceiling=120)
        with Mcp(root, ctx.install, ctx.log) as m:
            text = tool_error(m.call("session_start", {"setup": "ded"})[0], "precondition-failed")
            st = structured(m.call("status")[0])
    finally:
        taken.close()
        procs.stop()
        ctx.runner_pid = driver.runner_pid() or ctx.runner_pid
    said = message(a)
    ctx.log(f"M20 gap: {said}")
    assert a.code == 4, f"{a}, expected exit 4: {said[:500]}"
    for want in (r"\bmod cba\b", r"mods\.cba\.path", re.escape(LOCAL), rf"\b{LOCAL_PORT + 2}\b"):
        assert re.search(want, said), f"the message does not say /{want}/: {said}"
    assert text.split(": ", 1)[1].strip() == said, f"session_start's text is not the command's: {text!r} vs {said!r}"
    assert st["session"] is None, f"status shows a session after the refusal: {st['session']}"
    no_games(before, procs, "the refused start")


@check("US-101 CFG-03 with a mod whose path neither file names, list works and session start of a setup that does not load the mod ends ready and runs a check", "start")
def us101_others(ctx):
    game, _ = folders(ctx)
    _, sh = make(ctx, "m20others", shared(), local(game))
    a = sh("list")
    assert a.code == 0 and all(i in a.stdout for i in (MOD_CHECK, WORLD_CHECK, PLAIN_CHECK)), f"{a}: {a.stdout} {a.stderr}"
    session(ctx, sh, "plain", lambda _: run_checks(sh, [PLAIN_CHECK]))


@check("US-101 CFG-03 SES-03 a refused start whose gap is a wrong game, mod path or held base_port names the file the value came from, and shakedown.local.toml for the default port, and no game starts", "start")
def us101_which_file(ctx):
    game, cba = folders(ctx)
    none = ctx.work / "m20-nowhere"
    cases = [  # project, shakedown.toml, shakedown.local.toml, the port held, the key, the file
        ("m20f1", shared(none, cba), None, None, "game", "shakedown.toml"),
        ("m20f2", shared(game, cba), local(none), None, "game", LOCAL),
        ("m20f3", shared(game, none), None, None, "mods.cba.path", "shakedown.toml"),
        ("m20f4", shared(game, cba), local(cba=none), None, "mods.cba.path", LOCAL),
        ("m20f5", shared(game, cba, SHARED_PORT), None, SHARED_PORT + 1, "base_port", "shakedown.toml"),
        ("m20f6", shared(game, cba, SHARED_PORT), local(base_port=LOCAL_PORT), LOCAL_PORT + 1, "base_port", LOCAL),
        ("m20f7", shared(game, cba), None, 2403, "base_port", LOCAL),
    ]
    before, procs, wrong = driver.game_pids(), Procs(), []
    try:
        for name, toml, mine, port, key, file in cases:
            _, sh = make(ctx, name, toml, mine)
            taken = held(port) if port else None
            try:
                a = sh("session", "start", "--setup", "ded", ceiling=120)
            finally:
                if taken:
                    taken.close()
            said = message(a)
            ctx.log(f"M20 {name}: {said}")
            if a.code != 4 or not re.search(rf"{re.escape(key)}`? in {re.escape(file)}", said):
                wrong.append(f"{name}: exit {a.code}, expected 4 and `{key}` in {file}: {said}")
    finally:
        procs.stop()
        ctx.runner_pid = driver.runner_pid() or ctx.runner_pid
    assert not wrong, "\n".join(wrong)
    no_games(before, procs, "the refused starts")


# ================================================================ exit criterion 4: the pages' messages

def lines_at(*placed):
    """A file holding each (line number, text) at its line, with comment lines between."""
    out = []
    for n, text in placed:
        out += ["#"] * (n - 1 - len(out)) + text.splitlines()
    return "\n".join(out) + "\n"


@check("M20 EC4 NFR-US-01 every refusal docs/project-file.md shows, and those of docs/quickstart.md, docs/troubleshooting.md, docs/starting-and-failed-starts.md and docs/every-setup-and-repeats.md over the two files, is the one the command prints", "start")
def ec4_messages(ctx):
    game, cba = folders(ctx)
    page = {p: (ctx.repo / "docs" / f"{p}.md").read_text(encoding="utf-8") for p in
            ("project-file", "quickstart", "troubleshooting", "starting-and-failed-starts", "every-setup-and-repeats")}
    for p in (r"C:\mods\gone", r"C:\mods\ace"):
        assert not Path(p).exists(), f"{p} exists, so the page's gap cannot be made"
    g = f"game = '{game}'"
    sp = "[setups.sp]\nmode = \"singleplayer\"\nmods = []"
    three = "[mods.ace]\n[mods.cba]\n[mods.mymod]\n" + sp + "\n"
    starts = ("session", "start", "--setup")
    cases = [  # name, shakedown.toml, shakedown.local.toml, command, exit code, the pages showing it
        ("timeout", lines_at((1, g), (9, sp + "\nstart_timeout = 5")), None, ("list",), 3, ["project-file"]),
        ("checks", lines_at((1, g), (2, 'checks = "tests"\n' + sp)), None, ("list",), 3, ["project-file"]),
        ("nopatch", lines_at((1, g), (6, f"[mods.ace]\npath = '{cba}'\nversion = \"1\"\n" + sp)), None, ("list",), 3,
         ["project-file"]),
        ("slow-1", lines_at((1, g), (3, "slow_step = -1\n" + sp)), None, ("list",), 3,
         ["project-file", "every-setup-and-repeats"]),
        ("slow-s", lines_at((1, g), (3, 'slow_step = "10"\n' + sp)), None, ("list",), 3,
         ["project-file", "every-setup-and-repeats"]),
        ("notests", f"{g}\n{sp}\n", None, ("list",), 3, ["project-file"]),
        ("l-setups", three, lines_at((1, g), (9, sp)), ("list",), 3, ["project-file"]),
        ("l-version", three, lines_at((1, g), (3, f"[mods.cba]\npath = '{cba}'\nversion = \"1\"")), ("list",), 3,
         ["project-file"]),
        ("l-tfar", three, lines_at((1, g), (9, f"[mods.tfar]\npath = '{cba}'")), ("list",), 3, ["project-file"]),
        ("l-port", three, lines_at((1, g), (2, "base_port = 80")), ("list",), 3, ["project-file"]),
        ("nogame", three, None, ("list",), 3, ["project-file", "quickstart", "troubleshooting"]),
        ("nopath", "[mods.cba]\n[setups.sp]\nmode = \"singleplayer\"\nmods = [\"cba\"]\n", g + "\n", (*starts, "sp"), 4,
         ["project-file"]),
        ("gaps", f"{g}\nbase_port = 2462\n[mods.gone]\npath = 'C:\\mods\\gone'\n"
                 "[setups.dedicated]\nmode = \"dedicated\"\nmods = [\"gone\"]\n",
         None, (*starts, "dedicated"), 4, ["starting-and-failed-starts"]),
    ]
    before, procs, wrong = driver.game_pids(), Procs(), []
    try:
        for name, toml, mine, argv, code, pages in cases:
            root, sh = make(ctx, f"m20p-{name}", toml, mine, tests=name != "notests")
            taken = held(2463) if name == "gaps" else None
            try:
                a = sh(*argv, ceiling=120)
            finally:
                if taken:
                    taken.close()
            said = message(a).replace(str(root), r"C:\mods\mymod")
            ctx.log(f"M20 page {name}: exit {a.code}: {said}")
            if a.code != code:
                wrong.append(f"{name}: exit {a.code}, expected {code}: {said}")
            wrong += [f"{name}: docs/{p}.md does not show what the command prints: {said}" for p in pages
                      if not any(line.strip() == said for line in page[p].splitlines())]
        # The gaps the tables give in part: a game folder of the local file that holds no game, a mod with no folder.
        root, sh = make(ctx, "m20p-exe", shared(cba=cba))
        (root / LOCAL).write_text(local(root), encoding="utf-8")
        said = message(sh(*starts, "ded", ceiling=120)).replace(str(root), r"C:\...")
        ctx.log(f"M20 page exe: {said}")
        gap = r"the game executable C:\...\arma3server_x64.exe (check `game` in shakedown.local.toml)"
        if gap not in said or gap not in page["starting-and-failed-starts"]:
            wrong.append(f"exe: the page's gap {gap!r} is not in: {said}")
        _, sh = make(ctx, "m20p-cba", shared(), local(game))
        said = message(sh(*starts, "sp", ceiling=120))
        gap = "a folder for mod cba, which neither project file names (set `mods.cba.path` in shakedown.local.toml)"
        wrong += [f"cba: the gap of docs/{p}.md {gap!r} is not in: {said}"
                  for p in ("starting-and-failed-starts", "troubleshooting") if gap not in said or gap not in page[p]]
        # A setup of run --each-setup whose start is refused, with three checks.
        root, sh = make(ctx, "m20p-each",
                        f"[mods.cba]\npath = '{cba}'\n[mods.ace]\n[setups.sp-cba-ace]\nmode = \"singleplayer\"\n"
                        "mods = [\"cba\", \"ace\"]\n", g + "\n[mods.ace]\npath = 'C:\\mods\\ace'\n", tests=False)
        (root / "tests").mkdir()
        for n in "abc":
            shutil.copy(ACC / "m20" / f"{PLAIN_CHECK}.sqf", root / "tests" / f"{n}.sqf")
        a = sh("run", "--each-setup", ceiling=180)
        shown = next(line for line in page["every-setup-and-repeats"].splitlines()
                     if line.startswith("setup sp-cba-ace: did not run")).split("Result:")[0].strip()
        if a.code != 2 or shown not in a.stdout + a.stderr:
            wrong.append(f"each: exit {a.code}, the page's line {shown!r} is not in: {a.stdout} {a.stderr}")
    finally:
        procs.stop()
        ctx.runner_pid = driver.runner_pid() or ctx.runner_pid
    assert not wrong, "\n".join(wrong)
    no_games(before, procs, "the pages' refusals")


# ================================================================ exit criterion 4: the quickstarts as written

def blocks(text):
    """The fenced code blocks of a page: (language, content) in order."""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^```(\w*)\n(.*?)^```", text, re.M | re.S)]


def mask(text):
    out = []
    for line in text.splitlines():
        line = re.sub(r"(Result: ).*", r"\1PATH", line)
        line = re.sub(r"(profile ).*", r"\1PATH", line)
        line = re.sub(r"[sr]-\d{8}-\d{6}(-\d+)?", "ID", line)
        line = re.sub(r"\d+(\.\d+)?", "N", line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            out.append(line)
    return out


def typed(ctx, root, line, wrong, shown, code=0):
    """Runs `shakedown ...` as a page gives it; where the page shows its output, compares the two."""
    argv = line.split()
    assert argv[0] == "shakedown", line
    p = subprocess.run([ctx.sh.exe, *argv[1:]], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    ctx.log(f"M20 `{line}` exit {p.returncode}:\n{p.stdout}")
    if p.returncode != code:
        wrong.append(f"`{line}` exited {p.returncode}, expected {code}: {p.stdout[-600:]}")
    printed = mask(p.stdout.replace(str(root), r"C:\mods\mymod"))
    if shown.strip() and printed != mask(shown):
        wrong.append(f"`{line}` printed {printed}, the page shows {mask(shown)}")


def console(block):
    """[(command, the output shown)] of a block with `> ` prompts."""
    return [tuple((part.split("\n", 1) + [""])[:2]) for part in re.split(r"^> ", block, flags=re.M) if part.strip()]


def files_of(page):
    """The two files, the ignore line and the check a quickstart gives, in the page's words."""
    found = blocks(page)
    toml = [b for lang, b in found if lang == "toml"]
    smoke = next(b for lang, b in found if lang == "sqf" and "@check" in b)
    ignore = next(b for lang, b in found if lang == "" and b.strip() == LOCAL)
    assert "[setups.sp]" in toml[0] and toml[1].startswith("game = "), f"the page's first toml blocks: {toml[:2]}"
    assert not re.search(r"^(game|path) =", toml[0], re.M), f"the shared file of the page names a folder: {toml[0]}"
    return toml[0], toml[1], ignore, smoke


def walk(ctx, name, page, act):
    """An empty folder, a git repository, with the page's shared file, ignore line and check in it; act gets a
    function that writes the local file, with this machine's game folder in it."""
    toml, mine, ignore, smoke = files_of(page)
    mine = re.sub(r"'[^']*'", lambda _: f"'{game_folder(ctx.project)}'", mine)
    root = ctx.work / name
    if root.exists():
        shutil.rmtree(root)
    (root / "tests").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, timeout=60)
    (root / "shakedown.toml").write_text(toml, encoding="utf-8")
    (root / ".gitignore").write_text(ignore, encoding="utf-8")
    (root / "tests" / "smoke.sqf").write_text(smoke, encoding="utf-8")
    sh = driver.Shakedown(ctx.sh.exe, root, ctx.log)
    need_quiet(sh)
    before, wrong = driver.game_pids(), []
    procs = Procs()
    try:
        act(root, wrong, lambda: (root / LOCAL).write_text(mine, encoding="utf-8"))
        st = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=root, capture_output=True, text=True,
                            timeout=60).stdout
        listed = {line[3:].strip() for line in st.splitlines()}
        if listed != {"shakedown.toml", ".gitignore", "tests/smoke.sqf"}:
            wrong.append(f"git would commit {sorted(listed)}")
    finally:
        procs.stop()
        tidy(ctx, sh, (procs.pids() | driver.game_pids()) - before)
    assert not wrong, "\n".join(wrong)


@check("M20 EC4 the README's quickstart followed as written from an empty folder, with only this machine's game folder filled in, ends in a passing check in singleplayer and on a dedicated server, prints what the page shows, and leaves shakedown.local.toml out of git", "start")
def ec4_readme(ctx):
    text = (ctx.repo / "README.md").read_text(encoding="utf-8")
    page = text.split("\n## Quickstart\n")[1].split("\n## ")[0]
    commands = console(next(b for _, b in blocks(page) if b.startswith("> shakedown run")))

    def act(root, wrong, write_local):
        write_local()
        for line, shown in commands:
            typed(ctx, root, line, wrong, shown)
    walk(ctx, "m20readme", page, act)


@check("M20 EC4 docs/quickstart.md followed as written from an empty folder, with only this machine's game folder filled in: the clone's refusal, list, the runs in singleplayer and on a dedicated server, the session and the failure each end as the page shows, and shakedown.local.toml stays out of git", "start")
def ec4_quickstart(ctx):
    text = (ctx.repo / "docs" / "quickstart.md").read_text(encoding="utf-8")
    page = text[text.index("\n## 2. "):]
    failing = next(b for lang, b in blocks(page) if lang == "sqf" and "@check" not in b)

    def act(root, wrong, write_local):
        clone, *rest = [c for _, b in blocks(page) if b.startswith("> shakedown") for c in console(b)]
        assert clone[0] == "shakedown list", f"the page's first command is {clone[0]}"
        typed(ctx, root, clone[0], wrong, clone[1], code=3)
        write_local()
        for line, shown in rest[:-1]:
            typed(ctx, root, line, wrong, shown)
        # Step 9: the last line of the check changed as the page says, and the last command run.
        smoke = root / "tests" / "smoke.sqf"
        kept = smoke.read_text(encoding="utf-8").rstrip().splitlines()[:-1]
        smoke.write_text("\n".join(kept) + "\n" + failing, encoding="utf-8")
        typed(ctx, root, *rest[-1][:1], wrong, rest[-1][1], code=1)
    walk(ctx, "m20quick", page, act)
