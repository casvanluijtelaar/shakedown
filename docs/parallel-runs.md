---
type: Documentation
title: Parallel runs
description: How one command runs a singleplayer suite over several games at once, as many as the machine's memory holds, why the gain depends on the machine, how to read the workers in the run's lines, status and the result, what happens when a game fails, and what is refused while the workers run.
status: draft
---

# Parallel runs

`--parallel` spreads one singleplayer run over several games at once:

```
shakedown run --setup sp --parallel 4
```

With no session running, this starts up to four singleplayer games of setup `sp`, the **workers** `w1` to `w4`, and hands each check execution to the next worker that is free. It is still one run: one run id, one line per execution, one result file. At its end every worker is stopped, whatever the outcomes.

> **Warning: the gain depends on your machine.** Each game takes its own memory, processor time and start, and the other workers start only once `w1` is ready. On a machine with little memory or few processor cores, or where the game is slow to start, a parallel run can be only a little faster than one game, or not faster at all, and checks with tight wait ceilings can reach them. A parallel run is not recommended on a lower-powered PC. Time your suite once with and once without `--parallel` before you rely on it. A short suite gains nothing either way: the starts take longer than its checks.

## How many games start

You ask for 2 to 8 games; the machine's memory may lower that. The run starts `w1` alone, with the checks of a session start ([Starting a session, and when it fails](starting-and-failed-starts.md)). Once `w1` is `ready`, the run reads how much memory `w1`'s game uses and how much the machine has free, and starts as many more workers as fit, keeping a margin per game and some memory free for Windows. `w1` runs checks while the others start. The run's lines say how many started and why no more:

```
parallel run r-20261218-212406-6: starting w1 of 8 workers
session s-20261218-212406-w1: started p1 (process 14408)
session s-20261218-212406-w1: ready
w1 is ready: session s-20261218-212406-w1
w1's game holds 1.84 GB at ready; the machine has 8.05 GB free, room for 2 more games at 2.31 GB each with 2 GB left free
3 of 8 workers start: the machine holds no more (8.05 GB free, 1.84 GB for one game)
starting w2 to w3
```

When no further game fits, the run says `the run runs on w1 alone` and runs as a run without `--parallel` would. Closing other programs frees memory for more games.

## What the lines say

Each execution's line ends with the worker that ran it:

```
pass    parallel/US-108-crate  (7.3 s, w1)
pass    parallel/US-108-flag  (7.1 s, w3)
invalid ten #4  (5.9 s, w3)
        machine-lost: On worker w3: p1's process 11316 exited unasked with exit code 1 ...
w3 broke and takes no further check: p1's process 11316 exited unasked with exit code 1 (0x00000001)
w3 stopped
```

**Checks run in no fixed order across workers.** Each execution goes to the next free worker in the order of the selection, so executions on different workers overlap. A check that leans on what an earlier check left in the game can pass on one game and fail here. Every execution has its own reset, as on one game, so a check that is correct alone stays correct.

## When a game fails

- A worker whose start fails, other than `w1`, is named with the reason of its start, and the run goes on with the workers that started.
- A worker whose game is lost or whose session breaks during a check costs that check, which ends `invalid` as on one game, with a reason that starts `On worker <wN>:`. The worker takes no further check and is stopped; the others run the rest.
- When every worker has failed or broken, the executions left are listed as not run, `session-broken` or `session-failed`, and the command exits 2.
- A start of `w1` that is refused, Steam not running for one, refuses the run with exit code 4, as a session start does; a start of `w1` that fails starts no other worker and lists every execution not run, `session-failed`.
- Ending a game while Steam starts another can make that other game's start fail with exit code 53, as if Steam were not running.

## While it runs

`shakedown status` lists each worker with its session's id and state, the check it runs and its `p1` with that machine's health:

```
runner: running (process 8256)
session: none; a parallel run's workers run
worker w1: session s-20261218-211031-w1, running, running ten
  p1      client    ready      start 1 process 11548 profile C:\...\machines\p1-1
          health: 59.9 frames a second, answers in 0.016 s, mission time 61.2 s, frame 3591
worker w2: session s-20261218-211058-w2, running, running ten
  ...
run: r-20261218-211031-1 3 of 8 done, now "ten"
```

Each worker is a session of its own, so nothing names "the session" while they run: `exec`, `wait`, `expect`, `inspect`, `logs`, `errors`, `session start`, `session stop`, `reset`, `reload` and a second `run` are refused, exit 4, naming the run. `shakedown run stop`, or Ctrl+C in the console of `run`, stops the run and every worker. To look into a check that fails here, run it again without `--parallel`.

## What is refused

| Command | Exit | Why |
|---|---|---|
| `--parallel` with a dedicated setup | 3 | A parallel run takes a singleplayer setup. |
| `--parallel` with `--each-setup` | 3 | A parallel run takes one setup. |
| `--parallel` without `--setup` | 3 | A parallel run starts its own workers. |
| `--parallel 1` or above 8 | 3 | A parallel run takes 2 to 8 workers. |
| `--parallel` with a session running | 4 | Stop it first with `shakedown session stop`. |

A check that hands over to a person ([Handing over to a person](handing-over.md)) ends `fail` / `check-error` in a parallel run, since every worker is stopped at its end: run it without `--parallel`.

## The result

The result file has one `checks` entry per execution, each with its `worker`, and a `parallel` entry with the workers asked for and started, the memory the run read, and each worker with its state, its reason, its machines and its logs under `logs/<worker>/` ([Results and the result file](results.md#a-parallel-run)). `run_start` with `"parallel": n` does the same for an AI agent ([AI agents and the MCP tools](agent-tools.md)).
