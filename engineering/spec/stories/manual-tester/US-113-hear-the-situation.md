---
type: User Story
title: "Hear the situation through a chosen client"
description: "A manual tester starts a session with the sound of one game client on, hears the situation as that client's player hears it with every other client silent, and keeps that sound when the client rejoins or the game restarts."
status: draft
id: US-113
role: manual-tester
kind: feature
requirements: [MAN-03, MAN-01, MCH-01]
---

# US-113 Hear the situation through a chosen client

As a manual tester, I want to hear the game through the client I judge, so that I can tell whether a sound plays, how it carries and where it fades out.

## Acceptance criteria

1. `shakedown run --setup <a dedicated setup with two clients> --sound p2 <check>`, with a check that hands over to `p2`, leaves the session up with `p2`'s game heard and `p1`'s silent, also while `p2`'s window does not have the focus.
2. `shakedown session start --setup <name>` takes `--sound` the same way, once per machine for more than one, and so do the agent tools `session_start` and `run_start`. In singleplayer `--sound p1` turns the game's sound on.
3. Without `--sound` every game client is silent.
4. A client started with its sound on has it on again after it leaves and rejoins and after a `shakedown reload` that restarts the game, a late client named by `--sound` has it on when it joins, and a client that was not named stays silent.

## Next to

- [US-114](US-114-sound-that-cannot-be-given.md) (mistake): sound asked for where it cannot be given.
