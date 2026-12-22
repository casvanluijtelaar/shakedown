r"""The checks of M23 Hide the hand over's list: US-111 and US-112.

Each part starts and stops what it needs itself, once per repeat (`--repeat`), with no session running before it,
in the project `m23` of its own in the work folder. Its `tests\` holds the checks of `engineering/acceptance/m23/`;
its setups are `ded` (a dedicated server with two clients) and `sp` (singleplayer), each loading `@skd_fixture` alone,
watched in a staged copy of its installed sources with a `rebuild` that copies the staged `fn_version.sqf` into the
installed copy (FIX-03), so a changed `fn_version.sqf` reloads at level `mission-restart`.

No key can be sent to the game from outside it (SPK-11), so the checks drive both forms of the list through
`skd_fnc_handOverToggle` with `exec`, and read the list's controls on the client's displays. The criteria that press
Ctrl+Shift+H (US-111 2 and 3, US-112 3 and 4) are the owner's, in the demo.

Per repeat:

- `ded`: `run --setup ded` of the hand over of ten items; the toggle on p2, which shows no list; three toggles on p1;
  `reset`; the hand over again, hidden, then `run US-112-next`; the hand over again, hidden, then `run US-112-one`,
  a second hand over; that list hidden, then `reload` of the changed `fn_version.sqf`; `session stop`.
- `sp`: `run --setup sp` of the hand over, hidden, then the same reload, which keeps p1's process; the hand over
  again, left open, then `reset`; `session stop`.

The installed `fn_version.sqf` is put back after each part's session has stopped.
"""

import re
import shutil
import time
import traceback
from pathlib import Path

from . import driver
from .core import check
from .m08 import game_folder
from .m11 import result_of, status_of
from .m13 import need_quiet
from .m15 import STOP, machine_fault, only, passed, session_pids, text_run, tidy, valid, value_of

ACC = Path(__file__).resolve().parent.parent
LONG, ONE, NEXT = "US-111-long", "US-112-one", "US-112-next"
TOGGLE = "[] call skd_fnc_handOverToggle"
KEYS = "Ctrl+Shift+H"
TITLE = "Shakedown: look for"


def items_of(cid):
    """The items the SQF check hands over, read from its file."""
    text = (ACC / "m23" / f"{cid}.sqf").read_text(encoding="utf-8")
    return re.findall(r'^    "(.*?)",?$', text[text.rindex('["p1", ['):], re.M)


# Every control on the client's displays that holds a line of a hand over's list: its text, position, whether it is
# shown, its fade and the height of its text; then the safe zone.
LIST_SQF = (
    'private _hit = []; { { private _c = _x; private _t = ctrlText _c; '
    'if (["Shakedown: look for", "Ctrl+Shift+", "Item one", "Item ten", "The second hand over"] findIf { _x in _t } >= 0) '
    'then { _hit pushBack [_t, ctrlPosition _c, ctrlShown _c, ctrlFade _c, ctrlTextHeight _c] } } '
    'forEach allControls _x } forEach allDisplays; [_hit, [safeZoneX, safeZoneY, safeZoneW, safeZoneH]]'
)


# ================================================================ the project

def keep(ctx):
    if not hasattr(ctx, "m23_keep"):
        ctx.m23_keep = {}
    return ctx.m23_keep


def project(ctx):
    store = keep(ctx)
    if "project" not in store:
        root = ctx.work / "m23"
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(ACC / "m23", root / "tests")
        game = game_folder(ctx.project)
        addons = Path(ctx.install) / "fixtures" / "skdfx" / "addons"
        stage = root / "stage" / "skdfx" / "addons"
        shutil.copytree(addons, stage)
        rel = Path("main") / "functions" / "fn_version.sqf"
        store.update(installed=addons / rel, staged=stage / rel, original=(addons / rel).read_bytes())
        (root / "shakedown.toml").write_text(
            f"game = '{game}'\n\n[mods.fixture]\npath = '{game / '@skd_fixture'}'\npatch = \"skdfx_main\"\n"
            f"source = '{stage}'\nprefix = 'skdfx\\addons'\n"
            f"rebuild = 'copy /y \"{store['staged']}\" \"{store['installed']}\"'\n\n"
            "[setups.ded]\nmode = \"dedicated\"\nclients = 2\nmods = [\"fixture\"]\n\n"
            "[setups.sp]\nmode = \"singleplayer\"\nmods = [\"fixture\"]\n", encoding="utf-8")
        store["project"] = (root, driver.Shakedown(ctx.sh.exe, root, ctx.log))
    return store["project"]


