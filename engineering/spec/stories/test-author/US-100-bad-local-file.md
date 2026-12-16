---
type: User Story
title: "A local file that sets what the project shares"
description: "A `shakedown.local.toml` with a key other than a machine's folders and port, a mod the project does not declare or a wrong value is refused, naming the file, the key and its line."
status: draft
id: US-100
role: test-author
kind: mistake
requirements: [CFG-03, CFG-01, NFR-US-01]
---

# US-100 A local file that sets what the project shares

As a test author, I want a mistake in my local file refused by name, so that I do not run other setups or mod versions than my colleagues, or wonder why my folder is not used.

## Acceptance criteria

1. A `shakedown.local.toml` with a `[setups.sp]` table or a `mods.<name>.version` makes `session start`, `run` and `list` exit 3, naming `shakedown.local.toml`, the key, its line and the keys the file takes; the MCP tools return `isError` with code `config-error`.
2. One that names a mod `shakedown.toml` does not declare is refused the same way, naming the mods it declares.
3. One with `base_port = 80` is refused the same way, naming the range.
4. After each refusal, no game process was started.

## Next to

- [US-099](US-099-one-project-file-many-machines.md) (feature): one project file on machines with other folders.
- [US-006](US-006-bad-project-file.md) (mistake): a malformed project file.
