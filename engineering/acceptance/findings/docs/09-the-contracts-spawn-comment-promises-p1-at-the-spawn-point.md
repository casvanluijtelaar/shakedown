---
type: Finding
id: m19-9
milestone: M19
title: The contract's spawn comment still says p1 starts at the spawn point, which the docs no longer promise on a dedicated session
description: "m19-6 was answered by docs/project-file.md and docs/scenes-resets-and-cleanups.md saying a dedicated session's clients can start in each other's places, but engineering/spec/contract/cli.md still says of spawn: where p1 starts; pN starts 10 m further east per N."
raised_by: test
for: writer
checks: []
stories: [US-008]
generated: { by: "claude-code/tester", at: 2026-12-08T20:18:45Z }
addressed:
  - { by: "claude-code/writer", at: 2026-12-08T20:20:12Z, note: "engineering/spec/contract/cli.md: the spawn comment adds that on a dedicated session the clients can start in each other's places, and the setups.<name>.spawn row says so with the join-order rule, the kept place at reset and that a check places a player it needs, as docs/project-file.md and docs/scenes-resets-and-cleanups.md do; DEF-37's acceptance criteria name the contract among the documents that drop the sentence." }
verified:
  - { by: "claude-code/tester", at: 2026-12-08T20:33:50Z }
---

# The contract's spawn comment still says p1 starts at the spawn point, which the docs no longer promise on a dedicated session

Found while verifying [m19-6](06-p1-does-not-always-start-at-the-spawn-point.md), whose answer this completes.

## What the spec promises

`engineering/spec/contract/cli.md`, the project file, `[setups.dedicated-2]`:

```toml
spawn = [100, 100]     # default [100, 100]: where p1 starts; pN starts 10 m further east per N
```

`docs/project-file.md`, `spawn`: "Where `p1` starts on the world; `pN` starts 10 m further east per N. On a dedicated session the clients can start in each other's places". `docs/scenes-resets-and-cleanups.md` says the same and adds that the reset keeps the place each client got. `DEF-37` keeps `INT-AR-04`'s positions as the target and is open.

## What the system does

A project with `[setups.ded]` `mode = "dedicated"`, `clients = 2`, `headless = 1`, default `spawn`. The first session started p1 at the spawn point; the next one swapped them, and the reset kept it:

```
> shakedown exec --machine clients --code "getPosASL player"
p1  done  [110,100,5.00144]  (0.003 s)
p2  done  [100,100,5.00144]  (0.003 s)
> shakedown reset
reset done in 0.446 s
> shakedown exec --machine clients --code "getPosASL player"
p1  done  [110,100,5.00144]  (0.008 s)
p2  done  [100,100,5.00144]  (0.008 s)
```

The build does what the docs say. The contract file, which the docs and the tester work from, still states the promise without the exception.

## What it costs

A test author or an agent reading the contract's project file expects `p1` at the spawn point on a dedicated session and writes a check that passes in one session and fails in the next. The comment needs the same exception as the docs, while `DEF-37` is open.

## The check that holds it

None: a document gap.
