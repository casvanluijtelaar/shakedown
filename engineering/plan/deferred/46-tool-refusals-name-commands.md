---
type: Deferred
title: "The agent tools' refusals speak the command line's language"
description: "A refusal an AI agent gets from a tool is mostly the command line's own text, so it says --sound, --setup or `shakedown session stop` where the agent has the argument sound, the argument setup and the tool session_stop; it reaches every code that has to do with a session, a run or a setup, and the reasons in results, not only sound."
id: DEF-46
state: open
milestone: null
status: draft
---

# The agent tools' refusals speak the command line's language

## Summary

The command line and the MCP server share the code that refuses a request (`ops.rs`, `config.rs`, `runner/`), and its messages are written for the command line. `mcp/mod.rs` puts the code of `mcp-tools.md` in front and passes the text on as it is. An AI agent that called `run_start` with `sound` reads that `--sound` does not go with `--parallel`, and that it should run `shakedown session stop`; what it has is the arguments `sound` and `parallel` and the tool `session_stop`. The M24 report left it out for `sound`; it is as old as the tools and goes far beyond `sound`.

## Current behaviour

What a tool can answer in the command line's words, by code:

| Code | What the message names | Where |
|---|---|---|
| `bad-arguments` | `--sound`, `--setup <name>`, `--each-setup` and `--parallel`, for `sound` and for `parallel`; `--grep` for a wrong pattern of `logs` | `ops.rs`, `runner/parallel.rs`, `runner/run.rs` |
| `unknown-setup` | `Use one of those with --setup.` | `config.rs` |
| `unknown-check` | `shakedown list`, for a tag no check carries | `checks.rs` |
| `config-error` | `--project`, for a missing project file | `config.rs` |
| `no-session` | `shakedown session start --setup <name>`, from every tool that needs a session | `ops.rs` |
| `session-exists` | `shakedown session stop`, `shakedown run stop`, `--setup`, `--parallel`, `--each-setup`, `--sound` | `cli.rs`, `ops.rs`, `runner/session.rs`, `runner/parallel.rs` |
| `session-busy` | `shakedown run stop`, `shakedown status` | `runner/run.rs`, `runner/control.rs`, `runner/mod.rs`, `runner/reload.rs`, `runner/parallel.rs` |
| `session-broken` | `shakedown reload`, `shakedown session stop` | `runner/run.rs`, `runner/mod.rs` |

It is not only refusals. The reason of an `invalid` outcome and of a check that a broken library file fails, in `run_status`, `run_result` and the result file, names `shakedown reload` and `shakedown session stop` (`runner/run.rs`, `library.rs`), and `handed_over.stop` is `shakedown session stop`, which `mcp-tools.md` promises.

The tools' own words come only from the few refusals written in `mcp/mod.rs`: `repeat` out of range, `each_setup` with `setup`, a ceiling above 50, and `unknown-run`.

## The gap

`AGT-02` and `NFR-US-01` promise that a tool's error says what to do next. The next step is right, but in the words of another interface: `--project` is an option of how the server was started, which the agent cannot give at all, and an agent with a shell may run the command where it should call the tool. `mcp-tools.md` says that, while a parallel run runs, `session_start` is refused "naming the run and `run_stop`"; the message says `shakedown run stop`. An agent can mostly map one to the other, since the names are close and `docs/agent-tools.md` lists each tool beside its command. No case is known in which one went wrong for it.

## Options

1. **Each interface words its own next step.** The shared code returns what is wrong and which step comes next as data, such as "stop the session" or "leave `parallel` out", and the command line and the MCP server each write it in their own names. The runner answers both over the same protocol, so its refusals carry the step as data too.
2. **Translate in the MCP server.** `mcp/mod.rs` replaces the known options and commands by the names of the arguments and tools in every message, from one table. One place and little work, but it works on prose, and a new message can slip past it unless a test looks for `--` and `shakedown ` in what the tools return.
3. **Say it in the docs.** `guide` and `docs/agent-tools.md` say that a message may name a command and that the tool of the same name does the same.
4. **Leave it.**

## Recommendation

Option 2 with the test, for the refusals: it reaches all of them at once and leaves the command line and the runner's protocol alone. The reasons in results stay as they are, since the result file is read by people and agents alike.

## Acceptance criteria

- No `isError` text of a tool holds an option of the command line or a `shakedown` command; it names the tool or the argument that does the same. A missing project file names `shakedown.toml` and the folder the server looked in.
- The command line's messages are unchanged.
- A test without the game asks the tools for a refusal of each code that is reachable without one and fails on `--` or `shakedown ` followed by a command.
- `mcp-tools.md` and `docs/agent-tools.md` agree with the messages.
- `python3 tools/okf_check.py` passes.
