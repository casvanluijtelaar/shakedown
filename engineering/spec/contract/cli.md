---
type: Specification
title: Command line
description: The contract for the shakedown command line - the project file, every command with its options, its human and JSON output, and the exit codes.
status: stable
verified: [{ by: "human:casvanluijtelaar", at: 2026-11-05T09:26:08+01:00 }]
---

# Command line

One binary, `shakedown`, does everything. Every command except `list`, `guide`, `version` and `mcp` talks to the runner. `status` asks a runner that runs and starts none; every other command starts it when needed (`P-01`). The words used here are defined in [../00-overview.md](../00-overview.md).

## The project file: `shakedown.toml`

The project is the nearest folder, from the current folder upward, that holds `shakedown.toml`, or the folder given with `--project`. Relative paths in the file are relative to the project folder and may climb out of it with `..`; the runner resolves each path to one without `.` or `..` before it gives it to the game, which refuses a `-mod` folder whose path holds `..`. An unknown key, a missing required key or a value of the wrong type is refused with exit code 3, naming the key and its line (`CFG-01`).

```toml
game = 'C:\Program Files (x86)\Steam\steamapps\common\Arma 3'   # required, here or in shakedown.local.toml
tests = "tests"        # default "tests": the folder of the check files
lib = "tests/_lib"     # default "_lib" in the tests folder: the library folder of shared helpers (API-06)
base_port = 2402       # default 2402; the server uses it and the next four
slow_step = 10         # default 10 seconds: a step that takes longer is flagged slow (TIM-01)

[mods.cba]
path = 'C:\Program Files (x86)\Steam\steamapps\workshop\content\107410\450814997'
patch = "cba_main"     # optional: the CfgPatches class whose version the result records
version = "3.19.0.260808"  # optional, with patch: the exact versionStr every machine must load (ENV-01)

[mods.agh]
path = '.hemttout\build'   # the build the game loads, made from the developer's files
patch = "agh_main"
source = "addons"      # optional: makes the mod watched by reload; the folder holding its addon folders
prefix = 'z\agh\addons'  # required with source: the game path of that folder
rebuild = "hemtt build"  # optional: run by a game-restart reload while no game process runs

[setups.sp]
mode = "singleplayer"
mods = ["cba", "agh"]  # mod names, loaded in this order, before the framework's addon

[setups.dedicated-2]
mode = "dedicated"
clients = 2            # game clients, default 1; always 1 in singleplayer
headless = 0           # headless clients, default 0; always 0 in singleplayer
late = 1               # late game clients, which a check joins, default 0; always 0 in singleplayer (MCH-01)
mods = ["cba", "agh"]
world = "VR"           # default "VR"
spawn = [100, 100]     # default [100, 100]: where p1 starts; pN starts 10 m further east per N; on a dedicated session the clients can start in each other's places
start_timeout = 180    # default 180 seconds (SES-04)
```

