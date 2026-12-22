---
type: Research
title: "Hiding the hand over's list to watch the game"
description: "Why a hand over's list of many or long items covers most of the client's screen, why a button to click cannot hide it while the person plays and a key combination on the mission display can, why that key is the addon's own handler and not a CBA keybind, which combinations the game's first users already bind, and spike SPK-27, which picked Ctrl+Shift+H on a Windows machine and measured what a held key sends."
status: draft
generated: { by: "claude-code/developer", at: 2026-12-20T17:17:06Z }
sources:
  - { id: show, resource: "addon/addons/main/functions/fn_handOverShow.sqf, fn_handOverClear.sqf and fn_reset.sqf at 8fd8eb2", read: 2026-12-20 }
  - { id: config, resource: "addon/addons/main/config.cpp at 8fd8eb2, CfgPatches requiredAddons", read: 2026-12-20 }
  - { id: r15, resource: "engineering/research/15-player-input.md, the facts on CBA's display handlers and on displayAddEventHandler (Wayback snapshot of 2025-04-19)", read: 2026-12-20 }
  - { id: r35, resource: "engineering/research/35-spikes-ace-and-keys.md, SPK-11", read: 2026-12-20 }
  - { id: search-ui, resource: "A web search of 2026-12-20 over community.bistudio.com (displayAddEventHandler, User Interface Event Handlers, Dialogs, GUI Tutorial) and feedback.bistudio.com; the wiki answers automated reads with a Cloudflare challenge, so only the search's summaries of those pages were read", read: 2026-12-20 }
  - { id: search-keys, resource: "A web search of 2026-12-20 for Arma 3's default bindings: fan-kept lists (defkey.com, tutorialtactic.com, wikiwiki.jp) that disagree with each other, and a Bohemia forum answer that the full list is the game's own Options, Controls", read: 2026-12-20 }
  - { id: cba-keybind, resource: "CBATeam/CBA_A3@c17fa01 (v3.20.0):addons/keybinding/fnc_addKeybind.sqf, the registry cba_keybinding_actions and the keybind form [DIK, [shift, ctrl, alt]]", read: 2026-12-20 }
  - { id: ace-keys, resource: "acemod/ACE3@5cac069 (v3.21.4): the default keybind of every CBA_fnc_addKeybind call under addons/, 48 files", read: 2026-12-20 }
  - { id: agh-keys, resource: "arma-grappling-hook@7732aa0:addons/climb/xeh_postinit.sqf, its three CBA keybinds", read: 2026-12-20 }
  - { id: releases, resource: "gh api repos/CBATeam/CBA_A3/releases/latest (v3.20.0, 2026-11-24) and repos/acemod/ACE3/releases/latest (v3.21.4, 2026-11-28)", read: 2026-12-20 }
  - { id: spike, resource: "SPK-27, run on 2026-12-22 with the owner at the keyboard: Arma 3 2.22.154089, Shakedown 0.2.1, CBA and ACE3 from the Steam Workshop, both fixture mods built with HEMTT without the fixture's extension; the bindings read through exec, and the probe's lines in each p1's RPT", read: 2026-12-22 }
  - { id: handover, resource: "docs/handing-over.md and engineering/spec/contract/check-api.md, section on handing over", read: 2026-12-20 }
---

# Hiding the hand over's list to watch the game

The owner reports that a hand over (`MAN-01`) whose items are many or long covers almost the whole screen of the client, so the situation the check built cannot be watched while the list is up. This note says why, which ways the game offers to get the list out of the way, and which one the framework should build.

## Why the list covers the screen

`skd_fnc_handOverShow` creates one `RscStructuredText` control on the mission display, display 46, in the column the default HUD leaves free at the top centre, at most 24 GUI grid units wide, and sets its height to the height of its text[^show]. Nothing caps that height: ten items of two or three lines each, at the width of 24 units, fill the column from the top of the safe zone down past the middle of the screen. The control stays until the reset's cleanups call `skd_fnc_handOverClear`[^show]. The person has no way to move it or take it away, since the contract offers none[^handover].

## How a person could take it away

### A button to click: not while playing

