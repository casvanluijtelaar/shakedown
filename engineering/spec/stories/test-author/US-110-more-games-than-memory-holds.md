---
type: User Story
title: "More games asked for than the machine's memory holds"
description: "When a parallel run asks for more games than the machine's free memory holds, it starts only the games that fit and says how many, the memory of one game and the free memory, instead of paging the machine into invalid checks."
status: draft
id: US-110
role: test-author
kind: mistake
requirements: [ENV-02, RUN-08, HLT-01]
---

# US-110 More games asked for than the machine's memory holds

As a test author, I want a parallel run that asks for more games than my machine holds to run with the games that fit and tell me so, so that I learn my machine's number from the run instead of from a page of `invalid` checks.

## Acceptance criteria

1. On a machine whose free memory, once `w1` is `ready`, holds two more games of the setup at `w1`'s working set plus a quarter with 2 GB left free, `--parallel 8` starts `w1` to `w3` and no other, and the run's lines and the result file give three workers started of eight asked, the free memory, the working set of one game and that the machine holds no more.
2. When the free memory holds no game beside `w1`, the run runs on `w1` alone and says so, and exits as a run without `--parallel` would.
3. No execution of either run ends `invalid` / `unhealthy` for a frame rate under the health watch's floor.

## Next to

- [US-108](US-108-parallel-singleplayer-run.md) (feature): run a singleplayer suite over several games at once.