| Key | Type | Required | Meaning |
|---|---|---|---|
| `game` | path | here or in `shakedown.local.toml` | The Arma 3 installation folder. |
| `tests` | path | no | The tests folder, which holds the check files. A file that has a `checks` key is refused as an unknown key, naming `tests` among the keys it expects. |
| `lib` | path | no | The library folder, whose `.sqf` files every machine compiles as shared helpers ([check-api.md](check-api.md#shared-helpers-the-library-folder), `API-06`). Default `_lib` in the tests folder. A folder that does not exist is an empty library. `list` and `run` take no file under it as a check. Read when a session starts and at each `reload`. |
| `base_port` | integer 1024-65530 | no | The server's game port. |
| `slow_step` | number above 0 | no | Seconds a step may take before it is flagged `slow` in the result file and the run's lines (`TIM-01`). An integer or a decimal; a string, `0` or a negative number is refused with exit code 3, naming `slow_step` and its line. |
| `mods.<name>.path` | path | here or in `shakedown.local.toml`, to start a setup that loads the mod | The mod's folder, as `-mod` takes it. |
| `mods.<name>.patch` | string | no | The `CfgPatches` class whose `versionStr` each machine reports. |
| `mods.<name>.version` | string | no | The `versionStr` of `patch` that every machine must load, compared as the exact string the machine reports, as the result file records it. A start in which any machine loaded another version, or does not load `patch`, ends `failed` before any check runs, naming the mod, the machine, the version found and the version wanted, and stops every process it started (`ENV-01`, `INT-STM-03`). The key without `patch` is refused with exit code 3, naming the key and its line. Without it any version is taken. |
| `mods.<name>.source` | path | no | The folder of the mod's addon sources that `reload` watches. |
| `mods.<name>.prefix` | string | with `source` | The game path of `source`. |
| `mods.<name>.rebuild` | string | no | A command line, run by `cmd /C` in the project folder by every `game-restart` reload after every game process has ended and before any starts, and by every `mission-restart` reload once no game process holds a changed file and before the mission restarts, that makes the build the game loads from the developer's files, such as `hemtt build`, or copies the changed files into it (`RLD-06`). At `mission-restart` the game still holds the PBOs and every other file it read, so a rebuild that writes them fails. Read fresh at each reload. Ceiling 120 s; a nonzero exit fails the reload. |
| `setups.<name>.mode` | `"singleplayer"` or `"dedicated"` | yes | |
| `setups.<name>.clients` | integer 1-8 | no | |
| `setups.<name>.headless` | integer 0-8 | no | |
| `setups.<name>.late` | integer 0-8 | no | Game clients the session does not start, named after the clients it does: `clients = 2` and `late = 1` give `p1`, `p2` and the late `p3`, which a check starts with `skd_fnc_join` ([check-api.md](check-api.md#joining-and-leaving), `MCH-01`). |
| `setups.<name>.mods` | array of mod names | yes | |
| `setups.<name>.world` | string | no | The world's class name in `CfgWorlds`. |
| `setups.<name>.spawn` | `[x, y]` | no | Where `p1` starts on the world; `pN` starts 10 m further east per N. On a dedicated session the clients can start in each other's places: a client takes the first free place in the order the clients joined, and the reset keeps the place each got. A check that needs a player at a given place puts it there. |
| `setups.<name>.start_timeout` | integer 30-1800 | no | |

A setup name and a mod name are letters, digits and `-`, starting with a letter.

### One machine's folders: `shakedown.local.toml`

A project shared by several contributors keeps what differs on each machine in `shakedown.local.toml`, beside `shakedown.toml` (`CFG-03`). The file is optional. Each contributor writes their own, and the project lists it in its `.gitignore`; the framework writes neither (`CFG-02`).

```toml
game = 'D:\SteamLibrary\steamapps\common\Arma 3'
base_port = 2502

[mods.cba]
path = 'D:\SteamLibrary\steamapps\workshop\content\107410\450814997'
```

- It takes the keys `game`, `base_port` and `mods.<name>.path`, each optional, with the types and ranges of the table above. Any other key, such as `setups`, `tests` or `mods.<name>.version`, is refused as an unknown key, naming the keys it expects.
- A key it sets takes the place of the same key of `shakedown.toml`. Every other key keeps the value of `shakedown.toml`, the other keys of the same mod included.
- `mods.<name>` names a mod that `shakedown.toml` declares. Another name is refused, naming the mods it declares.
- A relative path is relative to the project folder, as in `shakedown.toml`.
- It is read fresh by every command that reads `shakedown.toml`, and both files are checked in full, also where one value takes the place of another. A mistake in it is refused with exit code 3, naming `shakedown.local.toml`, the key and its line.
- A folder with a `shakedown.local.toml` and no `shakedown.toml` is not a project.

When neither file names `game`, every command that reads the project file is refused with exit code 3, naming `game` and `shakedown.local.toml` as the file to set it in. When neither file names the `path` of a mod, the start of a setup that loads the mod is refused with exit code 4, as one of the gaps of `SES-03`, naming the mod, its key `mods.<name>.path` and `shakedown.local.toml`; `list` and every setup that does not load the mod work. A refused start whose gap is a wrong `game`, `base_port` or `path` names the file the value came from; a taken `base_port` that neither file names is set in `shakedown.local.toml`.

## Common options

| Option | Meaning |
|---|---|
| `--project <dir>` | Use this project folder. |
| `--json` | Print one JSON document on stdout and nothing else: the structured content of the MCP tool named for the command below. Messages go to stderr. |

Without `--json`, output is short lines of text for a person; its wording is not part of the contract, its information is.

## Commands

| Command | Does | MCP twin |
|---|---|---|
| `shakedown status` | The runner, the session and its machines, the active run, the last reload (`INS-02`, `INS-04`). Under each machine that sent a heartbeat, a line gives its health: `health: <frame rate> frames a second, answers in <answer time> s, mission time <time> s, frame <frame>`, followed by `, flagged <measure> since <time>` while the health watch flags it (`HLT-01`, `HLT-02`); `--json` gives the same fields as the machine's `health`. A start that failed is shown, state `failed` with its reason, until the next `session start` or `session stop`. While a parallel run's workers run, it lists each worker with its session's id and state, the check it is running and its `p1` with that machine's health line, and gives no session (`RUN-08`). Works with no runner, and with a runner that does not answer. | `status` |
| `shakedown session start --setup <name> [--sound <machine>]...` | Starts a session and returns when it is `ready` or `failed` (`SES-01`). While a parallel run's workers run it is refused, exit 4, naming the run and `shakedown run stop` (`SES-02`). Before any game process starts it checks the environment (`SES-03`, `ENV-01`): the game's executables, Steam running and logged in, every mod folder of the setup, the framework's addon, the five game ports of a dedicated setup and 2 GB free on the drive of the project's `.shakedown` folder; it refuses with exit code 4, naming every gap it found in one message, not only the first. A start that fails, a version of `mods.<name>.version` included, exits 4 with its reason, which the session folder's `session.json` keeps (`SES-04`, `SES-10`). Every game client is silent, started with `-noSound`, except each one `--sound` names, which starts with its sound on and has it on at every later start of it in the session (`MAN-03`). `--sound` is given once per machine and takes a game client of the setup, a late one too, or singleplayer's `p1`; another machine is refused, exit 3, naming the setup's game clients. | `session_start` |
| `shakedown session stop` | Stops the session and returns when nothing of it runs (`SES-07`). On a failed start that `status` still shows, clears it and exits 0. | `session_stop` |
| `shakedown list [<id>...] [--tag <tag>]...` | Lists checks from the files, with no runner, each selected check once (`RUN-02`). | `list_checks` |
| `shakedown run [<id>...] [--tag <tag>]... [--setup <name> \| --each-setup] [--repeat <n>] [--parallel <n>] [--sound <machine>]...` | Runs the selection against the session and returns when the run ends, printing one line per check execution as it ends. An id given more than once runs that check once per time it is given, in the order given (`RUN-03`); the line of its second and later executions carries `#<repeat>` right after the check id, before the duration. The line of a check execution flagged `slow` says so after its duration and names each slow step with its duration (`TIM-01`). With `--setup` and no session, starts one and stops it after (`RUN-04`), unless a check handed the session over. A check that hands over to a manual tester (`MAN-01`) ends the run: after the summary the command prints the machine whose window to use, the items to look for, numbered, `Ctrl+Shift+H in <machine>'s window hides the list, and shows it again.` (`MAN-02`), the session's id and that it stays up, and `shakedown session stop` as the command that ends it; the checks after it are not run, and the exit code is that of the checks that ran. With `--setup` naming another setup than the running session's, refuses. `--repeat <n>`, 1 to 100, default 1, runs each selected check `n` times in a row, each its own execution with its own reset (`OUT-02`); with `n` above 1, after the run it prints a line per check with its summary outcome (`pass`, `fail`, `flaky`, `invalid` or `not-run`, `DM-09`) and the count of each outcome. `--each-setup`, with no session running, runs the selection once per setup a selected check names, in the order the project file declares the setups, each with its own session, run and result file, and prints a line per setup with its counts and result file (`RUN-07`); a hand over keeps that setup's session up and starts no further setup; with a session running it is refused, exit 4. With `--json` it prints the `run_result` of the whole command, with a `runs` entry per setup. `--parallel <n>`, 2 to 8, with `--setup` naming a singleplayer setup and no session running, runs the selection over up to `n` worker sessions of that setup at once, `w1` to `wn`, as one run with one result file (`RUN-08`): it starts `w1`, prints `w1`'s working set at `ready` and the machine's free physical memory, starts at once as many more workers as fit at that working set plus a quarter with 2 GB left free (`ENV-02`), and prints each worker it starts; when fewer fit than asked it prints the workers started of those asked, the free memory, the working set of one game and that the machine holds no more. Each execution goes to the next worker that is free, in the order of `RUN-03`, and its line ends with the worker that ran it, as `(6.7 s, w2)`. A worker whose start fails or whose session breaks takes no further execution and is stopped, with a line naming it and why; the other workers run the rest. Every worker is stopped at the run's end, Ctrl+C included. A check that calls `skd_fnc_handOver` ends `fail` / `check-error`. `--parallel` with a dedicated setup, with `--each-setup`, without `--setup` or with `n` out of 2 to 8 is refused, exit 3; with a session running, exit 4. `--sound <machine>`, given once per machine, with `--setup` and no session running, starts the run's session with that game client's sound on, as `session start` does (`MAN-03`); a hand over keeps it on. `--sound` naming a machine that is not a game client of the setup, with `--each-setup`, with `--parallel`, or without `--setup` when no session runs is refused, exit 3, saying why; otherwise, while a session runs, exit 4, whatever its setup and the clients it started with sound, saying that sound is chosen when a session starts and naming `shakedown session stop`. | `run_start`, then `run_status` and `run_result` |
| `shakedown run stop` | Stops the active run and returns once its result file is written, printing the run's status (`RUN-05`). With no run active, exit 4. `run` with the one word `stop` and no other option is always this command, never a check named `stop`; such a check runs with `--tag` or beside another id. | `run_stop` |
| `shakedown reset` | Resets the session (`RST-03`). Refused, exit 4, while a run, a reload or a reset is in progress, naming it; for a reload, its id and level; for a run, its id, its progress and `shakedown run stop` (`RLD-01`). | `reset` |
| `shakedown reload [<file>...]` | Reloads changed mod code (`RLD-01`). Files are paths under a watched `source`, the tests folder or the library folder, relative to the current folder; with none, the changed files are found, the library folder's among them. A changed check or library file is level `none`; every reload reads the library folder again and compiles it on every machine (`API-06`). A changed `.sqf` under a watched `source` that was there when the session was last ready is level `mission-restart`: every machine reads the release files (`RLD-07`), the runner checks that no game process holds a changed file, runs each setup mod's `rebuild` and restarts the mission; a file still held after two reads makes the reload `game-restart`, and that file's reason names the machine holding it. Any other file is level `game-restart`, which stops every game process, runs each setup mod's `rebuild` and starts them again. Prints the level applied, each file with its level and reason, the machines reached and the time. On a `broken` session it restarts the game. Refused, exit 4, while a run, a reload or a reset is in progress, naming it; for a reload, its id and level; for a run, its id, its progress and `shakedown run stop`. A reload that ended `failed` exits 4 naming the level, the machine and why. | `reload` |
| `shakedown exec --machine <m> (--code <sqf> \| --file <path>) [--args <json>] [--ceiling <s>]` | Runs SQF on a machine or a group and prints the value and any script errors it raised (`CTL-01`, `CTL-05`). `--ceiling` default 10, above 0, at most 600. | `exec` |
| `shakedown wait --machine <m> --condition <sqf> [--description <text>] [--args <json>] [--ceiling <s>]` | Waits for a condition on a machine (`OBS-01`). | `wait_until` |
| `shakedown expect --machine <m> --value <sqf> --op <op> --expected <json> [--args <json>] [--ceiling <s>]` | Tries an assertion live, as `skd_fnc_expectOn` would, without a check (`OBS-06`). | `expect` |
| `shakedown inspect --machine <m> [--near <netId>] [--radius <m>]` | A compact state summary of a machine (`INS-01`). `--radius` default 50. | `inspect` |
| `shakedown logs --machine <m> [--run <id>] [--check <id>] [--grep <regex>] [--last <n>]` | A machine's log lines, redacted (`LOG-03`). `--last` default 200. | `logs` |
| `shakedown errors [--machine <m>] [--run <id>] [--check <id>]` | Script errors caught in the session (`ERR-05`). | `errors` |

`exec`, `wait`, `expect`, `inspect`, `logs` and `errors` name a machine of the one session, so while a parallel run's workers run they are refused, exit 4, naming the run (`RUN-08`, `DEF-42`), and so are `session stop`, `reset`, `reload` and a second `run`; a worker's logs and script errors are in the run's result file, and `shakedown run stop` stops the run with every worker.
| `shakedown guide` | How to use Shakedown and write a check, in short (`AGT-06`). | `guide` |
| `shakedown version` | The framework version. | - |
| `shakedown mcp` | Runs the MCP server on stdio (`AGT-01`). | - |
| `shakedown runner` | Runs the runner. Started by the other commands; not for direct use. | - |

The command line has no ceiling of 60 s per call; `run`, `session start`, `reload` and `exec` wait up to their own ceilings. A run started by `shakedown run` is stopped when the command receives a Ctrl+C or a Ctrl+Break console event, as `run stop` does (`RUN-05`), from the moment the command starts, also while the session it starts is starting; the command then prints the run's lines and summary, stops a session it started, and exits by the outcomes. A further Ctrl+C or Ctrl+Break is taken as the same stop. A program that drives the command line sends Ctrl+Break to the command's process group.

## The runner's file and connection

The command line and the MCP server reach the runner through these; a test of `SEC-01` and `SEC-03` reaches it the same way.

- `%LOCALAPPDATA%\Shakedown\runner.json` is `{"port": integer, "token": string, "pid": integer, "started_at": Time}`, readable by the current user only (`INT-WIN-03`). `started_at` is the start time of the process `pid`; a client takes the file to name a live runner only while a process with that id runs that started in the same second, and otherwise deletes it and starts a runner (`P-01`). `pid` is also in `status` as `runner_pid`.
- Tokens have the form of `SEC-06`: the runner token `skd_r_` and a session token `skd_s_`, each followed by 64 lowercase hexadecimal digits.
- The runner listens on `127.0.0.1:<port>`. Each message is one UTF-8 JSON object on one line. The first message on a connection is a hello: `{"hello": "client", "version": string, "token": runner token}` from a client, or `{"hello": "extension", "session": session id, "machine": machine name, "token": session token}` from a game process's extension.
- The runner answers a client's hello with `{"hello": "runner", "version": string}`. A client that gets no answer within 5 s, or an answer with another version than its own, starts no other runner and refuses the request with exit code 4, naming the runner's process id and, if it answered, its version, and saying that ending that process ends its session with it; `status` reports the runner `unreachable` instead and exits 0 (`P-01`).
- A connection whose first message is not a hello, whose token is wrong, or, for an extension, whose other end is not the process the runner started for that machine of that session (`SEC-03`), is closed without a reply, runs no code, and adds one line to `%LOCALAPPDATA%\Shakedown\runner.log`: `refused <client or extension> connection from pid <pid>: <not-hello, bad-token or unknown-process>`.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Done. For `run`: every executed check passed. `run --each-setup` exits with the highest code of its setups' runs. |
| `1` | `run`: at least one check `fail`. |
| `2` | `run`: no check `fail`, and at least one `invalid`, the run was stopped (`RUN-05`, `RUN-06`), or a check was not run because its session failed to start or broke, a parallel run's every worker included (`RUN-07`, `OUT-02`, `RUN-08`). |
| `3` | The request is wrong: an unknown command, option, check, machine or setup, a malformed project file, SQF that does not compile. The message says what to fix. |
| `4` | The request is right but cannot be done now: no session, a session already running, a precondition of `SES-03` failed, a session start that ended `failed`, a reload that ended `failed`, the session is `broken` or busy with a run, a reload or a reset, the runner refused, the runner does not answer or runs another version. The message says what to do. |
| `5` | The framework itself failed. The message gives the path of `runner.log`. |

`exec`, `wait` and `expect` exit 0 when they got an answer, whatever the answer: `wait` that ended at its ceiling and `expect` that did not hold report it in their output, with exit code 0.
