---
type: Deferred
title: "A worker of a parallel run cannot be asked what is going on"
description: "While a parallel run's workers run, exec, wait, expect, inspect, logs and errors are refused, since they name a machine of the one session and every worker has its own p1; status lists the workers, and the result file keeps each execution's logs and evidence."
id: DEF-42
state: open
milestone: null
status: draft
---

# A worker of a parallel run cannot be asked what is going on

## Summary

`RUN-08` refuses the commands and tools that name a machine (`exec`, `wait`, `expect`, `inspect`, `logs`, `errors`) while a parallel run's workers run, with exit code 4 naming the run.

## Current behaviour

`status` lists each worker with its session's state and its `p1`. Every execution's evidence, script errors and machine log are in the result file, as in any run. A worker cannot be asked anything while it runs, and it is stopped at the run's end.

## The gap

An AI agent watching a long parallel run cannot inspect the game of a check that hangs on one worker until the run ends, and then the game is gone. It reruns the check without `--parallel` to look at it.

## Options

1. **`--worker <wN>`** on each command and a `worker` argument on each tool, which together with `--machine p1` names one worker's machine; without it, the command is refused as now.
2. **A worker kept up at the end**: a run option that leaves the session of the worker whose check failed running, as the session of `MAN-01` stays.
3. Leave it: rerun the check alone.

## Recommendation

Option 3 until an agent's use of a parallel run shows it needs the game, then option 1, which changes no command's meaning without the new option.

## Acceptance criteria

- Option 1: during a parallel run, `shakedown inspect --worker w2 --machine p1` returns `w2`'s `p1` state while it runs a check, and without `--worker` the command is refused naming the workers.