def put_back(ctx):
    """FIX-03: the staged and the installed fn_version.sqf as they were, once the part's session has stopped."""
    store = keep(ctx)
    for key in ("staged", "installed"):
        if store[key].read_bytes() != store["original"]:
            store[key].write_bytes(store["original"])
            ctx.log(f"M23: put the {key} fn_version.sqf back as it was")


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
                ctx.log(f"M23 part {k}: {traceback.format_exc()}")
                store[k] = e
                fault = machine_fault(root, began)
                if not fault or attempt == 3:
                    break
                ctx.log(f"M23 part {k}: a game process could not read a base-game file ({fault}); the machine, "
                        f"not the framework. Starting the part again, attempt {attempt + 1} of 3")
    value = store[k]
    if isinstance(value, Exception):
        raise AssertionError(f"the M23 part {key} failed: {value!r}")
    return value


# ================================================================ the parts

def look(ctx, sh, what, machine="p1"):
    seen = value_of(sh("exec", "--machine", machine, "--code", LIST_SQF, "--json", ceiling=60), machine)
    ctx.log(f"M23 {what}, {machine}'s list: {seen}")
    return seen


def toggle(ctx, sh, what, machine="p1"):
    """Toggles the list on a machine and reads the machine's list after it: (the form returned, the list)."""
    form = value_of(sh("exec", "--machine", machine, "--code", TOGGLE, "--json", ceiling=60), machine)
    ctx.log(f"M23 {what}: the toggle on {machine} returned {form!r}")
    return form, look(ctx, sh, what, machine)


def hand_over(ctx, sh, what, cid=LONG):
    """Runs the check that hands over and hides its list: the run, the list as it opened, the form and list after."""
    r = result_of(sh("run", cid, "--json", ceiling=600))
    opened = look(ctx, sh, f"{what}, opened")
    return {"run": r, "opened": opened, "hidden": toggle(ctx, sh, f"{what}, hidden")}


def reload_restart(ctx, sh, pids):
    """Changes the staged fn_version.sqf and reloads; the machines before and after with it."""
    store = keep(ctx)
    before = status_of(sh)
    store["staged"].write_bytes(store["original"].replace(b'"1"', b'"2"'))
    answer = sh("reload", "--json", ceiling=400)
    ctx.log(f"M23 reload: {answer.stdout.strip()[:900]}")
    after = status_of(sh)
    pids |= session_pids(before) | session_pids(after)
    return {"answer": answer, "before": before, "after": after}


def ded_part(ctx):
    _, sh = project(ctx)
    need_quiet(sh)
    pids, out = set(), {}
    try:
        out["first"] = text_run(sh, "--setup", "ded", LONG, ceiling=900)
        ctx.log(f"M23 ded first: {out['first']['answer'].stdout}")
        pids |= session_pids(status_of(sh))
        out["opened"] = look(ctx, sh, "after run --setup ded")
        out["p2"] = toggle(ctx, sh, "no list on p2", "p2")
        out["after_p2"] = look(ctx, sh, "after the toggle on p2")
        out["toggles"] = [toggle(ctx, sh, f"toggle {n}") for n in (1, 2, 3)]
        out["reset"] = sh("reset", "--json", ceiling=120)
        out["reset_look"] = look(ctx, sh, "after reset")
        out["reset_toggle"] = toggle(ctx, sh, "after reset")
        out["before_next"] = hand_over(ctx, sh, "before the next run")
        out["next"] = result_of(sh("run", NEXT, "--json", ceiling=600))
        out["next_look"] = look(ctx, sh, "after the next run")
        out["next_toggle"] = toggle(ctx, sh, "after the next run")
        out["before_one"] = hand_over(ctx, sh, "before the second hand over")
        out["one"] = hand_over(ctx, sh, "the second hand over", ONE)
        out["reload"] = reload_restart(ctx, sh, pids)
        out["reload_look"] = look(ctx, sh, "after reload")
        out["reload_toggle"] = toggle(ctx, sh, "after reload")
        out["stop"] = sh("session", "stop", "--json", ceiling=180)
    finally:
        tidy(ctx, sh, pids)
        put_back(ctx)
    return out


