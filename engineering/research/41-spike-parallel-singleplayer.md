---
type: Research
title: "Spike SPK-26: several singleplayer games at once"
description: "Whether one machine runs a singleplayer suite faster over several games at once, measured with 24 executions of a representative check spread over 1, 2, 3, 4 and 6 singleplayer sessions started together, vanilla and with CBA and ACE3, on a Windows machine with 8 logical processors and 16 GB: every execution passed, no machine was flagged unhealthy, physics kept real time, scheduled code slowed by up to 1.75 times, each game took 1.9 GB vanilla and 2.25 GB with CBA and ACE3 from its ready state on, a start grew from 31 s alone to 48 s with six together, and the whole command took 44 % of one game's time with four; memory, not the processor, is what decides how many games a machine holds."
status: stable
generated: { by: "claude-code/developer", at: 2026-12-18T20:12:24Z }
sources:
  - { id: runs, resource: "Runs of 2026-12-18 on a Windows machine (AMD EPYC 9354, 8 logical processors, 16 GB, NVIDIA RTX 2000 Ada, about 11.7 GB free with no game running), Arma 3 2.22 stable, Shakedown 0.2.1 installed, CBA_A3 and ACE3 from the Steam Workshop; the check and the method are given in this document", read: 2026-12-18 }
  - { id: r30, resource: "engineering/research/30-spike-late-joiners.md", read: 2026-12-18 }
  - { id: r36, resource: "engineering/research/36-spike-frame-rate-and-answer-time.md", read: 2026-12-18 }
  - { id: r20, resource: "engineering/research/20-licenses-and-rules.md", read: 2026-12-18 }
  - { id: code, resource: "crates/shakedown/src/runner/mod.rs (the runner's one session), crates/shakedown/src/runner/session.rs (the session id), crates/shakedown/src/paths.rs (the runner's folder from LOCALAPPDATA)", read: 2026-12-18 }
---

# Spike SPK-26: several singleplayer games at once

A dedicated session already runs several `arma3_x64.exe` processes on one machine under one Steam account, each with its own profile folder[^r30]. `SPK-26` (`engineering/spec/06-open-questions.md`) asks whether the same holds for several singleplayer sessions at once, and whether a suite spread over them ends sooner on one machine, before `CR-72` is planned.

## How it was measured

The framework holds one session per runner and one runner per user folder[^code], so no code was changed: each game was a whole `shakedown run --setup <setup>` in its own copy of one project, with `LOCALAPPDATA` set to a folder of its own, so each had its own runner, run record and session, as the framework's own tests already do. A driver started the N commands together, read the working set of every `arma3_x64.exe` every 5 s, and after the last command ended stopped each runner by the process id in its `runner.json`[^runs].

The suite was 24 executions of one check, given by id 24 / N times to each of the N commands. The check builds a scene of 10 vehicles and 20 boxes, drops a quad bike from 60 m and waits for it to land, timing the fall on the wall clock and in mission time with the lowest `diag_fps` seen, then runs a scheduled loop of 1,000,000 iterations and times it, and keeps the frame rate as evidence. A scheduled script gets a fixed share of each frame, so the loop stands for a mod's scheduled code and the fall for its physics. Setups `sp` (no mod) and `sp-ace` (CBA_A3 and ACE3).

## Results

Every one of the 168 executions passed. No check was `invalid`, so no machine crossed the health watch's floor of 10 frames a second[^r36]. No start failed, and no game left a process behind.

| Setup | Games | Whole command | Run alone | Start and stop | Check, median | Scheduled loop, median | Frame rate, median | Lowest in a fall | Memory, all games |
|---|---|---|---|---|---|---|---|---|---|
| `sp` | 1 | 197 s | 166 s | 31 s | 6.7 s | 1.50 s | 69 | 23 | 1.9 GB |
| `sp` | 2 | 122 s | 85 to 89 s | 32 to 37 s | 7.0 s | 1.66 s | 61 | 40 | 3.8 GB |
| `sp` | 3 | 117 s | 57 to 79 s | 34 to 38 s | 9.7 s | 3.85 s | 32 | 25 | 5.6 GB |
| `sp` | 3, again | 102 s | 57 to 61 s | 40 to 41 s | 7.5 s | 1.85 s | 60 | 29 | 5.6 GB |
| `sp` | 4 | 87 s | 43 to 47 s | 40 to 43 s | 7.5 s | 2.14 s | 60 | 29 | 7.5 GB |
| `sp` | 6 | 83 s | 31 to 34 s | 48 to 51 s | 8.0 s | 2.63 s | 60 | 21 | 11.2 GB |
| `sp-ace` | 1 (8 executions) | 101 s | 58 s | 44 s | 7.1 s | 1.73 s | 64 | 42 | 2.3 GB |
| `sp-ace` | 3 | 127 s | 57 to 78 s | 46 to 49 s | 7.5 s | 1.93 s | 60 | 25 | 6.7 GB |
| `sp-ace` | 4 | 112 s | 43 to 61 s | 48 to 51 s | 8.7 s | 2.82 s | 46 | 23 | 9.0 GB |

