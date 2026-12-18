---
type: Documentation
title: Parallel runs
description: How one command runs a singleplayer suite over several games at once, as many as the machine's memory holds, when that pays and what a machine needs for how many games, how to read the workers in the run's lines, status and the result, what happens when a game fails, and what is refused while the workers run.
status: draft
---

# Parallel runs

A long singleplayer suite on one game pays the game's start once and then runs its checks one after another. A machine with memory to spare can run several games at once: `--parallel` spreads one run over them.

```
shakedown run --setup sp --parallel 4
```

With no session running, this starts up to four singleplayer games of setup `sp`, the **workers** `w1` to `w4`, and hands each check execution to the next worker that is free. It is one run: one run id, one line per execution, one result file. At its end every worker is stopped, whatever the outcomes.

## When it pays

The games start together, but each still takes its start: about 30 s alone, about 40 s with four, about 50 s with six, longer with more mods. The gain is in the checks that run after that, so a suite of a few short checks gains nothing, and a suite that runs for minutes on one game gains most.

On a machine with 8 logical processors and 16 GB, the run measured for this framework took these times for 24 executions of a check that builds a scene of 30 objects, drops a vehicle from 60 m and runs a scheduled loop:

| Games | Setup | Whole command | Of one game's time |
|---|---|---|---|
| 1 | no mod | 197 s | 100 % |
| 2 | no mod | 122 s | 62 % |
| 4 | no mod | 87 s | 44 % |
| 6 | no mod | 83 s | 42 % |
| 1 | CBA and the fixture mods | 189 s | 100 % |
| 4 | CBA and the fixture mods | 100 s | 53 % |

The first four rows ran every game started together (research `SPK-26`); the last two are `run --parallel 4` as it works, where the other workers start once `w1` is ready, so they come about one start later.

## What a machine needs for how many games

| Each game needs | Measured |
|---|---|
| Memory | 1.8 to 1.9 GB with no mod, 2.25 GB with CBA and ACE3, more with a mod's own scene. A game reaches it by its ready state and holds it. |
| Free memory left | 2 GB, for Windows and everything else. A machine that pages ends checks `invalid` instead of running them. |
| Processor threads | Six games ran on 8 threads with every check passing and no game flagged by the health watch. |
| Start time | 30 s alone, about 40 s with four, about 50 s with six. |
| Scheduled code | Slows with each game: a loop that took 1.5 s alone took up to 2.6 s with six games, since each game draws fewer frames. Physics kept real time. A check whose wait ceilings fit one game with little room can reach them with several. |

So a machine with 16 GB and about 11.7 GB free with no game running starts four games with CBA and a small mod, and three with CBA and ACE3, by the count below; all six games of the measurement above fit only because they were started together without the count's margin.

## How many games start

You ask for a number from 2 to 8; the machine's memory may lower it. The run starts `w1` alone, with the checks of a session start ([Starting a session, and when it fails](starting-and-failed-starts.md)). Once `w1` is `ready`, it reads `w1`'s working set and the machine's free physical memory, and starts at once as many more workers as fit, each counted at `w1`'s working set plus a quarter, with 2 GB left free. `w1` runs checks while the others start.

```
parallel run r-20261218-212406-6: starting w1 of 8 workers
session s-20261218-212406-w1: started p1 (process 14408)
session s-20261218-212406-w1: ready
w1 is ready: session s-20261218-212406-w1
w1's game holds 1.84 GB at ready; the machine has 8.05 GB free, room for 2 more games at 2.31 GB each with 2 GB left free
3 of 8 workers start: the machine holds no more (8.05 GB free, 1.84 GB for one game)
starting w2 to w3
```

When no further game fits, the run says `the run runs on w1 alone`, and runs as a run without `--parallel` would.

**Find your machine's number** from these lines: the free memory once `w1` is ready, divided by the game's working set plus a quarter, after the 2 GB left free, is how many more games fit. Close what you do not need, or ask for fewer, and the number holds from run to run with the same mods.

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

**Checks run in no fixed order across workers.** Each execution goes to the next free worker in the order of the selection, so two executions on different workers overlap, and a check that leans on what an earlier check left in the game passes on one game and fails here. Every execution has its own reset, as on one game, so a check that is correct alone stays correct.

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