def sp_part(ctx):
    _, sh = project(ctx)
    need_quiet(sh)
    pids, out = set(), {}
    try:
        out["first"] = text_run(sh, "--setup", "sp", LONG, ceiling=900)
        pids |= session_pids(status_of(sh))
        out["opened"] = look(ctx, sh, "sp, after run --setup sp")
        out["hidden"] = toggle(ctx, sh, "sp, hidden")
        out["reload"] = reload_restart(ctx, sh, pids)
        out["reload_look"] = look(ctx, sh, "sp, after reload")
        out["reload_toggle"] = toggle(ctx, sh, "sp, after reload")
        out["again"] = result_of(sh("run", LONG, "--json", ceiling=600))
        out["again_look"] = look(ctx, sh, "sp, the list left open")
        out["reset"] = sh("reset", "--json", ceiling=120)
        out["reset_look"] = look(ctx, sh, "sp, after reset of the open list")
        out["reset_toggle"] = toggle(ctx, sh, "sp, after reset of the open list")
        out["stop"] = sh("session", "stop", "--json", ceiling=180)
    finally:
        tidy(ctx, sh, pids)
        put_back(ctx)
    return out


def ded(ctx):
    return once(ctx, "ded", ded_part)


def sp(ctx):
    return once(ctx, "sp", sp_part)


# ================================================================ judging

def flat(text):
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def the_one(seen, what):
    """The one control of the list a person sees: shown and not faded out."""
    hits = [c for c in seen[0] if c[2] and c[3] < 1]
    assert len(hits) == 1, f"{what}: {len(hits)} controls of the list are on the screen, expected 1: {hits}"
    return hits[0]


def is_open(seen, items, what):
    """The list in full: the title line with the keys, then every item numbered in order, all inside the control and
    the control inside the screen. Returns the text's height."""
    text, (x, y, w, h), _, _, text_h = the_one(seen, what)
    got = flat(text)
    title = f"{TITLE} {KEYS} hides the list"
    assert got.startswith(title), f"{what}: the list starts with {got[:90]!r}, not {title!r}"
    pos = len(title)
    for n, item in enumerate(items, 1):
        at = got.find(f"{n}. {item}", pos)
        assert at >= 0, f"{what}: item {n} {item!r} is not in the list after the earlier ones: {got}"
        pos = at + len(item)
    assert text_h <= h + 0.002, f"{what}: the text is {text_h:.4f} high, more than its control's {h:.4f}: it is cut off"
    sx, sy, sw, sh_ = seen[1]
    assert x >= sx and y >= sy and x + w <= sx + sw and y + h <= sy + sh_, (
        f"{what}: the list {[x, y, w, h]} is not wholly inside the screen's safe zone {seen[1]}")
    return text_h


def is_hidden(seen, items, opened, what):
    """One control at the list's top centre, with the number of items and the keys, and no item. Returns the text's
    height."""
    text, (x, y, w, h), _, _, text_h = the_one(seen, what)
    got = flat(text)
    n = len(items)
    want = f"{TITLE} {n} item{'s' if n != 1 else ''}, {KEYS} shows {'them' if n != 1 else 'it'}"
    assert got == want, f"{what}: the hidden line reads {got!r}, expected {want!r}"
    _, (ox, oy, ow, _), _, _, _ = the_one(opened, f"{what}, as it opened")
    assert abs(y - oy) < 0.002, f"{what}: the hidden line starts at y {y:.4f}, the list at {oy:.4f}"
    assert abs((x + w / 2) - (ox + ow / 2)) < 0.005, (
        f"{what}: the hidden line is centred at {x + w / 2:.4f}, the list at {ox + ow / 2:.4f}")
    return h


