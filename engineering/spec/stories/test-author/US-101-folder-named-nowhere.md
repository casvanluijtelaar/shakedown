---
type: User Story
title: "A folder that neither file names"
description: "When neither project file names the folder of a mod, only the setups that load it are refused, and when neither names the game, every command that reads the project file is, each saying what to add to `shakedown.local.toml`."
status: draft
id: US-101
role: test-author
kind: error
requirements: [CFG-03, SES-03, NFR-US-01]
---

# US-101 A folder that neither file names

As a test author who has just cloned a project, I want to be told which folder to name and where, so that I set my machine up without reading the documentation first, and can run what does not need a mod I lack.

## Acceptance criteria

1. With a mod whose `path` neither file names, `session start` of a setup that loads it exits 4, naming the mod, the key `mods.<name>.path` and `shakedown.local.toml`, together with every other gap of the start; `session_start` returns `isError` with code `precondition-failed` and the same text.
2. In the same project, `list` works, and `session start` of a setup that does not load the mod ends `ready`.
3. With a `game` that neither file names, `session start`, `run` and `list` exit 3, naming `game` and `shakedown.local.toml`; the MCP tools return `isError` with code `config-error`.
4. After each refusal, no game process was started.

## Next to

- [US-099](US-099-one-project-file-many-machines.md) (feature): one project file on machines with other folders.
- [US-003](US-003-start-refused-missing-environment.md) (system fail): a start refused when Steam, the game or a mod is missing.
