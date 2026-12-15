---
type: User Story
title: "One project file on machines with other folders"
description: "Contributors whose game and mods lie in different folders share one `shakedown.toml`, and each names their own folders in a `shakedown.local.toml` that stays out of git."
status: draft
id: US-099
role: test-author
kind: feature
requirements: [CFG-03, CFG-01]
---

# US-099 One project file on machines with other folders

As a test author, I want to name my own machine's folders beside the shared project file, so that I run the project's checks without editing a file my colleagues also use.

## Acceptance criteria

1. With a `shakedown.toml` that names no `game` and no `path` for a mod, and a `shakedown.local.toml` that names both, `session start` of a setup that loads the mod ends `ready`, and the result file of a run records the mod's version.
2. With a `game` and a mod `path` in `shakedown.toml` that do not exist on the machine, and the right ones in `shakedown.local.toml`, the same start ends `ready`.
3. With `base_port` in both files, a dedicated session's server uses the port of `shakedown.local.toml`, and every key the local file does not set keeps its value from `shakedown.toml`.
4. Without a `shakedown.local.toml`, a `shakedown.toml` that names every folder works alone.

## Next to

- [US-100](US-100-bad-local-file.md) (mistake): the local file holds a key or a mod it cannot set.
- [US-101](US-101-folder-named-nowhere.md) (error): neither file names a folder.