A control on display 46 is part of the HUD: the person can move and look around while it shows, and cannot interact with it, since the mission display shows no mouse cursor while the player plays. The mouse turns the player's head. A clickable control needs a dialog, which shows a cursor and takes the mouse and the keys from the player while it is open[^search-ui]. A "minimise" button would therefore need the person to open a dialog first, by a key, and then click, and while that dialog is open they cannot walk or look. A key does the same in one step with no dialog, so a button adds nothing.

### A key on the mission display: yes

A `KeyDown` handler added to display 46 with `displayAddEventHandler` sees every key pressed while the player plays, as `[display, DIK code, shift, ctrl, alt]`. Returning `true` from it keeps the engine from acting on that key; a `KeyUp` handler cannot do that. The display's handlers run from last to first added[^r15][^search-ui]. CBA's own keybinds are such handlers on display 46, which skip while the map is open[^r15]. So the addon can add one handler of its own when it shows the list, which acts on one combination only, toggles the list, and returns `true` for that combination and `false` for every other key, so every other key reaches the game and the mods as before. The reset's cleanups remove the handler with the list.

A search result says a `KeyDown` handler added this way stays after a mission restart, which Bohemia's tracker lists as possibly unintended[^search-ui]. The page itself could not be read, so the spike checked it: display 46 is a new display after a mission restart, and no handler of the earlier mission sees a key[^spike].

Holding a key repeats its `KeyDown`, about every second frame, and ends with one `KeyUp`[^spike], so the handler acts on a press only once until the key's `KeyUp`, or a held combination would show and hide the list on every repeat. A person often lets go of Ctrl or Shift an instant before H, and then the last repeats of H carry one modifier or none[^spike], which could be another key of the game or of a mod: the game's Last Help is on H and ACE3's peek at the medical info on Ctrl+H. So the repeats belong to the press until H's `KeyUp`, whatever modifiers they carry.

### A CBA keybind: not as the only path

`CBA_fnc_addKeybind` would let the person rebind the combination in the game's Configure Addons menu[^cba-keybind]. But the framework's addon requires only `A3_Functions_F`[^config], and the setups of a vanilla project load no CBA, so a CBA keybind alone would leave a hand over in those setups with no way to hide its list. Registering it with CBA when CBA is loaded, beside the addon's own handler, would be two paths to one key for a choice no one has asked for yet. The addon's own handler serves every setup.

### An action in the action menu: no

An `addAction` on the player, "Hide the list", would need no key, but it changes the scene the check built: the person's action menu is often what they are asked to look at, as in the example of `docs/handing-over.md`, "the action menu offers Open crate"[^handover]. An extra entry there spoils the look.

### Showing it for a while: not alone

A list that hides itself after some seconds needs a key to show it again, so it does not replace the key. It is left out until a person asks for it.

## Which combination

The combination must be one that neither the game, nor CBA, nor the mods the framework is used with bind, so that pressing it hides the list and does nothing else. Fan-kept lists of the game's default bindings disagree with each other, and the full list is the game's own Options, Controls[^search-keys], so the game's own bindings are read in the game by the spike below. What the mods bind is in their source:

- ACE3 3.21.4, the latest release[^releases], binds four combinations with Ctrl and Shift held together: Ctrl+Shift+T, Ctrl+Shift+K, Ctrl+Shift+Page Up and Ctrl+Shift+Page Down. Its other keys use one modifier or none, among them H and Ctrl+H[^ace-keys].
- arma-grappling-hook binds Ctrl+X and two keys that follow the player's own move forward and move back[^agh-keys].
- CBA matches a keybind's modifiers exactly[^r15], so Ctrl+H does not fire on Ctrl+Shift+H.

Ctrl+Shift+H is bound by none of them, takes both hands off no movement key, and its H stands for "hide" in the text the person reads. The DIK code is a key's place on the keyboard, not its letter (inference), so the list names the key with the game's own `keyName`, which follows the keyboard's layout.

The person also needs to find the combination when the list is hidden, so the hidden form keeps one line where the list stood, which names the combination and how many items wait under it.

## Spike SPK-27: the combination

