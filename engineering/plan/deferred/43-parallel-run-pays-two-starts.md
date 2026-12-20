---
type: Deferred
title: "A parallel run pays two game starts before its other workers run checks"
description: "ENV-02 starts the other workers only once w1 is ready, so a parallel run waits two starts before they take a check; on a machine whose game takes about 70 s to start, the M22 demo's 24 executions over three workers took 78 % of one game's time, against 51 % to 53 % when a start took about 30 s."
id: DEF-43
state: open
milestone: null
status: draft
---

# A parallel run pays two game starts before its other workers run checks

## Summary

A parallel run starts `w1` alone, reads its working set at `ready`, and only then starts the workers that fit (`ENV-02`, `RUN-08`). `w1` runs checks meanwhile, but the other workers take their first check one start after `w1` does. The gain of a parallel run is the time of the checks it spreads, less that second start, so it shrinks as the game's start grows against the suite's length.

## Current behaviour

The owner's demo of M22 on 2026-12-20, 24 executions of `e2e/tests/parallel/` in `sp-cba`: `w1` was ready 72 s after its start, `w2` and `w3` 77 s after theirs, and the one game of the run without `--parallel` 63 s after its start. By the time `w2` and `w3` were ready, `w1` had run 10 of the 24 executions. `--parallel 4` started three workers (8.52 GB free once `w1` was ready, 1.87 GB for one game) and took 183.5 s; one game took 236.7 s, 78 %. The developer's run of the same demo and the M22 test round, with starts of about 30 s, took 53 % and 51 %.

## The gap

On a machine or a day where a game takes about a minute to start, a parallel run of a suite of a few minutes saves a fifth of the time instead of about half, and `--parallel 2` saves less. Why the starts of 2026-12-20 took twice as long as those of 2026-12-18 is not known; Steam had started minutes before.

## Options

1. **Start the other workers with `w1`, at a working set estimated from the setup's mods**, and stop the last ones started if `w1`'s working set at `ready` shows they do not fit. This is a change to `ENV-02`, which measures instead of guessing, and a game stopped during its start costs the machine memory while it runs.
2. **Keep a game's working set by setup between runs**, in the project's `.shakedown` folder, and start every worker at once when a number is kept and the free memory holds it; the first run of a setup measures as it does now. M22 left this out ("Left out").
3. **Find why a start took about 70 s** before changing anything: a spike that times `w1`'s start with Steam just started and with Steam running for an hour, on the same build.
4. Leave it: `docs/parallel-runs.md` warns that the gain depends on the machine, that a lower-powered PC may gain nothing, and that a short suite gains nothing.

## Recommendation

Option 3 first, as a bounded research round: if a cold Steam explains the slow starts, the docs say so and nothing else changes. If starts of about a minute are common, option 2, which keeps `ENV-02`'s measurement and pays the second start only once per setup.

## Acceptance criteria

- Option 3: the start time of `w1` in `sp-cba`, measured five times with Steam just started and five times with Steam running for an hour, is in the research bundle, and `docs/parallel-runs.md`'s warning says what it found, without numbers of one machine.
- Option 2: a second `run --setup sp-cba --parallel 4` on the same machine starts every worker that fits at once, its lines say the number it used came from the earlier run, and the demo's 24 executions take under 60 % of one game's time with starts of about 70 s.
