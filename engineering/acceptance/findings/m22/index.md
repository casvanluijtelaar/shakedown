---
type: Index
title: M22 findings
description: The findings of M22 Parallel singleplayer runs.
---

# M22 findings

* [In a parallel run a lost game's crash dumps are also copied to dumps/<machine>/, which the execution's reason names](01-a-workers-crash-dumps-are-also-copied-to-dumps-machine.md) - When a worker's game crashes in a parallel run, its dumps are copied to dumps/<worker>/<machine>/, where the result file's worker lists them, and a second time to dumps/p1/, shared by every worker, which is the path the execution's reason and the run's line give.
