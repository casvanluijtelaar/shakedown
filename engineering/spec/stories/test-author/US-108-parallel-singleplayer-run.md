---
type: User Story
title: "Run a singleplayer suite over several games at once"
description: "A test author runs a singleplayer selection over several games at once with one command, and gets one result file, in which each execution names its game, sooner than with one game."
status: draft
id: US-108
role: test-author
kind: feature
requirements: [RUN-08, ENV-02, SES-02, STP-02, RES-01]
---

# US-108 Run a singleplayer suite over several games at once

As a test author, I want a long singleplayer suite spread over as many games as my machine holds, so that a full pass ends in a fraction of the time one game takes.

## Acceptance criteria

1. With no session running, `shakedown run --setup <a singleplayer setup> --parallel 3` over 24 executions of checks that pass starts the workers `w1`, `w2` and `w3`, runs every execution once, prints one line per execution naming its worker, and exits 0, with one result file in which every execution names its worker and the run names three workers asked for and three started.
2. On a machine that holds four games, the same 24 executions with `--parallel 4` take the whole command under 60 % of the time the same command takes without `--parallel` (`SPK-26` measured 44 %).
3. `--repeat 4` with `--parallel 2` runs each check's four repeats over both workers, and the summary of `DM-09` counts all four.
4. While the run runs, `status` lists each worker with its session's state and its `p1`; `shakedown session start` is refused naming the run.
5. After the command, stopped with Ctrl+C or not, no game process of the run runs.
6. `--parallel` with a dedicated setup, with `--each-setup`, without `--setup`, or with 1 or 9 is refused with exit code 3, saying why; with a session running, with exit code 4.

## Next to

- [US-109](US-109-worker-fails-during-parallel-run.md) (system fail): a worker fails to start or breaks.
- [US-110](US-110-more-games-than-memory-holds.md) (mistake): more games than the machine holds.
