---
type: User Story
title: "Hide the list to watch the situation, and show it again"
description: "A manual tester hides a hand over's list with one key combination to see the situation it covered, plays it with the list hidden, and shows the list again with the same combination, which the list names in both forms."
status: draft
id: US-111
role: manual-tester
kind: feature
requirements: [MAN-02, MAN-01]
---

# US-111 Hide the list to watch the situation, and show it again

As a manual tester, I want to hide the list of what to look for while I watch the situation, and bring it back when I need it, so that a long list does not cover the game I am asked to judge.

## Acceptance criteria

1. A check that hands over to `p1` with ten items of two lines each shows the list in full, and its title line names Ctrl+Shift+H as the combination that hides it. `shakedown run` names the combination after the items.
2. Ctrl+Shift+H pressed in `p1`'s game view hides the list: one line stays at the list's top centre, naming the ten items and Ctrl+Shift+H as the combination that shows them, and the screen below it is the game's. Pressed again, the list shows in full as before. Held down, the combination changes the form once.
3. With the list hidden, the person walks, looks around and uses the action menu as without a hand over, and no other key hides or shows the list.
4. `skd_fnc_handOverToggle` run on `p1` through `exec` returns `"hidden"` and hides the list, then `"open"` and shows it; on a client with no list it returns `"none"` and shows nothing.

## Next to

- [US-112](US-112-hidden-list-outlives-its-hand-over.md) (system fail): a hidden list or its key outlives the hand over.
