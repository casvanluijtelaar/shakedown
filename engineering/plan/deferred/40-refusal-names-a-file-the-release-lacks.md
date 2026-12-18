---
type: Deferred
title: "A refusal of shakedown.toml points at a file the release does not ship"
description: "A shakedown.toml whose key has the wrong type or an unknown name is refused with a message that ends in \"Fix the key as contract/cli.md describes the project file\", a file of this repository that an installed release does not hold, and docs/project-file.md and docs/every-setup-and-repeats.md show the same text; no M20 story covers it, so it waits."
id: DEF-40
state: open
milestone: null
status: draft
---

# A refusal of shakedown.toml points at a file the release does not ship

## Summary

When the parser refuses `shakedown.toml`, for an unknown key or a value of the wrong type, the message ends with `Fix the key as contract/cli.md describes the project file.` `contract/cli.md` is `engineering/spec/contract/cli.md` of this repository. A test author who installed a release has `shakedown.exe`, `@shakedown\`, `LICENSE` and `THIRD-PARTY-LICENSES.txt` (`DST-01`), and no such file, and the path given is not even the repository's. The owner agreed on 2026-12-18 to defer it, since no story of M20 covers it.

## Current behaviour

- `crates/shakedown/src/config.rs` ends every parser refusal of `shakedown.toml` with that sentence. A refusal of `shakedown.local.toml` ends with the keys that file takes, which needs no other file.
- `docs/project-file.md` ("Mistakes", the unknown key `checks` and the `slow_step` given as a string) and `docs/every-setup-and-repeats.md` (the `slow_step` given as a string) show the message as printed, sentence and all.
- The rest of the message is right and enough to act on: the file, the line, the key and what the parser expected.

## The gap

The sentence sends a reader to a file they cannot open, which breaks `NFR-US-01`'s promise that a message says what to do. A user who looks for `contract/cli.md` finds nothing in the install folder and nothing at that path on GitHub.

## Options

1. **Name the user guide.** End the message with `Fix the key as docs/project-file.md describes the project file.`, the page a user of a release reads on GitHub, and change the three samples in `docs/`.
2. **Drop the sentence.** The file, line, key and expected type or keys already say what to fix, as the other refusals of `shakedown.toml` do.
3. **Leave it.**

## Recommendation

Option 1: it keeps a pointer to the one page that lists every key, and the page is in every user's reach. The change is one string in `config.rs` and three samples in `docs/`, with the unit tests that assert the text.

## Acceptance criteria

- No message of `shakedown`, and no page of `docs/`, names `contract/cli.md` or any other file that only the repository's `engineering/` folder holds.
- The refusals of an unknown key and of a value of the wrong type in `shakedown.toml` that `docs/project-file.md` and `docs/every-setup-and-repeats.md` show are the text the command prints.
- `python3 tools/okf_check.py` passes.
