---
type: Deferred
title: "The key that hides a hand over's list may be bound by the mod under test"
description: "MAN-02 hides and shows a hand over's list with Ctrl+Shift+H, which SPK-27 finds free in the game, CBA, ACE3 and arma-grappling-hook; a mod under test that binds the same combination runs its own key as the list hides, and nothing tells the person."
id: DEF-44
state: open
milestone: null
status: draft
---

# The key that hides a hand over's list may be bound by the mod under test

## Summary

`MAN-02` toggles a hand over's list with one fixed combination, Ctrl+Shift+H, which spike `SPK-27` checks against the game's own bindings, CBA, ACE3, the fixtures and arma-grappling-hook (research `42-hiding-the-hand-over-list.md`). Another mod may bind it.

## Current behaviour

The addon's `KeyDown` handler on display 46 acts on the combination and passes every other key through. A CBA keybind of another mod on the same combination is a handler of the same display, so it still runs: the press hides the list and runs the mod's key. The person sees the mod act and may judge the mod by it.

## The gap

Nothing warns the person or the test author that the combination is taken, and nothing lets them choose another.

## Options

1. **Warn at the hand over**: on the client, read CBA's keybind registry and the game's bindings for the combination, and when one is bound, name it in the list's title, in the RPT and in `shakedown run`'s output.
2. **A combination per project**: a key `handover_key` in `shakedown.toml` that names another combination, checked at the start like any key.
3. **A CBA keybind as well**, when CBA is loaded, so the person rebinds it in the game's Configure Addons menu.
4. Leave it: the person notices the double effect, and the test author changes the mod's key or the framework's in a finding.

## Recommendation

Option 4 until a project meets a clash, then option 1, which needs no setting and tells the person what happened. Option 2 follows only if a project cannot change its own key.

## Acceptance criteria

- Option 1: with a fixture keybind on Ctrl+Shift+H, a hand over to `p1` names that keybind as also bound to the combination, in the list's title and in `shakedown run`'s output; with no such keybind, nothing is named.
