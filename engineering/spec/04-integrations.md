---
type: Specification
title: Integrations
description: How Shakedown works with Arma 3, CBA, ACE3, HEMTT, Steam, Windows and Claude Code - the versions it is specified against, the interfaces it uses and the configuration it generates.
status: stable
verified: [{ by: "human:casvanluijtelaar", at: 2026-11-05T09:26:08+01:00 }]
---

# Integrations

Each integration rule has an ID of the form `INT-<system>-nn`. Versions were looked up on 2026-11-04; the tech stack ([07-tech-stack.md](07-tech-stack.md)) lists them with their sources. A version is looked up again at every dependency change and never recalled.

## Arma 3

- **INT-AR-01** Shakedown targets Arma 3's current stable (main) branch: game update 2.22 (2026-08-11) with its hotfix (2026-08-26) and its mini-update (2026-09-30). It needs at least 2.18, for `toJSON` and `fromJSON`; it uses `ScriptError` (2.14), `EntityCreated` (2.10), `ExtensionCallback`, `systemTimeUTC` and `diag_stacktrace`. It uses nothing from the development or profiling branch (`freeExtension`, `diag_mergeConfigFile`, `diag_captureFrame`). Each machine reports its `productVersion` at `ready`, and the result file records it (`CR-01`, `CR-51`).

- **INT-AR-02** Every process is started with these options. `<mods>` is the setup's mod folders followed by the framework's addon, separated by `;`. `<profile>` is `<session folder>\machines\<machine>-<start number>` (`CR-01`, `CR-24`; gap H8):

  | Process | Executable | Options |
  |---|---|---|
  | Singleplayer `p1` | `arma3_x64.exe` | `-autotest=<profile>\autotest.cfg -profiles=<profile> -name=p1 -mod=<mods> -filePatching -debug -window -noPause -noPauseAudio -noSound -skipIntro -noSplash -world=empty` |
  | Dedicated `server` | `arma3server_x64.exe` | `-port=<base port> -config=<session folder>\server.cfg -profiles=<profile> -name=server -mod=<mods> -filePatching -debug -autoInit -pid=<profile>\server.pid` |
  | Headless client `hcN` | `arma3server_x64.exe` | `-client -connect=127.0.0.1 -port=<base port> -password=<session password> -profiles=<profile> -name=hcN -mod=<mods> -filePatching -debug` |
  | Game client `pN` | `arma3_x64.exe` | `-connect=127.0.0.1 -port=<base port> -password=<session password> -profiles=<profile> -name=pN -mod=<mods> -filePatching -debug -window -noPause -noPauseAudio -noSound -skipIntro -noSplash -world=empty` |

  A game client named by `--sound`, singleplayer's `p1` included, starts without `-noSound` (`MAN-03`).

  No run uses `-noLogs`, `-showScriptErrors` or a copied executable. Each game client's window title is set to its machine name once its extension connects, so a person can tell the windows apart.

