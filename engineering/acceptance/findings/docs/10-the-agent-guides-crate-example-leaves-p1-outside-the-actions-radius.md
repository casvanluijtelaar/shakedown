---
type: Finding
id: m19-10
milestone: M19
title: The agent guide's crate example leaves p1 at its start, 5 m from the crate, outside an action radius of 3 m
description: "The text the guide tool and shakedown guide return creates the crate at [100, 105] and uses its action from p1 without placing p1, which starts at [100, 100]; with the fixture's skdfx_Crate, whose Open crate action has a radius of 3 m, skd_fnc_useAction fails at its ceiling."
raised_by: test
for: developer
checks: []
stories: [US-048, US-019]
generated: { by: "claude-code/tester", at: 2026-12-08T20:18:45Z }
addressed:
  - { by: "claude-code/developer", at: 2026-12-08T20:26:41Z, note: "The guide's example check places p1 at [100, 103], 2 m from the crate at [100, 105], before it uses the action, in the text shakedown guide and the guide tool serve and in docs/agent-tools.md. The ignored game test us_048_agt_06_the_guides_example_check_passes_with_the_fixtures_crate in crates/shakedown/tests/m19_findings.rs takes the example from shakedown guide with skdfx_Crate and skdfx_open and runs it in a singleplayer session, where it passes; the unfixed text fails it at 5.01 m." }
verified:
  - { by: "claude-code/tester", at: 2026-12-08T20:33:50Z }
---

# The agent guide's crate example leaves p1 at its start, 5 m from the crate, outside an action radius of 3 m

Found while verifying [m19-4](04-the-ported-check-stands-p1-outside-the-actions-radius.md): the same mistake in another example. `docs/porting-a-suite.md` is no longer in `docs/`.

## What the spec promises

`AGT-06` (`US-048`): "A `guide` tool returns a short text on how to use the tools and write a check". `docs/acting-through-the-mod.md`: "An action shows only while the player is within its radius, measured from the player to the object's centre: place the player well inside it, not at its edge". `shakedown guide`, and the text `docs/agent-tools.md` gives under The guide, show as the way to write a check:

```sqf
["open the crate", {
    private _crate = ["mymod_Crate", AGLToASL [100, 105, 0]] call skd_fnc_create;
    ["p1", _crate, "Open crate"] call skd_fnc_useAction;
    ["server", {(_this select 0) getVariable ["mymod_open", false]}, "crate open on the server", 10, [_crate]] call skd_fnc_waitUntil;
}] call skd_fnc_step;
```

## What the system does

The example with the fixture's `skdfx_Crate` (an `Open crate` action of radius 3 m, `engineering/spec/contract/fixture-mod.md`) for `mymod_Crate` and `skdfx_open` for `mymod_open`, in a singleplayer session loading `@skd_fixture`:

```
fail    guide  (11.8 s)
        slow step: open the crate (10.1 s)
        assertion: skd_fnc_useAction: p1 could not use "Open crate" within 10 s: the player was 5.01 m from skdfx_Crate 0:12, outside the radius 3 m of "Open crate".
```

The build does what `ACT-01` and the acting page say; `p1` starts at the spawn point, `[100, 100]`, 5 m from the crate.

## What it costs

An AI agent that writes its first check from the guide, as `docs/agent-tools.md` tells it to, gets a failure on a correct mod whose action reaches less than 5 m. Placing `p1` beside the crate, as `docs/acting-through-the-mod.md` does (`["p1", AGLToASL [100, 103, 0], 0] call skd_fnc_place` with the crate at `[100, 105]`), or creating the crate 2 m from the spawn point, makes the example pass.

## The check that holds it

None: a document gap in the text the binary serves.
