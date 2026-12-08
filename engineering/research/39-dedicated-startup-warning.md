---
type: Research
title: "The a3_characters_f warning every dedicated server logs at its start"
description: "Where the line 'You cannot play/edit this mission; it is dependent on downloadable content that has been deleted. a3_characters_f' that issue 1 reports comes from: arma3server_x64.exe and arma3server.exe of Arma 3 2.22.154089 write it on every start, after PhysX starts and before any mission is read, with no mod, no server.cfg, an empty MPMissions and a fresh profile, while a game client, a headless client and singleplayer never write it; it is the engine's missing-addon message, reported since 1.66 and called harmless, no run of Shakedown sees it and no check fails on it, so Shakedown changes no code; the owner chose to leave it undocumented."
status: draft
generated: { by: "claude-code/developer", at: 2026-12-08T19:49:01Z }
sources:
  - { id: issue, resource: "GitHub issue 1 of this repository, 'Dedicated server start logs \"dependent on downloadable content that has been deleted. a3_characters_f\"; the engine writes it, not the generated mission', body as filed, no comments", read: 2026-12-08 }
  - { id: runs, resource: "Game runs on a Windows 11 machine with Arma 3 2.22.154089 installed under C:\\Program Files (x86)\\Steam and Steam logged in, 2026-12-08 19:41 to 19:49 UTC: six bare server starts outside Shakedown (each with a fresh -profiles folder, -port=2602 and -name=server, output discarded, the RPT deleted after the lines below were taken), one Shakedown 0.2.1 dedicated session with one client and one headless client and a passing run of one check on it, and one Shakedown singleplayer session, all with mods = []", read: 2026-12-08 }
  - { id: strings, resource: "The game's Dta\\languagecore_f.pbo, Arma 3 2.22.154089, the string table entry whose English text is the warning's first sentence", read: 2026-12-08 }
  - { id: search, resource: "Web searches on 2026-12-08 for the warning's text with a3_characters_f and with dedicated server; the search result for https://feedback.bistudio.com/T121712 summarises it as dedicated servers flagging a3_characters_f as missing since update 1.66 while characters_f.pbo is present. The tracker page answered 403, and a fetch of its Wayback copy was refused by this session's permission system, so the page itself was not read", read: 2026-12-08 }
  - { id: tcadmin, resource: "https://community.tcadmin.com/topic/11904-arma-servers/, posts of 2023-04-29 to 2023-05-04", read: 2026-12-08 }
  - { id: docs, resource: "docs/script-errors-and-logs.md, sections on the run's log lines and shakedown logs; docs/dedicated-sessions.md", read: 2026-12-08 }
  - { id: spec, resource: "engineering/spec/client-requirements.md (CR-23, CR-24, CR-31, section 2), engineering/spec/03-functional-requirements.md (LOG-01 to LOG-04), engineering/spec/07-tech-stack.md (EP-01, EP-06)", read: 2026-12-08 }
---

# The a3_characters_f warning every dedicated server logs at its start

Issue 1 reports that every dedicated server Shakedown 0.2.1 starts writes this line to its RPT during start-up, and that a bare server started without Shakedown writes it too[^issue]:

```
Warning Message: You cannot play/edit this mission; it is dependent on downloadable content that has been deleted.\na3_characters_f
```

The issue asks for a way to tell such engine start-up lines from lines the mod under test causes, and offers four solutions: tag log lines by phase, a project key for accepted lines, a documented known line, and finding the root cause[^issue]. This research checks the issue's claims on a second machine, narrows where the line comes from, and weighs what Shakedown should do.

## 1. What the runs show

Every run below was on one Windows 11 machine whose game is installed under `C:\Program Files (x86)\Steam`, a different machine, Windows version and install path from the issue's[^runs]. The bare servers ran with `-port=2602 -profiles=<fresh folder> -name=server` and nothing else unless the table says so; each was stopped by its process id once its RPT reached `Loading movesType CfgGesturesMale`, or after 60 s[^runs].

| Run | Started as | What was different | Warning |
|---|---|---|---|
| 1 | `arma3server_x64.exe`, bare | `-config` with a `server.cfg` of `loopback`, `BattlEye = 0`, `verifySignatures = 0` and no `class Missions` | yes, RPT line 577 |
| 2 | the same | the three mission folders left in `<game>\MPMissions` moved out, so it held only `readme.txt` (put back after) | yes, line 577 |
| 3 | the same | as run 1, to read the lines around it | yes, line 577 |
| 4 | `arma3server.exe` (32-bit), bare | as run 1 | yes, line 577 |
| 5 | `arma3server_x64.exe`, bare | no `-config` at all | yes, line 577 |
| 6 | Shakedown dedicated session, server | `clients = 1`, `headless = 1`, `mods = []`, `world = "VR"` | yes, on the server only |
| 6 | the same session, `p1` | game client | no |
| 6 | the same session, `hc1` | headless client | no |
| 7 | Shakedown singleplayer session, `p1` | `mods = []` | no |

In every server run the line comes three seconds after `PhysX3 SDK Init ended.` and just before `Loading movesType CfgGesturesMale`, on the same line number of the RPT, before the server reads any mission; on the Shakedown session the server's `Starting mission:` followed six seconds later[^runs]. The client and the headless client of run 6 and the singleplayer `p1` of run 7 pass from PhysX to `Loading movesType CfgGesturesMale` with no warning between[^runs].

On the session of run 6, `shakedown run` of one check that asserts nothing passed. The run's `logs\server.log`, `logs\p1.log` and `logs\hc1.log` held five lines each and none held the warning; only `shakedown logs --machine server` without `--run`, which reads the whole RPT, showed it[^runs]. That matches the documented rule that a run's lines begin at its start marker[^docs].

