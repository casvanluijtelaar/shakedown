---
type: Deferred
title: "The dedicated server's start-up warning about a3_characters_f is not documented"
description: "Every dedicated server of Arma 3 2.22 writes the engine's missing-addon warning naming a3_characters_f during its own start-up, before any mission and outside every run, and nothing in docs/ says so; the owner chose on 2026-12-08 to leave it undocumented, since the line is the engine's own, harmless and outside every run's logs, so the item is closed with no docs or code change."
id: DEF-39
state: done
milestone: null
status: draft
---

# The dedicated server's start-up warning about a3_characters_f is not documented

## Summary

GitHub issue 1 reports that every dedicated server writes `Warning Message: You cannot play/edit this mission; it is dependent on downloadable content that has been deleted.\na3_characters_f` to its RPT during start-up. [Research 39](../../research/39-dedicated-startup-warning.md) found that `arma3server_x64.exe` and `arma3server.exe` of game 2.22.154089 write it on every start, with no mod, no `server.cfg`, an empty `MPMissions` and a fresh profile, while a game client, a headless client and singleplayer never do, and that no run or check of Shakedown sees it. The gap is in the documentation only, and the owner chose to leave it.

## Current behaviour

- The line is the engine's missing-addon message (`str_msg_addon_missing`), written about three seconds after `PhysX3 SDK Init ended.` and before the server reads any mission (research 39, sections 1 and 2).
- A run's logs and each check's `evidence.logs` begin at the run's start marker (`LOG-04`), so they never hold it, and no outcome reads warning lines (`CR-31`).
- `shakedown logs --machine server` without `--run` returns the whole RPT (`LOG-03`), the warning included.
- `docs/script-errors-and-logs.md` and `docs/dedicated-sessions.md` do not mention it.

## The gap

A test author or a project gate that reads a server's whole RPT finds a warning box naming a base-game addon on every dedicated start and has nothing in the documentation to tell it that the engine writes it, not the mod under test or Shakedown's mission.

## Options

1. **Document the line.** One paragraph in `docs/script-errors-and-logs.md`, under reading logs: every dedicated server of game 2.22 writes this warning during its own start-up, before any mission and outside every run; Shakedown's outcomes do not read it; to read only what a mod and its checks caused, use `shakedown logs --run`, or read a server's whole log from its `Starting mission:` line on. No code, no contract change beyond the user guide.
2. **Tag log lines by phase.** `logs` and its JSON mark each line as start-up or mission. It changes `LOG-03` and the JSON of `logs`, and needs the runner to find each machine's mission start across mission restarts and reloads. No story asks for it.
3. **A project key of accepted lines.** A new `shakedown.toml` key that lists lines to report apart. Shakedown judges no warning line, so the key acts on nothing in Shakedown and stays in the contract for one engine line.
4. **Filter the line out of `logs`.** Breaks `CR-24` and `LOG-03`, which keep each machine's log as the game wrote it.
5. **Leave it.** Each project finds the line and filters it its own way.

Research 39, section 4, weighs each.

## Recommendation

Option 5: leave it, by the owner's choice of 2026-12-08. Research 39 recommended option 1, one paragraph in `docs/script-errors-and-logs.md`. The owner chose not to document the line because it is the engine's own, harmless, and outside every run's logs: no run's or check's logs hold it, no outcome reads it, and a project that reads a server's whole RPT already has `shakedown logs --run` and the engine's `Starting mission:` line to read only what follows a mission's start. Documenting one engine line would also invite a list of every other one. GitHub issue 1 was answered with these findings and closed as not planned.

`docs/` and the code are unchanged. If more engine start-up lines turn up that projects need to tell apart from a mod's own, a new item weighs option 2 then, since it needs no list of known lines. Whether to add a note on 2.22 to Bohemia's tracker report T121712 is the owner's call; nothing here waits on it.

## Acceptance criteria

- The owner has decided between documenting the line and leaving it. Done on 2026-12-08: left undocumented.
- GitHub issue 1 is answered and closed. Done on 2026-12-08, as not planned.
- `docs/` holds no change for this item.
- `python3 tools/okf_check.py` passes.