What could not be settled away from the game was whether the game itself binds the combination and whether a display-46 handler sees it as this note says. Pass condition, on a Windows machine with Arma 3, in a singleplayer session with CBA, ACE3 and the fixtures and on a dedicated session's client, with the owner at the keyboard, since no key can be sent to the game from outside it (`SPK-11`)[^r35]:

1. No action of the game's own key preset, read in the game from every action of `CfgDefaultKeysPresets`' mappings with `actionKeysNamesArray`, and no keybind in CBA's registry `cba_keybinding_actions`[^cba-keybind], is bound to the combination.
2. With a `KeyDown` handler on display 46 that logs to the RPT, the owner presses the combination standing, walking and in a vehicle's seat: the handler sees it once per press with exactly Ctrl and Shift, and the game does nothing else the owner can see.
3. After a reload by mission restart, the same press reaches no handler of the earlier mission.

Candidates in order: Ctrl+Shift+H, then Ctrl+Shift+J, Ctrl+Shift+U, Ctrl+Shift+O; the first that passes is the combination. If none passes 1, the spike lists what binds each and the owner picks. If no combination passes 2, the list cannot be hidden by a key: `MAN-02` is dropped and the list stays as `MAN-01` shows it.

### Result

Ran on 2026-12-22 and passed with the first candidate, Ctrl+Shift+H[^spike]. The bindings and the presses, against the pass condition:

1. **Free of bindings.** In singleplayer and on the dedicated session's `p1` alike, of the 480 actions of all the presets' mappings, 386 are bound and none to a combination of three keys, and none of CBA's 134 keybinds is on Ctrl+Shift with H, J, U or O. H alone is the game's Last Help and ACE3's medical menu, and Ctrl+H is ACE3's peek at the medical info. The session's own profile was read, with the default keys; a person's own bindings were not.
2. **Seen once per press, and nothing else.** The handler returned `true` for the combination. In singleplayer it saw 21 presses with exactly Ctrl and Shift, 18 on foot standing or crouched, 2 while the player moved and 1 in a car's passenger seat; on the dedicated client it saw 7 short presses, 4 standing, 2 moving and 1 in the seat. Each was one `KeyDown` and one `KeyUp`. No action of the game on H was active in the second after any of them, while Ctrl+H, pressed twice by accident, made Last Help active. The owner saw nothing but the probe's own line and the stance and sprint that Ctrl and Shift give with W.
3. **No handler of the earlier mission.** In singleplayer, after a mission restart that kept the process (`P-08` level B, through a check with `@reset mission`), the press reached the new mission's handler only, once. On the dedicated session the mission restart ends the client's process and starts another, so nothing of the earlier mission is left; every press there was made after one.

A held combination, measured on the dedicated client: 65 `KeyDown` of H in 2.3 s and one `KeyUp` at the end. The last `KeyDown` came after Ctrl was let go, with Shift alone.

## What follows for the framework

- The addon's hand over adds one `KeyDown` handler to display 46 on the client it shows the list on, toggling the list between open and hidden for Ctrl+Shift+H and passing every other key through, with a `KeyUp` handler beside it that ends the press, and the reset removes both with the list.
- Open, the list's title names the combination that hides it. Hidden, one line at the list's top names the combination that shows it and the count of items.
- The same toggle is a function the client can run through `exec`, so a test that cannot press a key (`SPK-11`) still drives both forms, and an AI agent can hide the list before it looks at the screen.
- A mod under test that binds the combination itself is not caught: the press would hide the list and run the mod's key. That waits until a project meets it (`DEF-44`).

[^show]: fn_handOverShow.sqf, fn_handOverClear.sqf, fn_reset.sqf
[^config]: addon config.cpp
[^r15]: research 15-player-input.md
[^r35]: research 35-spikes-ace-and-keys.md
[^search-ui]: web search, Bohemia's pages on UI event handlers and dialogs
[^search-keys]: web search, Arma 3 default bindings
[^cba-keybind]: CBA_fnc_addKeybind source
[^ace-keys]: ACE3 keybinds
[^agh-keys]: arma-grappling-hook keybinds
[^releases]: CBA and ACE3 latest releases
[^spike]: SPK-27, run on 2026-12-22
[^handover]: docs/handing-over.md and the check API contract