def is_gone(seen, form, what):
    assert seen[0] == [], f"{what}: controls of the list are left on the display: {seen[0]}"
    got, after = form
    assert got == "none", f"{what}: skd_fnc_handOverToggle returned {got!r}, expected 'none'"
    assert after[0] == [], f"{what}: the toggle with no list showed {after[0]}"


def handed(ctx, r, cid, what):
    valid(ctx, r, what)
    ex = only(r, cid)
    assert ex["outcome"] == "pass" and ex.get("handed_over") == {"machine": "p1", "items": items_of(cid)}, \
        f"{what}: {cid} ended {ex['outcome']} {ex.get('reason')}, handed_over {ex.get('handed_over')}"


def was_hidden(h, cid, what):
    is_open(h["opened"], items_of(cid), f"{what}, opened")
    assert h["hidden"][0] == "hidden", f"{what}: the toggle returned {h['hidden'][0]!r}"
    is_hidden(h["hidden"][1], items_of(cid), h["opened"], f"{what}, hidden")


def restarted(r, kept, what):
    a = r["answer"]
    out = a.json()
    assert a.code == 0 and out["state"] == "done" and out["level"] == "mission-restart", f"{what}: {a}: {a.stdout[:600]}"
    pid = {k: {m["name"]: m["pid"] for m in r[k]["session"]["machines"]}[kept] for k in ("before", "after")}
    assert pid["before"] == pid["after"], (
        f"{what}: {kept}'s process changed from {pid['before']} to {pid['after']}: not a mission restart")
    assert r["after"]["session"]["state"] == "ready", f"{what}: the session is {r['after']['session']['state']}"


# ================================================================ US-111

@check("US-111 MAN-02 MAN-01 a hand over to p1 of ten items of two lines each shows the list in full on p1's screen: one control, its title line naming Ctrl+Shift+H as the keys that hide it, the ten items numbered in order, none of it cut off or off the screen, on a dedicated session and in singleplayer", "start", repeat=True)
def us111_full(ctx):
    d, s = ded(ctx), sp(ctx)
    items = items_of(LONG)
    assert len(items) == 10, f"the check file hands over {len(items)} items"
    for part, hidden, what in ((d, d["toggles"][0][1], "dedicated"), (s, s["hidden"][1], "singleplayer")):
        handed(ctx, part["first"]["result"], LONG, what)
        full = is_open(part["opened"], items, what)
        # A line of the list is one unit of the GUI grid high (check-api.md), and each text height holds the same
        # padding, so the list is higher than the hidden line, which is one line, by the lines of its items.
        _, _, sw, sh_ = part["opened"][1]
        unit = min(sw / sh_, 1.2) / 1.2 / 25
        lines = (full - the_one(hidden, f"{what}, hidden")[4]) / unit
        ctx.log(f"US-111 {what}: the ten items take {lines:.2f} lines")
        assert abs(lines - 20) < 0.1, f"{what}: the ten items take {lines:.2f} lines, not two lines each"


@check("US-111 MAN-02 shakedown run prints Ctrl+Shift+H in p1's window hides the list, and shows it again, after the ten numbered items and before the session's line", "start", repeat=True)
def us111_printed(ctx):
    a = ded(ctx)["first"]["answer"]
    assert a.code == 0, f"{a}: {a.stdout[-800:]} {a.stderr[-300:]}"
    lines = [ln.strip() for ln in a.stdout.splitlines()]
    want = [f"{n}. {item}" for n, item in enumerate(items_of(LONG), 1)]
    want.append(f"{KEYS} in p1's window hides the list, and shows it again.")
    assert want[0] in lines, f"the first item is not printed: {a.stdout}"
    at = lines.index(want[0])
    assert lines[at:at + 11] == want, f"from the first item on the command prints {lines[at:at + 12]}, expected {want}"
    assert any(STOP in ln for ln in lines[at + 11:]), f"{STOP!r} is not printed after the keys: {a.stdout}"


