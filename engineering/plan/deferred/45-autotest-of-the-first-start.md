---
type: Deferred
title: "A restarted singleplayer game reads autotest.cfg from its first start's profile"
description: "After a reload at level game-restart in singleplayer, p1 start 2 runs with its own profile folder but takes autotest.cfg, and the session mission that file names, from the folder of its first start, while INT-AR-02 puts autotest.cfg in the start's own profile; the session comes back ready."
id: DEF-45
state: open
milestone: null
status: draft
---

# A restarted singleplayer game reads autotest.cfg from its first start's profile

## Summary

`INT-AR-02` starts singleplayer's `p1` with `-autotest=<profile>\autotest.cfg` and `-profiles=<profile>`, where `<profile>` is `<session folder>\machines\p1-<start number>`, the folder of that start. After a reload at level `game-restart` the two options name two folders: `-profiles` the new start's, `-autotest` the first start's. The M24 test round saw it ([the M24 coverage](../../acceptance/coverage/m24.md), "Seen beside the stories"), and the source confirms it.

## Current behaviour

All of it is in `crates/shakedown/src/runner/session.rs`:

- Creating the session writes the session mission to `machines\p1-1\missions\shakedown_<session id>.<world>\` and `machines\p1-1\autotest.cfg`, once. `autotest.cfg` names the mission 100 times by its absolute path (`mission::autotest_cfg`), as `INT-AR-04` asks.
- The session keeps the path of that file in its field `autotest`, and every launch of a singleplayer `p1` passes it to `options`, which uses it in place of the start's own profile. Nothing sets the field again.
- A game restart gives `p1` a new start number and the profile folder `machines\p1-<n>`. It writes no `autotest.cfg` and no mission there.

So the game of start 2, and of every later start, runs with `-profiles=...\p1-2` and `-autotest=...\p1-1\autotest.cfg`, and loads its mission from `...\p1-1\missions\`. Always the first start's folder, not the one before: start 3 reads from `p1-1` too. A mission restart after it takes the next entry of the same list, so the same folder.

It works, because the framework deletes no profile folder during a session: the restarted game loads the same mission and the session comes back `ready`. A new start's RPT and crash dumps go to its own folder (`INT-AR-08`). A dedicated session is not touched: its mission is under `<game>\MPMissions\`.

## The gap

The built framework and `INT-AR-02` disagree, and `INT-AR-04` puts the mission "under `p1`'s profile folder" without saying which start's. A person who looks into the folder of start 2 finds no `autotest.cfg` and no mission, and a check of the options of `INT-AR-02` fails on a restarted game. Nothing a tester does with the session is known to go wrong.

## Options

1. **Write the spec as the framework works.** `INT-AR-02` and `INT-AR-04` say that the mission and `autotest.cfg` are written once per session, under the profile of `p1`'s first start, and that every start of `p1` loads them from there. No code changes, except the comment of `Launch.autotest`, which says that a mission restart gives another list.
2. **Write the mission and the list for each start.** A game restart writes both into the new start's profile, and the `autotest` field goes. Each start's folder is then complete by itself, at the price of a copy of the mission per start.
3. **Move both out of the profile.** The mission and `autotest.cfg` go in the session folder, as `server.cfg` does, and both rules say so. No start then depends on another's folder.

## Recommendation

Option 1: the mission is the session's and does not change between starts, one copy serves all of them, and the framework does it already.

## Acceptance criteria

- `INT-AR-02` and `INT-AR-04` say which folder every start of a singleplayer `p1` takes `autotest.cfg` and its mission from, and the options of `p1` after a reload at level `game-restart` are those.
- A test asserts the `-autotest` and `-profiles` of a start with number 2.
- A singleplayer session comes back `ready` after two reloads at level `game-restart`.
- `python3 tools/okf_check.py` passes.
