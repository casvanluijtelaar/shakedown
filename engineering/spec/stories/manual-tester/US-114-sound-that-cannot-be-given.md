---
type: User Story
title: "Sound asked for where it cannot be given"
description: "A manual tester who asks for the sound of a machine that has none, or of a session that already runs, is refused at once with the game clients to choose from or the command to run first, instead of sitting down in front of a silent game."
status: draft
id: US-114
role: manual-tester
kind: mistake
requirements: [MAN-03, SES-02, RUN-08]
---

# US-114 Sound asked for where it cannot be given

As a manual tester, I want to be told at once when the sound I asked for cannot be given, so that I do not judge a silent game and take the silence for the mod's fault.

## Acceptance criteria

1. `--sound` naming `server`, a headless client or a machine the setup does not have is refused with exit code 3 before any game process starts, and the message names the setup's game clients, the late ones included.
2. `shakedown run --sound p1`, with or without `--setup`, while a session runs is refused with exit code 4, says that sound is chosen when a session starts, and names `shakedown session stop`. The running session is left as it was.
3. `shakedown run --sound p1` with `--each-setup` or `--parallel`, or with no `--setup` while no session runs, is refused with exit code 3, saying why.
4. The agent tools refuse the same requests with the same reasons: `bad-arguments` for criteria 1 and 3, `session-exists` for criterion 2.

## Next to

- [US-113](US-113-hear-the-situation.md) (feature): hear the situation through a chosen client.
