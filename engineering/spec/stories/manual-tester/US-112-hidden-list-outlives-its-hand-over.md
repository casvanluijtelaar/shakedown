---
type: User Story
title: "A hidden list or its key outlives the hand over"
description: "When the session is taken back from a manual tester, whether the list was open or hidden, the list, its hidden line and its key go with it, so the combination reaches the game and the mods again and a later hand over shows its own list in full with one key."
status: draft
id: US-112
role: manual-tester
kind: system fail
requirements: [MAN-02, MAN-01, RST-01]
---

# US-112 A hidden list or its key outlives the hand over

As a manual tester, I want the list and its key to go when the session is taken back, however I left them, so that the next situation starts clean and the combination does not keep hiding a list that is no longer there.

## Acceptance criteria

1. After a hand over whose list was hidden, `shakedown reset` leaves no line of the list on `p1`'s screen, and `skd_fnc_handOverToggle` on `p1` returns `"none"`.
2. The same holds after a `shakedown reload` that restarts the mission, and after the next `shakedown run`'s reset before its first check.
3. After the session is taken back, Ctrl+Shift+H pressed in `p1`'s game view shows nothing and reaches the game and the mods as any key does.
4. Two hand overs in a row, the first hidden when the second run starts, leave the second list in full, and one press of Ctrl+Shift+H hides it.

## Next to

- [US-111](US-111-hide-the-list.md) (feature): hide the list to watch the situation, and show it again.
