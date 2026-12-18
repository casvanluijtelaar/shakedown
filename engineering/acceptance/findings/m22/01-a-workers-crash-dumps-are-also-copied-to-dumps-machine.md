---
type: Finding
id: m22-1
milestone: M22
title: In a parallel run a lost game's crash dumps are also copied to dumps/<machine>/, which the execution's reason names
description: "When a worker's game crashes in a parallel run, its dumps are copied to dumps/<worker>/<machine>/, where the result file's worker lists them, and a second time to dumps/p1/, shared by every worker, which is the path the execution's reason and the run's line give."
raised_by: test
for: developer
checks: ["US-109 RUN-08 RES-04 the crash dumps of each worker's lost game are in the run folder under dumps/<worker>/<machine>/, where the result file names them"]
stories: [US-109]
generated: { by: "claude-code/tester", at: 2026-12-18T14:07:21-08:00 }
addressed:
  - { by: "claude-code/developer", at: 2026-12-18T14:31:31-08:00, note: "A worker session knows its worker, so the execution's reason copies a lost machine's dumps to dumps/<worker>/<machine>/ only, the folder the result file's worker names, and nothing goes to dumps/<machine>/. The unit test us_109_run_08_res_04_a_workers_dumps_go_only_to_dumps_worker_machine and the end-to-end test us_109_run_08_every_worker_broken_leaves_the_rest_not_run_and_exits_2, whose workers crash, prove it; the check passes." }
verified:
  - { by: "claude-code/tester", at: 2026-12-18T14:41:30-08:00 }
---

# In a parallel run a lost game's crash dumps are also copied to dumps/<machine>/, which the execution's reason names

## What the spec promises

`contract/result-file.md`, the run folder: "`dumps/<worker>/<machine>/<file>` in a parallel run, each crash dump a worker's machine lost during the run left", and of a check execution: "`worker` Only in a parallel run: the worker that ran this execution ... Its `reason` concerns that worker's machine, and its `message` names the worker." `docs/results.md`: "A lost machine's crash dumps go to `dumps/<worker>/<machine>/`." `RUN-08`: "each worker's machine logs are kept apart". `US-109` 1: "the result file names `w2` and why it stopped".

## What the system does

`shakedown run --setup sp --parallel 2 US-109-crash US-109-crash <eight passing checks>`, where `US-109-crash` calls `[0] call skdfx_fnc_crash` on `p1` and then waits on it, so each worker's game crashes in turn (twice, runs `r-20261218-215911-9` and `r-20261218-220515-1`). The run itself is right: two executions `invalid` / `machine-lost`, eight `not-run` / `session-broken`, exit 2. The second run's folder holds:

```
dumps/p1/arma3_x64_2026-12-18_14-05-15.bidmp
dumps/p1/arma3_x64_2026-12-18_14-05-15.mdmp
dumps/p1/arma3_x64_2026-12-18_14-05-44.bidmp
dumps/p1/arma3_x64_2026-12-18_14-05-44.mdmp
dumps/w1/p1/arma3_x64_2026-12-18_14-05-15.bidmp
dumps/w1/p1/arma3_x64_2026-12-18_14-05-15.mdmp
dumps/w2/p1/arma3_x64_2026-12-18_14-05-44.bidmp
dumps/w2/p1/arma3_x64_2026-12-18_14-05-44.mdmp
```

`parallel.workers[].machines[].lost.dumps` names the copies under `dumps/w1/p1/` and `dumps/w2/p1/`, as the contract says. The execution's reason, and the run's line under it, name the other copies, here in the first run:

```
invalid US-109-crash  (2.6 s, w1)
        machine-lost: On worker w1: p1's process 12384 exited unasked with exit code 1 (0x00000001); its crash dumps: dumps/p1/arma3_x64_2026-12-18_13-59-12.bidmp, dumps/p1/arma3_x64_2026-12-18_13-59-12.mdmp. ...
```

So every worker's dumps land a second time in one folder, `dumps/p1/`, outside the layout of a parallel run, and the path a reader is given first is that one.

## What it costs

A test author who follows the dump path in the run's line or the execution's reason opens a folder that mixes every worker's `p1` dumps, so which game a dump came from is read only from its time, and two workers whose games crash in the same second write dumps of the same name into it, one over the other. Each dump is also stored twice, and dumps are large. The worker's copy under `dumps/<worker>/p1/` is whole, so nothing is lost today; low cost, but the reason contradicts the result file it sits in.

## The check that holds it

`US-109 RUN-08 RES-04 the crash dumps of each worker's lost game are in the run folder under dumps/<worker>/<machine>/, where the result file names them`