@check("US-111 MAN-02 skd_fnc_handOverToggle run on p1 through exec returns hidden and leaves one line at the list's top centre with the number of items and Ctrl+Shift+H, then returns open and shows the list as it opened, then hidden again", "start", repeat=True)
def us111_toggle(ctx):
    d = ded(ctx)
    items = items_of(LONG)
    (f1, s1), (f2, s2), (f3, s3) = d["toggles"]
    assert [f1, f2, f3] == ["hidden", "open", "hidden"], f"three toggles returned {[f1, f2, f3]}"
    full = is_open(d["opened"], items, "as it opened")
    line = is_hidden(s1, items, d["opened"], "after the first toggle")
    assert line * 10 < full, f"the hidden form is {line:.4f} high beside the list's {full:.4f}: not one line"
    is_open(s2, items, "after the second toggle")
    assert s2 == d["opened"], f"the list shown again differs from the list as it opened: {s2} and {d['opened']}"
    assert s3 == s1, f"the line hidden again differs from the first: {s3} and {s1}"


@check("US-111 MAN-02 skd_fnc_handOverToggle run on p2, which shows no list, returns none, shows nothing on p2 and leaves p1's list as it was", "start", repeat=True)
def us111_none(ctx):
    d = ded(ctx)
    form, seen = d["p2"]
    assert form == "none", f"the toggle on p2 returned {form!r}"
    assert seen[0] == [], f"p2 shows {seen[0]}"
    assert d["after_p2"] == d["opened"], f"p1's list after the toggle on p2: {d['after_p2']}"


# ================================================================ US-112

@check("US-112 MAN-02 RST-03 after a hand over whose list was hidden, shakedown reset leaves no line of the list on p1's screen and skd_fnc_handOverToggle on p1 returns none and shows nothing; so does the reset of a list left open", "start", repeat=True)
def us112_reset(ctx):
    d, s = ded(ctx), sp(ctx)
    is_hidden(d["toggles"][2][1], items_of(LONG), d["opened"], "before the reset")
    is_open(s["again_look"], items_of(LONG), "singleplayer, before the reset of the open list")
    for part, what in ((d, "hidden, dedicated"), (s, "open, singleplayer")):
        a = part["reset"]
        assert a.code == 0 and a.json()["state"] == "done", f"{what}: {a}: {a.stdout[:400]}"
        is_gone(part["reset_look"], part["reset_toggle"], f"after the reset, {what}")


@check("US-112 MAN-02 RLD-01 after a hand over whose list was hidden, a shakedown reload that restarts the mission leaves no line of the list on p1's screen and the toggle returns none, on a dedicated session and in singleplayer, where p1's process stays", "start", repeat=True)
def us112_reload(ctx):
    d, s = ded(ctx), sp(ctx)
    was_hidden(d["one"], ONE, "dedicated, before the reload")
    was_hidden(s, LONG, "singleplayer, before the reload")
    restarted(d["reload"], "server", "dedicated")
    restarted(s["reload"], "p1", "singleplayer")
    is_gone(d["reload_look"], d["reload_toggle"], "after the reload, dedicated")
    is_gone(s["reload_look"], s["reload_toggle"], "after the reload, singleplayer")
    handed(ctx, s["again"]["result"], LONG, "singleplayer, the hand over after the reload")


@check("US-112 MAN-02 RST-01 after a hand over whose list was hidden, the next shakedown run's first check finds no line of the list on p1's screen, and after the run the toggle returns none", "start", repeat=True)
def us112_next_run(ctx):
    d = ded(ctx)
    was_hidden(d["before_next"], LONG, "before the next run")
    passed(d["next"], NEXT, "the next run")
    is_gone(d["next_look"], d["next_toggle"], "after the next run")


@check("US-112 MAN-02 a second hand over run while the first list is hidden opens with its own list in full and no line of the first, and one toggle hides it to a line that names its one item (the press of Ctrl+Shift+H is the owner's)", "start", repeat=True)
def us112_second(ctx):
    d = ded(ctx)
    was_hidden(d["before_one"], LONG, "the first hand over")
    handed(ctx, d["one"]["run"]["result"], ONE, "the second hand over")
    was_hidden(d["one"], ONE, "the second hand over")
    for seen in (d["one"]["opened"], d["one"]["hidden"][1]):
        left = [c for c in seen[0] if "Item one" in c[0] or "Item ten" in c[0]]
        assert not left, f"the first list is still there: {left}"