- **INT-AR-03** The extension `shakedown_x64.dll` is built with `arma-rs`, sets `RVFeature_ContextNoDefaultCall` (it never needs the caller's Steam ID), and offers exactly these calls (`CR-10`; research `12-remote-execution.md`):

  | Call | Does | Returns |
  |---|---|---|
  | `"shakedown" callExtension ["fetch", [orderId, part]]` | Returns one part of a queued order's JSON, and forgets the order once its last part was fetched. | The part as text, prefixed with `1` when it is the last part or `0` when more follow; each part at most 10000 bytes, cut on a character boundary. The text is returned as it is, unquoted, so a part of JSON full of quotes still fits the 10240-byte result. |
  | `"shakedown" callExtension ["send", [json]]` | Queues a message for the runner. | `"ok"`, also while the connection is still being made (the message waits for it), or `"no-runner"` when the connection is down. |
  | `"shakedown" callExtension ["status", []]` | Reports the connection. | `["connected" or "connecting" or "refused", sessionId, machine]`. |
  | Callback `("shakedown", "order", orderId)` | Tells the agent an order is waiting. | - |

  The engine returns each call as `[result, returnCode, errorCode]`; a failed `fetch` has a nonzero return code and the result `unknown-order` or `unknown-part`. It does no work inside a call except queueing and returns within 1 ms. It retries a callback the engine refused, as `arma-rs` does. Its version string is the framework version. It holds no test logic, because it cannot be replaced while the game runs on the stable branch.

- **INT-AR-04** The runner generates the session mission `shakedown_<session id>.<world>` (`CR-01`, `CR-02`, `CR-03`):
  - `mission.sqm`: for each `pN`, the late clients of `MCH-01` included, a playable rifleman (`B_Soldier_F`, side WEST) in a group of its own, at `[spawn x + 10 × (N - 1), spawn y]` on the ground, direction 0; for each `hcN` a playable `HeadlessClient_F`; a marker `respawn_west` at the spawn point. `spawn` is a setup key, default `[100, 100]`.
  - `description.ext`: `skipLobby = 1`; `respawn = 3`; `respawnDelay = 0`; `respawnOnStart = -1`; `disabledAI = 1`; `allowFunctionsRecompile = 1`; `briefing = 0`; `debriefing = 0`; a `Header` with `gameType = "Coop"`, `minPlayers = 1`, `maxPlayers` = clients, late clients and headless clients; and `class CfgSettings { class CBA { class Caching { compile = 0; xeh = 0; functions = 0; }; }; };`, so CBA functions recompile at every mission start without an extra addon.
  - The mission holds no scripts: the in-game agent comes from the framework's addon (`postInit`).
  - Singleplayer: the mission goes under `p1`'s profile folder in `missions\`, and `autotest.cfg` lists it 100 times (`class TestMissions` with entries `m001` to `m100`), so ending the mission loads it again (a level-B mission restart in about 2 s). When the list runs out the game exits and the session goes `broken`.
  - Dedicated: the mission is copied to `<game>\MPMissions\` and named in `server.cfg`.

- **INT-AR-05** For a dedicated setup the runner writes `server.cfg` with (`CR-01`, `CR-61`; research `14-sessions.md`):
  `hostname = "shakedown <session id>"`; `password` and `serverCommandPassword`, each a random value of its own per session, never a part of the session token, since clients take the password on their command line; `loopback = 1`; `kickDuplicate = 0`; `BattlEye = 0`; `verifySignatures = 0`; `allowedFilePatching = 2`; `persistent = 1`; `kickTimeout[] = {{0, 0}, {1, 0}, {2, 0}, {3, 0}}`; `headlessClients[] = {"127.0.0.1"}`; `localClient[] = {"127.0.0.1"}`; `maxPlayers` = clients, late clients and headless clients; and `class Missions { class session { template = "shakedown_<session id>.<world>"; difficulty = "Regular"; }; };`.

- **INT-AR-06** The framework's addon `@shakedown` (its PBO and `shakedown_x64.dll`) is reached through a directory junction `<game>\@shakedown` to the installed `@shakedown` folder, because a dedicated server loads extensions only from inside its own folder tree. A singleplayer process loads `@shakedown` by its installed path, which works from outside the game folder (research `22-spikes-singleplayer-channel.md`); every process of a dedicated session loads it through the junction, so all load the same files. The start of a dedicated session creates the junction when it is missing, points it at the installed `@shakedown` when it is a junction to another folder, refuses the start when a folder of that name is not a junction, and leaves it in place; it is installation, not run state (`CR-01`).

- **INT-AR-07** An RPT line starts with the local time of day, `h:mm:ss`, and one space. It is a script error when, after that, it starts with `Error ` or contains `Error in expression`. The lines that follow it without a timestamp continue the code it quotes; the indented `Error position:` line and the indented `Error <message>` line, whose message is the text the `ScriptError` handler gets, and a `File <file>..., line <n>` line, which comes only for code from a file, belong to the same error and give its text, file and line (research `25-spikes-errors-and-logs.md`) (`CR-23`).

- **INT-AR-08** A machine's RPT, `.mdmp` and `.bidmp` files are written to its `-profiles` folder. A dedicated server started with `-pid` writes its process id to that file and removes it when it stops (`CR-24`, `CR-05`).

- **INT-AR-09** On a dedicated session the server's agent reads each user's client state with `getUserInfo`, finding the user whose profile name, its fourth element, is the machine's name; the client state is its seventh element, and a client is ready to play at state 10 (`BRIEFING READ`) (research `24-spikes-dedicated.md`). A joining client's `time` reads 0 for about 2.5 s, so no framework wait uses `time` for a ceiling (`CR-01`, `CR-20`).

## CBA

- **INT-CBA-01** Shakedown is specified against CBA_A3 3.19.0. The framework does not depend on CBA (`API-05`). When CBA is loaded it uses `CBA_fnc_getKeybind`, which is public, to press a keybind (`ACT-02`). In CBA 3.19 it returns `[mod, action, display name, down code, up code, [DIK, [shift, ctrl, alt]], hold, hold delay, bound keys]`, where the last element lists every key bound to it; the framework presses the first. To name the keybinds that exist when one is not found (`ACT-03`), it reads the variable names of CBA's namespace `cba_keybinding_actions`, one per keybind as `<mod>$<action>` in lower case, the only use of a CBA internal; a CBA version that changes it changes only that message (`CR-12`).
- **INT-CBA-02** The session mission turns CBA's function cache off through `CfgSettings` (`INT-AR-04`), so a CBA mod's `PREP` functions compile their files afresh at every mission start rather than from CBA's cache, and a mission restart or a new process after a game restart compiles the changed file (`RLD-02`) (`CR-03`; conflict C1).

## ACE3

- **INT-ACE-01** Shakedown is specified against ACE3 3.21.2. The framework does not depend on ACE (`CR-12`).
- **INT-ACE-02** When ACE medical is loaded (`isClass (configFile >> "CfgPatches" >> "ace_medical")`), the reset calls `[unit] call ace_medical_treatment_fnc_fullHealLocal` on the machine where the unit is local. That function is marked `Public: No` by ACE, so the framework names the ACE version it was checked against in its docs, and a reset that finds the function missing fails with the ACE version the machine loaded (`CR-02`).
- **INT-ACE-03** ACE interaction menu actions (`ACT-04`) are performed through ACE3 3.21.2's interaction internals, each marked `Public: No`: the class action trees `ace_interact_menu_ActNamespace` and `ace_interact_menu_ActSelfNamespace`, an object's own actions in its variables `ace_interact_menu_actions` and `ace_interact_menu_selfActions`, `ace_interact_menu_fnc_compileMenu` and `ace_interact_menu_fnc_compileMenuSelfAction`, the menu state `ace_interact_menu_openedMenuType`, `actionSelected`, `selectedAction` and `selectedTarget`, and `ace_interact_menu_fnc_keyUp`, which checks the action's condition and runs its statement (`SPK-21`, research `35-spikes-ace-and-keys.md`). An ACE that lacks one of them ends the check `fail` / `check-error` naming the ACE version the machine loaded and 3.21.2, the version the framework was checked against (gap H7, Q6).

## HEMTT

- **INT-HEM-01** Shakedown is specified against HEMTT 1.23.1. The framework has no HEMTT step of its own: a watched mod is loaded from a build of the developer's files, such as `hemtt build` output, and the project file names the mod's folder, its `source` and `prefix`, and the `rebuild` a reload runs while no game process holds the files it writes, such as `hemtt build` for a game restart or a copy of the changed files for a mission restart (`CR-03`; `RLD-06`). `hemtt dev` and `hemtt launch` link the game folder back to the developer's own files, which the game then holds, so the developer's editor cannot save them while a session runs (research `27-spikes-reload.md`).
- **INT-HEM-02** The framework's own addon is built with HEMTT, as a development tool of this repository (`07-tech-stack.md`).

## Steam

- **INT-STM-01** Every game process needs the Steam client running and logged in to an account that owns Arma 3; without Steam the game exits at once with code 53. The session start checks that a process `steam.exe` of the current user runs (`SES-03`), and that an account is logged in: the DWORD `ActiveUser` under `HKCU\Software\Valve\Steam\ActiveProcess`, which Steam sets to the logged-in account's number, is not 0 (`ENV-01`); the runner reads only whether it is 0 and keeps no copy of it (`LOG-02`). A value it cannot read counts as logged in, and the exit code 53 below then catches a missing login; a game exit with code 53 during a start is reported as "Steam is not running or not logged in" (`CR-01`).
- **INT-STM-02** Every game process of a session runs on the one Steam account, so they share one Steam ID. That is why `kickDuplicate = 0` and every `kickTimeout` is 0, and why machines are told apart by profile name (`CR-01`; research `10-prior-harness.md`).
- **INT-STM-03** Workshop mods update themselves. The framework records the version each machine loaded in the result file; it does not pin them (`CR-51`).
- **INT-STM-04** At every session start the runner reads the names of the logged-in Steam account, for redaction (`LOG-02`): the Steam folder from the value `SteamPath` under `HKCU\Software\Valve\Steam`, and from that folder's `config\loginusers.vdf` the `AccountName` and `PersonaName` of the entry whose `MostRecent` is `1`, or, in a file whose entries carry no `MostRecent`, as some Steam installs write it, of the entry with the newest `timestamp`. It keeps them in memory and writes them nowhere (`CR-24`; gap H8).

## Windows

- **INT-WIN-01** Shakedown runs on 64-bit Windows 10 or 11. Game processes are owned through a job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` and `JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION`, each started with `CREATE_SUSPENDED`, assigned, then resumed (`STP-01`) (`CR-05`).
- **INT-WIN-02** A client starts the runner outside its own job object, process tree and console (`SES-08`). It starts `shakedown runner` with `CREATE_BREAKAWAY_FROM_JOB` and `DETACHED_PROCESS` as a relay, marked by the variable `SHAKEDOWN_RUNNER_RELAY=1` in its environment, which starts the runner itself the same way and exits at once: the runner's parent has then ended, so no walk of the client's process tree reaches it. When the client's job forbids breakaway, the client starts the runner through WMI (`Win32_Process.Create`, with `DETACHED_PROCESS` and `CREATE_NEW_PROCESS_GROUP` in `Win32_ProcessStartup.CreateFlags`), which creates it as a child of the WMI service, outside every job and tree of the client, and with no console, since a console's control events would end it; the relay does the same when a job around the client's job forbids breakaway. Each start adds a line to `runner.log` naming the way it went, `breakaway` or `wmi`. Spike `SPK-06` found that Claude Code holds a stdio server in a job that allows breakaway and ends it by closing its input, and that a session started through it outlives it (research `26-spike-runner-detach.md`) (`CR-01`, `CR-05`).
- **INT-WIN-03** The runner's own files are `%LOCALAPPDATA%\Shakedown\runner.json` (port, token, process id and start time, readable by the current user only, in the form [contract/cli.md](contract/cli.md) gives), `%LOCALAPPDATA%\Shakedown\record.json` (`STP-03`) and `%LOCALAPPDATA%\Shakedown\runner.log` (`CR-05`, `CR-60`).
- **INT-WIN-04** No part of the framework sends input to the desktop, moves the mouse or takes the foreground (PRD section 7).

## Claude Code and MCP

- **INT-CC-01** The project's `.mcp.json` declares the server as `{"mcpServers": {"shakedown": {"command": "shakedown", "args": ["mcp"], "timeout": 70000}}}`. The owner approves it once per project. The 70 s timeout sits above the 60 s every tool call stays within (`AGT-03`) (`CR-53`).
- **INT-CC-02** Claude Code ends a stdio server's whole process tree on Windows when its session stops, by a job object or by ending each process (`SES-08`); the runner's detached start (`INT-WIN-02`) keeps the game session alive across either (`CR-01`; gap H6).
- **INT-CC-03** Claude Code cuts tool output at 25,000 tokens by default; tool results stay under 20,000 characters and point to files for the rest (`AGT-07`) (`CR-53`).
- **INT-MCP-01** The MCP server speaks protocol revision 2026-07-28 and negotiates the earlier, initialization-based revisions with clients that still use them, through the official Rust SDK `rmcp` (`CR-53`).
