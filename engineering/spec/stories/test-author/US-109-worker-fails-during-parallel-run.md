---
type: User Story
title: "A worker fails to start or breaks during a parallel run"
description: "When one game of a parallel run fails to start or its session breaks, only the execution it was running is lost, the other workers run the rest, and nothing is left running."
status: draft
id: US-109
role: test-author
kind: system fail
requirements: [RUN-08, DM-05, SES-04, STP-02]
---

# US-109 A worker fails to start or breaks during a parallel run

As a test author, I want one game that dies in a parallel run to cost only the check it was running, so that a suite I walked away from still gives me every verdict the other games could reach.

## Acceptance criteria

1. When `w2`'s game is ended during an execution of a run with `--parallel 3`, that execution ends `invalid` / `machine-lost` naming `w2`, `w2`'s session is stopped, and `w1` and `w3` run every execution left; the result file names `w2` and why it stopped.
2. When a worker other than `w1` fails its start, the result file names it with the reason of `SES-04`, and the run runs on the workers that started.
3. When every worker has failed or broken, the executions not run are listed `not-run` / `session-failed` or `not-run` / `session-broken`, and the command exits 2.
4. After each of these, no game process of the run runs.

## Next to

- [US-108](US-108-parallel-singleplayer-run.md) (feature): run a singleplayer suite over several games at once.