So the issue's claims hold on a second machine: the line is written by the dedicated server binaries themselves, on every start, whatever the mission, the `server.cfg`, the `MPMissions` folder, the profile or Shakedown do, and no other kind of game process writes it[^runs].

## 2. What the line is

The game's string table holds the warning's text under the key `str_msg_addon_missing`[^strings]: it is the engine's message for content a mission needs that is not loaded, the same box a mission whose `addons[]` names an absent addon raises. Here it names `A3_Characters_F`, the base game's character addon, which is loaded: the issue found `isClass (configFile >> "CfgPatches" >> "A3_Characters_F")` true on the server and `B_Soldier_F` resolving[^issue]. The engine raises the box during its own start-up on something no option or file Shakedown controls reaches. What inside the engine raises it cannot be learnt through the documented interfaces Shakedown keeps to (`EP-01`)[^spec].

The line is old and known. Bohemia's feedback tracker holds a report, T121712, that dedicated servers flag `a3_characters_f` as missing since game update 1.66 (2016) while `characters_f.pbo` is present; that is from the search engine's summary of the page, since the page itself answered 403 and its archived copy was not read[^search]. A server host reported the same line in 2023 with no mods, after verifying the game's files and reinstalling, and another answered that "this error has been around for a long time. Doesn't seem to affect anything"[^tcadmin]. No search found a fix[^search].

**Verifying the game's files.** Neither the issue's machine nor this one has run Steam's "Verify integrity of game files". The answer does not depend on it: the line shows on two machines with different installs, on both server binaries, and on a host who did verify[^runs][^tcadmin]. An owner who wants that last doubt gone: with no game running, open Steam's Library, right-click Arma 3, choose Properties, then Installed Files, then "Verify integrity of game files", wait for it to finish, and start a bare server as in run 5; the warning at line 577 of its RPT says the install was not the cause.

## 3. What it costs a Shakedown user

Nothing in Shakedown's verdict. A check's outcome depends on its steps, its waits, its assertions and the script errors the agent catches during it (`CR-23`, `CR-31`), and a `Warning Message` line is neither; a run's logs and every check's `evidence.logs` start after the warning, so no check sees it[^runs][^docs]. A dedicated server shows no box, and the line does not hold its start: the server of run 6 went on to its mission, the session was ready and its check passed[^runs].

The cost is to a project that reads a machine's whole RPT and fails on any warning box, as the issue's own start-up gate does[^issue]. Such a gate fails every dedicated start on every machine, with or without Shakedown, because it reads the engine's own start-up as if the mod had written it. The project has what it needs already: `shakedown logs --run <id> --machine server` gives only the run's lines, and the whole-RPT view keeps the engine's `Starting mission:` line, so a gate can read from there[^docs].

## 4. Options

1. **Change no code; document the line.** `docs/script-errors-and-logs.md` names the warning as a line every dedicated server of game 2.22 writes during its own start-up, before any mission and outside every run, and says how a project reads only what follows a mission's start or only a run's lines. It costs one paragraph and locks in nothing. It goes stale if a game update stops writing the line, which a reader notices at no cost.
2. **Tag each log line by phase** (the issue's first option). `shakedown logs` and its JSON would mark lines before the session mission starts as start-up. It changes the contract of `logs` (`LOG-03`) and its JSON, needs the runner to find the engine's `Starting mission:` line per machine and keep that working across mission restarts and reloads, and its tests. It answers a need one user's gate has, which `--run` already meets for every check, and no story asks for it.
3. **A project key of accepted lines** (the issue's second option). A new key in `shakedown.toml`, a matcher, a report of accepted lines apart from the rest. It is a filter on output that Shakedown itself never judges: no outcome reads warning lines, so an accept list has nothing in Shakedown to act on. It adds a contract surface to keep forever for one engine line.
4. **Filter the line out.** Shakedown drops the known line from what `logs` returns. It breaks `CR-24` and `LOG-03`, which keep each machine's log as the game wrote it, and would hide the line if it ever meant something.
5. **Report it to Bohemia** (the issue's fourth option). The tracker already holds T121712[^search]; a fresh note on 2.22 is the owner's to post, and nothing in Shakedown waits on it.

## 5. Recommendation

Option 1. The warning is the dedicated server's own, it costs no check anything, and Shakedown already gives a project the lines of a run apart from the engine's start-up. Options 2 and 3 build a general mechanism for one engine line that touches no verdict, which the MVP-first rule and section 2 of the client requirements leave out until use shows more such lines matter[^spec]. If more engine lines turn up that projects need to tell apart, option 2 is the one to weigh then, since it needs no list of known lines. The owner decided on 2026-12-08 against the documentation change and chose option 5 for Shakedown: the line is the engine's own, harmless and outside every run's logs. Issue 1 was answered and closed as not planned, and [DEF-39](../plan/deferred/39-dedicated-startup-warning-undocumented.md) records the decision.

[^issue]: GitHub issue 1, body.
[^runs]: Game runs of 2026-12-08, 19:41 to 19:49 UTC.
[^strings]: `Dta\languagecore_f.pbo`, Arma 3 2.22.154089.
[^search]: Web searches of 2026-12-08; feedback tracker T121712, summary only.
[^tcadmin]: TCAdmin community forum, topic 11904, 2023.
[^docs]: `docs/script-errors-and-logs.md`.
[^spec]: `engineering/spec/client-requirements.md`, `engineering/spec/03-functional-requirements.md`, `engineering/spec/07-tech-stack.md`.