"Run alone" is the run's own `duration_s` in each result file; "start and stop" is the command's time less the run's. At one game with CBA and ACE3, 24 executions would take about 44 s and three times 58 s, about 216 s.

- **The gain is in the run, the start stays.** Four games ran the 24 executions' run in 43 to 47 s against 166 s for one, 3.5 times faster, and six in 31 to 34 s, 4.9 times. Every game's start ran at the same time as the others, but it grew: 31 s alone, about 40 s with four, about 50 s with six, and 44 to 51 s with CBA and ACE3. The whole command at four games took 44 % of one game's time, and at six 42 %: past four games on this machine a short suite gains little, a long one still gains.
- **Physics kept real time.** The 60 m fall took 3.47 to 3.49 s on the wall clock and in mission time in every run, at every number of games. No machine lost mission time.
- **Scheduled code slowed.** The loop took 1.50 s alone and up to 2.63 s with six games, 1.75 times as long, since each game drew fewer frames and a scheduled script runs a fixed share of each. One run of three games drew a median of 32 frames a second and took 3.85 s for the loop, where its repeat drew 60 and took 1.85 s: the same number of games on the same machine can differ by twice from one run to the next. A check whose wait ceilings fit one game with little room can reach them with several.
- **Memory decides how many.** A game took 1.9 GB with no mod and 2.25 GB with CBA and ACE3, the same at one game as at six. It reached that at its ready state, about 45 s after launch, and held it through the run: the working set of the first game at ready foretold every later sample within 5 %. Six games without mods took 11.2 GB of the machine's 11.7 GB free and still passed. No run here reached the point where the machine pages, so what a paging machine does to the games is not measured here. A game's memory depends on the mods and the scene, so a fixed number per game does not hold across projects.
- **Steam and the files.** Six singleplayer games under one Steam account started and ran together. Each read the same mod folders and the framework's addon at once, which no game locked against another. Each session's mission lies in its own `p1` profile folder (`INT-AR-04`), so the games share no file they write.
- **Session ids.** The sessions started in the same second got the same id, `s-20261218-200427` six times, since a session id is a UTC time to the second[^code]. Here each lived in its own project and its own runner; sessions of one runner need ids unique within it.

## What it means for the framework

The game allows it, and the runner does not yet. The runner holds one session (`SES-02`), and its commands name "the session". What a parallel run needs:

1. **One runner, several sessions of one setup.** The worker sessions of one run, each with its own id, folder, job object, token and `p1`; the extension's hello already names its session (`P-01`, `SEC-03`), so messages reach the right one. A session id unique within the runner.
2. **A queue of check executions.** Each execution goes to the next worker that is free, in the selection's order (`RUN-03`), so executions overlap and no order between them holds. Each keeps its own reset, so a check that is correct alone stays correct, unless it leans on what an earlier check left behind, which a parallel run shows.
3. **A memory check that measures instead of guessing.** Start one worker, read its working set at its ready state, and start as many more as fit in the free memory with room to spare; the first worker takes executions meanwhile, so the measure costs no time. A machine that holds fewer games than asked runs with fewer and says why, rather than paging into checks that end `invalid`.
4. **One result for the run.** One run id, one result file, every execution naming its worker, the number of workers asked and started, and each worker's machine log apart from the others'.
5. **Singleplayer first.** A dedicated session uses a server, its clients and five ports, so several at once multiply memory by the setup's size and need a port block each. Not measured here.

Several game processes from one installation on one computer under one Steam account are the owner's judgment under the EULA, as research 20 says[^r20]; dedicated sessions already run them, and a parallel run adds no copy of the executable and no network beyond loopback.

## Limits of this spike

One machine, a cloud machine with 8 logical processors, one run per number of games, two for three. A synthetic check in an empty VR mission; a mod's own checks can draw more memory and more frames. The game windows' focus (`DEF-34`) was not observed. The numbers set the documentation's table of what a machine needs and the demo's measure, not a promise for every machine.

[^runs]: Runs of 2026-12-18; see `sources`.
[^r30]: `engineering/research/30-spike-late-joiners.md`, "Memory".
[^r36]: `engineering/research/36-spike-frame-rate-and-answer-time.md`.
[^r20]: `engineering/research/20-licenses-and-rules.md`, section (b).
[^code]: `crates/shakedown/src/runner/mod.rs`, `session.rs`, `paths.rs`.
