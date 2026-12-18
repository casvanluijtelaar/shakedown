---
type: Deferred
title: "A parallel run takes only a singleplayer setup"
description: "RUN-08 runs a selection over several sessions at once only for one singleplayer setup; several dedicated sessions at once, and --parallel with --each-setup, are refused, since a dedicated session is several games and five ports and SPK-26 measured only singleplayer."
id: DEF-41
state: open
milestone: null
status: draft
---

# A parallel run takes only a singleplayer setup

## Summary

`RUN-08` spreads a selection over up to eight sessions of one singleplayer setup. A dedicated setup and `--each-setup` with `--parallel` are refused with exit code 3.

## Current behaviour

`run --setup <dedicated setup> --parallel <n>` and `run --each-setup --parallel <n>` are refused, saying a parallel run takes one singleplayer setup.

## The gap

A suite whose promises need a server, its clients and a headless client runs one session at a time, and a run over every setup runs its singleplayer setups one game at a time.

## Options

1. **Several dedicated sessions at once.** Each worker is a whole dedicated session: its own `server.cfg`, mission copy in `MPMissions` (already named by session id), session password and a port block of its own, `base_port + 100 × (n - 1)`, each checked free by `SES-03`. The memory of `ENV-02` counts a worker as the sum of its machines' working sets. A worker of a server and two clients takes three games' memory, so few machines hold two.
2. **`--each-setup --parallel <n>`** runs each singleplayer setup's selection over `n` workers, one setup after another as `RUN-07` does, and each dedicated setup on one session.
3. Leave both refused.

## Recommendation

Option 2 first, when a project with several singleplayer setups shows a full pass takes too long: it reuses `RUN-07` and `RUN-08` as they are. Option 1 only after a spike measures two dedicated sessions of a server and two clients on one machine, and a machine that holds them is in use.

## Acceptance criteria

- Option 2: `run --each-setup --parallel 3` over two singleplayer setups and one dedicated setup runs each singleplayer setup over three workers and the dedicated setup on one session, with a result file per setup, and leaves nothing running.
- Option 1: two dedicated sessions of a server and two clients run a selection together, every execution of a passing check passes, and no port of one session is used by the other.
