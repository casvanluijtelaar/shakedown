---
type: Documentation
title: How the harness is built
description: The parts of the acceptance harness, how a check is named, phased and judged, and what the first round learned about driving the framework.
status: draft
---

# How the harness is built

The harness follows the last section of `engineering/spec/07-tech-stack.md`: the checks that need the game are SQF files written against the check API, and Python drives the `shakedown` command line, reads the result files and judges them. It shares no code with the framework and opens none of its source.

## Parts

| Part | Holds |
|---|---|
| `run.py` | Options, the generated project with its setups, one session per setup around its in-session checks, cleanup by process id, the report. |
| `harness/core.py` | The check registry (`@check(name, phase, needs, setup)`), the batch registry (`@batch(setup)`), the setups in the order their sessions run, and the shared state of a run: the session, every run and its result file. |
| `harness/driver.py` | Calls `shakedown` with a ceiling, reads `--json` output, lists and stops processes by id with `tasklist` and `taskkill`, reads `runner.json`. |
| `harness/schema.py` | A validator for the JSON Schema 2020-12 keywords `result.schema.json` uses. It refuses a schema with a keyword it does not know, so a new keyword in the contract shows up as a harness error. Written here instead of taking `jsonschema` as a dependency. |
| `harness/m00.py` | The checks of M0 and their batch. |
| `harness/m01.py` | The checks of M1 and their batches. |
| `harness/m02.py` | The checks of M2, their batches, and the `US-004` starts that fail. |
| `harness/m03.py` | The checks of M3 and their batch, the reading of the Steam identity at run time, and the RPT reading of `INT-AR-07` that the `end` checks of `US-030`, `US-064`, `DEF-09` and `NFR-RL-05` use. The `DEF-09` check leaves out an `Object ... not found` line naming a killed `p2`'s body, whose net id the checks that kill `p2` write to the server's RPT as `[acc] DEF-25 body <net id>` (`DEF-25`). |
| `harness/mcp.py` | An MCP client over stdio, as Claude Code is one: it starts the server the project's `.mcp.json` declares, with the install folder on `PATH`, speaks newline-delimited JSON-RPC to it, keeps every progress notification with its time, cancels a call, and judges a tool result (`structured`, `tool_error`). Written here instead of taking an MCP SDK as a dependency. |
| `run_mac.py` | The macOS half of M4: `US-046`'s third criterion with no game, through `harness/mcp.py`, which stops the server by its id with `taskkill` on Windows and by its process on macOS. |
| `harness/m04.py` | The checks of M4 and their batches: the tools offline, the refused and slow starts, and the CLI and tool answers of the `ded` and `sp` sessions. |
| `harness/m05.py` | The checks of M5: the four ways a host ends `shakedown mcp`, the five runner kills on a dedicated session, a stand-in runner of another version, the `ded` batch (a run from another console, `netstat`, `audit.jsonl`, connections without the right token, a suspended runner), the token search after the sessions, and the headless Claude Code check. |
| `harness/m06.py` | The checks of M6 and their batch in the `rld` session: a check edited and run again, a `@reset mission` check, reloads of a new file and `config.cpp`, a mission restart and a game restart that each lose `p2`, and the staged change of `@skd_fixture_cba` reloaded and put back. It writes the staged copy and the `rld` setup into the project and puts the installed fixture files back after the session (`FIX-03`). |
| `harness/m07.py` | The checks of M7 and their batch, once in the `rld7` session (a dedicated server with two clients) and once in the `rld7sp` session (singleplayer): a run during which a reload and a reset are asked, beside the same run with none, and the staged `fn_version.sqf` changed to `"2"` and reloaded, with a reset and a second reload asked during it, then the three checks tagged `m07-demo` run by their tag, and the change put back. It writes the staged copy of `@skd_fixture` and both setups into the project and puts the installed file back after each session (`FIX-03`). |
| `harness/m08.py` | The checks of M8: per repeat, with no session running, in projects of their own (`walk` with `dedicated-2`, `ceil` with `sp`), the full run, its Ctrl+C stop, the ceiling run, and `session stop` and `session_stop` with the ports and mission copies around them; and the `sp` batch, which stops three checks by Ctrl+C, Ctrl+Break, `run stop` and `run_stop` and runs the eight ceiling checks by command and by tool. |
| `harness/m09.py` | The checks of M9: per repeat, with no session running, in the project `m09` of its own (setups `ded`, a dedicated server with two clients, and `sp`, each loading `@skd_fixture` alone), four dedicated sessions that each lose `p2` (suspended by its id, crashed by `skdfx_fnc_crash` while a check waits on it, crashed just after an assertion failed, and ended with `taskkill /F`) and one singleplayer session (the three outcomes, the held clock, a cleanup that never ends, a reload of the broken session and a reset that fails). |
| `harness/m10.py` | The checks of M10: per repeat, with no session running, arma-grappling-hook's ported M00 checks copied into `m10port` with a `.mcp.json`, run by `run --setup` of `dedicated-cba`, `sp-cba` and `sp-cba-ace` while the game processes are listed every 2 s, then by the agent tools per setup with the edit loop of `NFR-PF-01` and, in `sp-cba`, a copy of `CTL-01-hold` changed to fail and looked into with `inspect`; m10-1's project `m10rel` with a mod path that climbs out of it; and the batches of m10-2, m10-3 and m10-5 in the `ded` and `cba` sessions. |
| `harness/m11.py` | The checks of M11: per repeat, with no session running, in the project `m11` of its own (setups `ded`, a dedicated server with two clients, a late client `p3` and a headless client, and `sp`, each loading `@skd_fixture` alone), one dedicated session that joins `p3` late while `status` is read four times a second in a thread of its own, runs the same join through `run_start`, makes `p2` leave and join again (letting the check go on with `exec` once `status` shows `p2` gone), leaves `p2` out of a check, suspends and then ends `p3`'s process by its id during its join, and makes the five wrong joins and leaves; one singleplayer session for the wrong leave there; and the `late` key refused in a project of its own. |
| `harness/m12.py` | The checks of M12: per repeat, with no session running, in the project `m12` of its own (its library in the default `tests\_lib\`; setups `ded`, a dedicated server with two clients loading CBA and both fixtures, and `sp`, singleplayer loading `@skd_fixture` alone), `list` and `list_checks`; one dedicated session that runs every check with no selection, edits `rope.sqf` and reloads, breaks it with `1 +` and reloads, and fixes it and reloads, running the library checks after each; one singleplayer session of the library checks; and one singleplayer session in the project `m12key`, whose `shakedown.toml` sets `lib = "helpers"`. |
| `harness/m13.py` | The checks of M13: per repeat, with no session running, in projects of their own: `m13each` (setups `sp`, `sp-cba` and `dedicated-2` in that order) runs `run --each-setup` and `run --each-setup --tag solo` while the game processes are listed every second, and `run_start` with `each_setup` through MCP, ending the game process of `sp-cba` by its id during its start; `m13miss`, whose `sp-cba` loads a mod folder that does not exist, runs `run --each-setup --json`; `m13rep` runs one `sp` session with the repeats of `US-076` by command and tool and the slow checks of `US-078` with the default `slow_step` and with `slow_step = 15`, one `ded` session with `p2` ended by its id in the third of five repeats, and `run --setup ded` with `p2` ended in the first of three; `m13bad` gives `list` and `run` a wrong `slow_step`. |
| `harness/m14.py` | The checks of M14: in the sessions of `m14` (a dedicated server with two clients) and `m14sp` (singleplayer), each loading CBA and both fixtures with `@skd_fixture_cba` staged, per repeat `ceil(10 / repeat)` reloads of a changed `fnc_version.sqf` at level `mission-restart`, each followed by `m14/US-081-version` expecting the new value, then the same with the file held by `skdfx_fnc_holdFile` on the server or `p1`, which falls back to `game-restart`. The release files are judged in the game folder. |
| `harness/m17.py` | The checks of M17: per repeat, with no session running, in the project `m17` of its own (setups `ded-ace`, a dedicated server with two clients, and `sp-ace`, singleplayer, each loading CBA, both fixtures and ACE3, and `sp-noace`, singleplayer without ACE), one `run --setup` per setup of the checks of `m17/` that name it. |
| `harness/m18.py` | The checks of M18: per repeat, with no session running, in the project `m18` of its own (setup `ded`, a dedicated server with two clients loading `@skd_fixture` alone), one session: `status --json`, `status` and the `status` tool, then a run of a 25 s check during which p2's process is suspended 480 ms of every 500 ms for 12 s by its id while `status --json` is read twice a second, and a check after it. |
| `harness/m19.py` | The checks of M19: the release zip, its `.sha256`, `LICENSE`, `THIRD-PARTY-LICENSES.txt` and the README offline; then, once, `install.ps1` as a file and by `irm \| iex`, the zip by hand, a reinstall, a corrupt and a cut-off zip, each in a clean shell with the user's registry `PATH` saved and put back, a `run --setup sp` after each route, and the US-098 refusal while a runner and `shakedown mcp` run from the install. |
| `harness/m20.py` | The checks of M20, each in projects of its own whose `shakedown.toml` and `shakedown.local.toml` name the game, CBA's folder and `base_port` in different ways: four sessions of `US-099`, the wrong local files of `US-100` against three commands and three tools, the folders neither file names of `US-101`, the file each gap names, the refusals the pages show compared as printed, and the quickstarts of `README.md` and `docs/quickstart.md` with their files and commands read out of the pages and their sample output compared with ids, numbers and paths masked. |
| `harness/m23.py` | The checks of M23: per repeat, with no session running, in the project `m23` of its own (setups `ded`, a dedicated server with two clients, and `sp`, each loading `@skd_fixture` alone, watched in a staged copy), one session per setup that hands over to `p1`, drives the list's two forms with `skd_fnc_handOverToggle` through `exec`, and takes the session back by `reset`, the next run, a second hand over and a `reload` at level `mission-restart`. It reads every control on the client's displays whose text is the list's, with its place, whether it is shown and its text's height: both forms exist while a hand over is up, so a form is on the screen only when its control is shown. |
| `harness/m24.py` | The checks of M24: per repeat, with no session running, in the project `m24` of its own (setups `ded`, a dedicated server with two clients and a late client, `hc`, the same with a headless client, which only refused requests name, and `sp`, each loading `@skd_fixture` alone, watched in a staged copy), the refused requests with no game, then sessions started with and without `--sound` by command and by tool, with a leave and join, a late join and a `reload` at level `game-restart`. A thread reads the game processes' command lines from `Win32_Process` while a session runs, so every start of a client is judged by its options, `-noSound` among them; it keeps only the options without a value, since the line holds the session's password. |
| `harness/console_signal.py` | Runs one `shakedown` command in a hidden console of its own and sends it Ctrl+C (to the console) or Ctrl+Break (to its process group) when the harness writes a go file. |
| `harness/win.py` | The Windows calls M5 needs, through `ctypes`: suspend and resume a process by id, its creation time and environment block, the process tree with command lines from `Win32_Process`, and a job object with kill-on-close, with or without breakaway. |
| `checks/` | The SQF checks: one folder per story, `m01/` for M1's requirements, `sel/` for the selection, `m06/` for M6's checks, `m07/` for M7's, `m08/` for M8's, `m10/` for the findings of M10, `agh/` for the M1, M2 and M3 demos against arma-grappling-hook. |
| `templates/` | SQF checks written into the project in numbered copies. |
| `walk/` | The three checks of M8's walk-away suite, copied into the `walk` project. |
| `m09/` | The SQF checks of M9, copied into the `m09` project. |
| `m10/` | The SQF check of m10-1, copied into the `m10rel` project. |
| `m11/` | The SQF checks of M11, copied into the `m11` project. |
| `m12/`, `m12key/` | The SQF checks and library files of M12, copied into the `m12` project's `tests\` and into the `m12key` project. |
| `m19/` | The README's quickstart check, copied into the `m19\proj` project. |
| `m17/`, `m18/` | The SQF checks of M17 and M18, copied into the `m17` and `m18` projects. |
| `m20/` | The SQF checks of M20, copied into the `m20...` projects. |
| `m23/` | The SQF checks of M23, copied into the `m23` project. |
| `m24/` | The SQF checks of M24, copied into the `m24` project. |
| `m13/each/`, `m13/rep/` | The SQF checks of M13, copied into the `m13each` and `m13miss` projects and into the `m13rep` and `m13bad` projects. |

## Checks

A check is a Python function with a name that starts with the story or requirement ID it proves. Its phase says when it runs:

- `offline`: once, before any game starts. Commands that need no runner, such as `list`.
- `start`: once, before the first session. It starts what it needs itself, such as a session start that must fail, and stops every game process it left by its id. A `start` check registered with `repeat=True`, those of M8, runs once per `--repeat`, after the other `start` checks, with `ctx.repeat_n` set.
- `session`: once per repeat, inside the session of its setup. The setups are `ded`, `rld`, `rld7`, `rld7sp`, `cba` and `sp`, in that order. Each check names the SQF checks it reads (`needs`). Per repeat each module's batch for that setup makes its runs: the union of what the selected checks need, in a fixed order that puts every broken check before the check that must pass after them, plus the runs a check needs on its own (the 20 checks of `NFR-RL-02`, the four selections of `RUN-01`, the four selections with a repeated id and one text run of `m01-3`, the demo run). Then every selected check is judged against those result files.
- `end`: once, after the last session stopped.
- `claude`: starts headless Claude Code sessions (`claude -p`), so a run leaves it out unless a `--check` value selects it; then it runs before the `start` checks. It is the first criterion of `US-007` under Claude Code itself.
- `nosteam`: needs no `steam` process running, so a run leaves it out unless a `--check` value selects it; then it runs before the `start` checks. It is the second criterion of `US-003`.

A failed assertion fails only its own check; the others are still judged. A harness error is reported as a failure of the check it happened in.

## What the first round learned

- A singleplayer session starts in about 40 s on the Windows machine where it ran and a run of eleven checks takes a tenth of a second, so the flake check costs one start.
- `run --json` gives `result_file` as an absolute path; the run folder is its parent.
- A header mistake is reported with no `machine` in its reason and no steps, which is how the checks see that the game was not touched.
- Stopping the runner by id leaves its `runner.json` behind; the next command starts a new runner over it. The harness therefore waits for the runner to exit by itself first.

## What the M1 round learned

- Two sessions, `cba` and `sp`, cost about 40 s each to start; everything inside them takes about 40 s more, most of it the two `US-039` timeouts and the 20 checks of `NFR-RL-02`.
- `run` given an id more than once executes it once per time (`m01-3`), so the demo's ten passes are one run of the demo and the second check, given ten times each, in turn.
- The reset leaves variables on units and in `missionNamespace`, as `docs/check-api.md` says. A check that counts something on the player's unit, such as the fixture's `skdfx_signalDown`, registers a cleanup that puts it back; the `NFR-RL-02` checks keep the start state they compare against in `acc_m01_base` for the same reason.
- arma-grappling-hook's placed hook needs a lip: the demo check finds a container's south lip by casting rays down from above, places `p1` 0.6 m inside it facing out, and calls `agh_fnc_placeHook` from there.

## What the M2 round learned

- A dedicated session of a server, two clients and a headless client is ready in 47 to 50 s; the 21 checks of `US-008` take about 45 s together, and `shakedown reset` after one of them answers in under a second.
- The headless client runs as `arma3server_x64.exe`, like the server. The harness counts both images as game processes.
- `skd_fnc_create` returns once the server has the object. A client receives it a moment later, and first at the place the server created it before moving it into position. A check that reads the object's position on a client, as the demos do to find the container's lip, waits until that client sees it in place, looking it up by net id each frame.
- arma-grappling-hook's server checks that the unit carries the placed hook, so the demos wait until the server sees the hook in `p1`'s backpack before placing it.
- arma-grappling-hook gives a respawned unit none of its actions again, in a dedicated session also without a reset. No check of the `ded` session kills `p1`, so its demos do not fail on the mod. The `US-009` check of the `ded` session kills `p2`.
- `skdfx_flag` survives the reset, as `fixture-mod.md` says, so the `US-025` and `US-026` checks set it at their start.
- `status` answers at once while a start runs in another command, and before the runner has the session it gives `session` `null`. The `US-004` checks poll it twice a second. Once a start fails, `status` gives `session` `null` again, before `session start` has returned.
- `session start` writes its output as it ends, and the output of a failed start passes the 4 KB a Windows pipe holds, as `docs/dedicated-sessions.md` says. A command the harness starts in the background has its stdout and stderr read by two threads while it runs; with pipes nobody reads, a start that failed at 31 s returned only when the harness stopped polling, at about 104 s.

## What the M3 round learned

- The checks that need the Steam ID or the Steam names read them at run time, as `INT-STM-04` says the runner does, from `loginusers.vdf` under the registry's `SteamPath`. A message of the harness names a hit only as "the Steam ID", "a Steam ID" or "the Steam name", never the value, so `harness.log` and `report.json` hold neither.
- A script error that only the RPT shows is made with `diag_log text`, one line per RPT line of the engine's error: the `Error in expression <...>` line, the indented `Error position:` and `Error <message>` lines, and the `File <file>..., line n` line, whose file the engine writes without a leading backslash.
- The checks whose story says the run exits 1 run alone, so the exit code is theirs; the others share one run.
- `NFR-RL-05` is judged after the sessions stop: each stopped session's RPTs are cut at the check markers, and every error inside a check execution is looked up in that execution's `errors`. Errors outside any execution are counted in `harness.log`; M3 keeps none of them (`ERR-05` is M4's).
- An M3-only run of the ten selections takes about three minutes: the `ded` start, about a minute of runs, and the `sp` start the `end` checks need.


## What the M4 round learned

- The tools are judged against their command line twins by masking only what is read at another moment: durations, clocks, `last_answer_at` and a machine's heartbeat. Everything else of the two answers must be equal.
- A tool result over 20,000 characters is `{"result_path": ...}`: the full `list_checks` of the generated project is one, so a check that compares it reads the file.
- A check that masks or trims an answer works on a copy: the `AGT-02` check validates every stored answer against its tool's `outputSchema` after the other checks are judged.
- A check execution goes on about 1.5 s after its outcome is decided, through the wait for script errors in flight, so "ends at once" is judged from `started_at` to `reason.at`, not by `duration_s`.
- `skdfx_flag` survives the reset, so the `US-023` wait waits for a value of its own execution, not for the flag to exist.
- `compile` of text that is not SQF gives code whose text is that text, with a script error on the lead machine; sent to another machine it does not compile there. That is how a check sends code that does not compile (`US-014`). The lead's error is the check's own and decides `script-error` when it lands first, which it did in three of four executions, so the check wraps the call in `skd_fnc_expectError`.
- A `slow` dedicated start on Altis with one client takes about 100 s, so `session_start` reliably answers `starting` at 50 s. The machine kept about 11 GB free before and after it.
- 100 `exec` calls through the tool take 17 ms per call at the 95th percentile to a singleplayer `p1` or a client, 43 ms to the dedicated server and the headless client.
- A run started through `run_start` has no command answer; the M4 batches add it to the suite's runs from its `run_result`, so the checks over every run (`SES-05`, `NFR-RL-05`) read its result file too.
- In a full run the singleplayer session has served the M0 and M1 checks, `RST-05`'s killed player among them, before the M4 batch. There the game raised `Undefined variable in expression: tsw_camtargetunit` on `p1` three times during the 55 s check of `US-050`, which the framework listed in that execution's errors and failed it `script-error`. The `US-050` checks judge when `run_status` answers, not that check's outcome.
- With no `steam` process, `session start` still brings up a runner, which refuses in 0.1 s and exits by itself about 60 s later. A check that refuses a start hands that runner to the suite as soon as the start answers, so the suite waits for it even when the check fails; a next run that starts while it lives refuses with exit 4.

## What the macOS round learned

- On macOS the `shakedown` binary alone serves `run_mac.py`: `cargo build --release -p shakedown`, as `docs/install.md` gives it, with Rust 1.99 or later and no HEMTT. `tools/install.py` stops at `hemtt build` there, before it assembles an install folder (`m04-2`). The same cargo build on Windows gives `target/release/shakedown.exe`, which answers `list`, `guide`, `version`, `status` and the MCP server's `status`, `list_checks` and `guide` with no runner; `run_mac.py` itself refuses to run off macOS, since it asserts macOS and no Steam.
- The guide is 4,837 characters on macOS and 4,885 on Windows, the same text with other line endings; the checks compare it with the documented text with whitespace folded.
- With no runner, `status`, `list_checks` and `guide` each answer in under 0.01 s, and the server exits 0 as soon as its stdin closes.

## What the M5 round learned

- A host that ends `shakedown mcp` by closing its stdin, by closing a kill-on-close job around it (breakaway allowed or not) or by ending each process of its tree leaves the runner and the game running. The harness makes the job itself: it starts the server suspended, assigns it, then resumes it. With breakaway forbidden, `runner.log` names the start `wmi`; otherwise the client and its relay name `breakaway`, also with the harness itself running under Claude Code.
- `taskkill /F` of the runner by its id, without `/T`, during a run on the `ded` session left no game process 0.6 to 0.9 s later, five times. The `run` command waiting on that run exits by itself. A start of `ded` after it takes 47 to 53 s, recovery included.
- `status` shows the run about 2 s after `shakedown run` starts, which is when the kill comes.
- The session token is read from `p1`'s environment block (its PEB), where `SEC-02` puts it, to pose as `p1` from the harness's own process; it is held only in memory. Every message names a token only as a token, never its value.
- The `exec` the harness sends to check that no intruder's code ran holds the marker's name itself, so the audit check looks for the intruder's assignment, not the name.
- A suspended runner makes each client call wait its 5 s; resumed, the session answers `ready` with the same start numbers at the next `status`.
- A script given to PowerShell with `-Command` receives no further arguments, so the `runner.json` ACL check writes the file's path into the script. A command that needs a runner, such as `exec` with no session, starts one with no game; the check reads the ACL while it runs.
- The full suite of every milestone with M5 takes 24 minutes.

## What the M6 round learned

- A `game-restart` reload of the `rld` session, a server, two clients and a headless client, took 46 to 48 s by `duration_s`; a `@reset mission` run about 50 s. One repeat of the M6 batch, with five game restarts and two mission restarts, takes about five minutes.
- `status` lists a machine's new process with its start number one higher as soon as it is launched, during a mission restart or a game restart, so the checks that lose `p2` poll `status` twice a second and end that process by its id the moment it shows; that came 10 to 19 s into the restart.
- A `shakedown reload` file path is relative to the current folder; the reload gives it back absolute but not normalised (`<project>\..\..\...`), so the checks compare paths after `normpath`.
- SQF strings escape a quote by doubling it, not with a backslash: a step name holding `\"` does not compile, and the check ends `fail` / `check-error`.
- Two session starts died on `Error 20 reading file` of a base-game PBO right after Steam had been restarted; the third started. The rule holds: start again before calling it a finding.

## What the M7 round learned

- A `game-restart` reload of `rld7`, a dedicated server with two clients loading `@skd_fixture` alone, took 44.0 to 45.1 s by `duration_s`; of `rld7sp`, singleplayer, 24.0 to 24.8 s. From the reload order to the outcome of the last of the three tagged checks took 50.2 to 51.3 s and 29.2 to 29.7 s.
- `status` gives the active run's `current_check` as soon as the check starts, and the session `reloading` at the first poll after `shakedown reload` starts, so a request made during either needs no timing beyond a poll twice a second. Every refusal answered at once.
- A check that must still be running when the harness asks for something waits for a value the server sets 15 s later with `skdfx_fnc_setFlagLater`, as the M4 waits do; the value is one of the execution, since `skdfx_flag` survives the reset.
- One M7 repeat, two runs, two game restarts and the refusals, takes about 2 min 20 s on `rld7` and 1 min 35 s on `rld7sp`.

## What the M8 round learned

- A process this harness starts may inherit the ignoring of Ctrl+C from the agent shell; `console_signal.py` turns Ctrl+C handling back on before it starts `shakedown run`, so the command gets the event as it would in a console a person opened.
- `run --setup dedicated-2` of three checks takes 73 to 82 s with its start and stop; stopped by Ctrl+C in its second check, about 50 s. A `session stop` of `dedicated-2` returns in 0.8 to 1.0 s with no process, port or mission copy left.
- While a `dedicated-2` session runs, `netstat -ano` shows UDP 2402 and 2404 held by the server and 2406 by a client; the port checks first see those, so an empty list after the stop means something.
- The eight ceiling checks stop 68.0 s after the first started, at the sixth check, every time: the cleanups run at the start of the next reset, so the fifth check's cleanup is running at the ceiling.
- The full suite of every milestone with M8 takes 43 minutes.

## What the M9 round learned

- Four `ded` sessions and one `sp` session per repeat, each started and stopped by its part, take about 6.5 minutes; a round of three about 20 minutes.
- A `ded` start, with `@skd_fixture` alone, was ready in 43.7 to 47.3 s; an `sp` start in 23.6 to 25.0 s.
- A process suspended with `NtSuspendProcess` was lost 9.5 to 10.2 s after the suspension by the result's `reason.at`, and its check ended about 12.5 s after it, the wait for errors in flight included. `inspect` of a machine suspended a moment before returned it `lost` in 9.2 to 10.1 s.
- `skdfx_fnc_crash` ends the process about 1.3 s after its fault. A fault 1 s into a check whose assertion fails at its 2 s ceiling lost `p2` 0.1 to 0.4 s after the assertion, inside the 1.5 s the execution goes on after its outcome; a fault 0.5 s in followed by an assertion that fails at once lost it after the execution had ended.
- A clock held with `skdfx_fnc_holdClock` is flagged from about 3.5 s after the hold begins, by `health.since`; a hold that begins 0.3 s after an assertion fails is therefore dated after the execution ended. The flag was first seen clear 5.1 to 5.6 s after the clock moved again.
- `inspect`, `exec`, `logs` and `errors` answered in under 0.1 s during a check.
- The full suite of every milestone with M9 takes 50 minutes.

## What the M10 round learned

- A round of three of the M10 parts takes about 50 minutes: per repeat the three `run --setup` of the ported suite (`dedicated-cba` 90 to 97 s, `sp-cba` 189 to 190 s, `sp-cba-ace` 121 to 124 s), the agent's three sessions with the edit loop and the diagnosis (about 8 minutes), a wait of about 60 s for the runner to exit, and m10-1's two runs (48 to 51 s and 28 s).
- The ported suite's `shakedown.toml` names the mod's build by a path relative to its folder; the copy in the work folder gets that path made absolute, so it runs the same builds, and adds the `.mcp.json` the ported project does not have.
- A ported check edited and run at once in a ready session reached its outcome 2.0 to 2.6 s after the edit, in singleplayer and on the dedicated session.
- On a dedicated session with two clients and a headless client, a crate waited for on each client right after `skd_fnc_create` was there in place within 0.1 s.
- The full suite of every milestone with M10 takes about 75 minutes.

## What the M19 round learned

- `tools/package.py --tag v<version>` builds the release zip in about 40 s on a warm build; `install.ps1` installs it from a local folder in 1 to 2 s, and refuses a damaged zip in 0.5 s.
- A new shell's `PATH` is the machine's entries from the registry, then the user's; the M19 part builds it so and leaves out every folder holding Rust, HEMTT or Python, since the user's `PATH` holds `.cargo\bin`, Python and HEMTT's winget folder.
- `install.ps1`'s refusal is a PowerShell error record, which PowerShell wraps at its host's width also when the output goes to a pipe, so a long command line runs over two lines; the check compares the text with spaces, line breaks and quotes left out.
- A `run --setup sp` from a fresh install, with no mod, takes 26 to 28 s, and its runner exits by itself 61 s after.
- The full suite of every milestone through M18 takes 1 h 31 min.
