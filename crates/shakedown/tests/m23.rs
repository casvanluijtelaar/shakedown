//! M23's tests: the manual tester hides a hand over's list and shows it again (`US-111`,
//! `MAN-02`), and nothing of the list outlives the hand over, open or hidden (`US-112`,
//! `RST-01`). They drive the installed `shakedown` and the game, so they run only on a Windows
//! machine with Arma 3, by hand, with no runner running:
//!
//!     python tools/install.py
//!     cargo test -p shakedown --test m23 -- --ignored --nocapture --test-threads=1
//!
//! No key can be sent to the game from outside it (`SPK-11`), so the tests change the list with
//! `skd_fnc_handOverToggle`, and give the key's handler, `skd_fnc_handOverKey`, the events that
//! `SPK-27` recorded. The keys themselves are the owner's to press, in the demo.
//!
//! Every process a test starts is ended: the session by `session stop`, and any process of it left
//! after that by its id.

#![cfg(windows)]

mod support;

use std::path::{Path, PathBuf};
use std::process::Command;

use serde_json::{Value, json};
use support::repo;

/// The fixture's reload target under its `addons` folder (`FIX-03`).
const TARGET: &str = r"main\functions\fn_version.sqf";

fn install() -> PathBuf {
    repo().join("target").join("shakedown")
}

fn exe() -> PathBuf {
    let exe = install().join("shakedown.exe");
    assert!(exe.is_file(), "run `python tools/install.py` first");
    exe
}

fn cmd(dir: &Path, args: &[&str]) -> (i32, Value, String) {
    support::run_json(&exe(), dir, &[], args)
}

/// A project with the e2e project's file and setups, the demo's hand over in the setup `setup`, a
/// check `after`, and the fixture's reload target watched in a staged copy, which a rebuild copies
/// into the installed one.
fn project(setup: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("skd-m23-{setup}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(dir.join("tests")).unwrap();
    let stage = dir.join("stage");
    let installed = install().join(r"fixtures\skdfx\addons");
    std::fs::create_dir_all(stage.join(r"main\functions")).unwrap();
    std::fs::copy(installed.join(TARGET), stage.join(TARGET)).unwrap();
    let e2e = repo().join("e2e");
    let source = r"source = '..\target\shakedown\fixtures\skdfx\addons'";
    let toml = std::fs::read_to_string(e2e.join("shakedown.toml")).unwrap();
    assert!(toml.contains(source), "the e2e project watches the fixture");
    let toml = toml
        .replace(
            source,
            &format!(
                "source = '{}'\nrebuild = 'copy /y \"{}\" \"{}\"'",
                stage.display(),
                stage.join(TARGET).display(),
                installed.join(TARGET).display()
            ),
        )
        .replace(r"'..\target", &format!("'{}", repo().join("target").display()));
    std::fs::write(dir.join("shakedown.toml"), toml).unwrap();
    support::local_folders(&dir);
    let check = std::fs::read_to_string(e2e.join(r"tests\handover\US-111-long-list.sqf")).unwrap();
    assert!(check.contains("// @setups dedicated"));
    let check = check.replace("// @setups dedicated", &format!("// @setups {setup}"));
    std::fs::write(dir.join(r"tests\long-list.sqf"), check).unwrap();
    std::fs::write(
        dir.join(r"tests\after.sqf"),
        "// @check US-112 A check after the hand over\n[1, \"==\", 1, \"one\"] call skd_fnc_expect;\n",
    )
    .unwrap();
    dir
}

/// The session of a project, stopped when dropped, also when the test panics; any process of it
/// left after the stop is ended by its id.
struct Session(PathBuf);

impl Drop for Session {
    fn drop(&mut self) {
        let (_, s, _) = cmd(&self.0, &["status"]);
        let pids: Vec<u64> = s["session"]["machines"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|m| m["pid"].as_u64())
            .collect();
        let (code, _, _) = cmd(&self.0, &["session", "stop"]);
        if code != 0 {
            for pid in pids {
                let _ = Command::new("taskkill").args(["/PID", &pid.to_string(), "/F"]).output();
            }
        }
    }
}

/// The installed reload target, put back when dropped. Made before the session, so it is put back
/// after the session has stopped.
struct Installed(PathBuf, Vec<u8>);

impl Installed {
    fn new() -> Installed {
        let path = install().join(r"fixtures\skdfx\addons").join(TARGET);
        let bytes = std::fs::read(&path).unwrap();
        Installed(path, bytes)
    }
}

impl Drop for Installed {
    fn drop(&mut self) {
        let _ = std::fs::write(&self.0, &self.1);
    }
}

fn exec(dir: &Path, machine: &str, code: &str) -> Value {
    let (exit, r, err) = cmd(dir, &["exec", "--machine", machine, "--code", code]);
    assert_eq!(exit, 0, "{r} {err}");
    assert_eq!(r["errors"], json!([]), "{code}");
    r["results"][machine]["value"].clone()
}

fn toggle(dir: &Path, machine: &str) -> Value {
    exec(dir, machine, "[] call skd_fnc_handOverToggle")
}

/// What p1 shows: [the whole list shows, the one line shows, the key's handlers are on display 46].
fn screen(dir: &Path) -> Value {
    exec(
        dir,
        "p1",
        "[ctrlShown (uiNamespace getVariable ['skd_handOver', controlNull]), \
          ctrlShown (uiNamespace getVariable ['skd_handOverLine', controlNull]), \
          !isNull ((uiNamespace getVariable ['skd_handOverKeys', [displayNull]]) select 0)]",
    )
}

/// Runs the hand over against the running session and returns what the command printed.
fn hand_over(dir: &Path) -> String {
    let (code, out, err) = support::run(&exe(), dir, &[], &["run", "long-list"]);
    assert_eq!(code, 0, "{out} {err}");
    assert_eq!(
        screen(dir),
        json!([true, false, true]),
        "a hand over opens in full with its key"
    );
    out
}

/// Nothing of a hand over is left on p1, and the combination is no longer the list's.
fn nothing_left(dir: &Path, after: &str) {
    assert_eq!(screen(dir), json!([false, false, false]), "US-112: after {after}");
    assert_eq!(toggle(dir, "p1"), "none", "US-112: after {after}");
}

/// `US-111` 1 to 4 and `US-112` 1, 2 and 4, in singleplayer, where the game's process outlives a
/// mission restart:
///
/// - The list opens in full with its title naming the keys, each of its ten items on two lines;
///   the command names the keys after the items.
/// - `skd_fnc_handOverToggle` hides it to one line that names the ten items and the keys, and
///   shows it again.
/// - The key's handler acts once on a press held through its repeats, keeps the repeats that come
///   after Ctrl or Shift is let go, and passes every other key and H with other modifiers on.
/// - Hidden, nothing of it is left after `reset`, after the next run's reset and after a reload by
///   mission restart; a second hand over shows its own list in full and one press hides it.
#[test]
#[ignore = "starts a singleplayer session of Arma 3"]
fn us_111_us_112_man_02_rst_01_the_list_hides_and_nothing_outlives_the_hand_over() {
    let installed = Installed::new();
    let dir = project("sp-fixture");
    let session = Session(dir.clone());
    let (code, s, err) = cmd(&dir, &["session", "start", "--setup", "sp-fixture"]);
    assert_eq!(code, 0, "{s} {err}");
    assert_eq!(toggle(&dir, "p1"), "none", "US-111 4: no hand over yet");

    let out = hand_over(&dir);
    let last = out.find("  10. ").expect("ten items");
    let keys = out
        .find("Ctrl+Shift+H in p1's window hides the list")
        .expect("US-111 1");
    assert!(last < keys, "US-111 1: the keys come after the items\n{out}");
    let texts = exec(
        &dir,
        "p1",
        "private _a = uiNamespace getVariable 'skd_handOver'; private _b = uiNamespace getVariable 'skd_handOverLine'; \
         [ctrlText _a, ctrlText _b, ctrlTextHeight _a / ctrlTextHeight _b, ctrlPosition _a select [0, 3], ctrlPosition _b select [0, 3]]",
    );
    let full = texts[0].as_str().unwrap();
    assert!(
        full.starts_with("Shakedown: look for  Ctrl+Shift+H hides the list"),
        "US-111 1: {full}"
    );
    assert_eq!(
        texts[1], "Shakedown: look for  10 items, Ctrl+Shift+H shows them",
        "US-111 2"
    );
    // The title is 1.15 of a line high and is all of the hidden form; twenty lines follow it.
    let lines = texts[2].as_f64().unwrap() * 1.15 - 1.15;
    assert!((lines - 20.0).abs() < 0.2, "US-111 1: {lines} lines of items");
    assert_eq!(texts[3], texts[4], "US-111 2: the line stands at the list's top");

    assert_eq!(toggle(&dir, "p1"), "hidden", "US-111 4");
    assert_eq!(screen(&dir), json!([false, true, true]), "US-111 2");
    assert_eq!(toggle(&dir, "p1"), "open", "US-111 4");
    assert_eq!(screen(&dir), json!([true, false, true]), "US-111 2");

    // The key's handler: [down, key, shift, ctrl, alt], with the list's form after each group.
    let key = exec(
        &dir,
        "p1",
        "private _form = { ['hidden', 'open'] select ctrlShown (uiNamespace getVariable 'skd_handOver') }; \
         private _press = { _this apply { _x call skd_fnc_handOverKey } }; \
         private _h = 35; \
         [[[true, _h, true, true, false], [true, _h, true, true, false], [true, _h, true, false, false], [true, _h, false, false, false], [false, _h, false, false, false]] call _press, call _form, \
          [[true, _h, false, false, false], [true, _h, false, true, false], [true, _h, true, false, false], [true, _h, true, true, true], [true, 17, true, true, false], [false, 17, true, true, false]] call _press, call _form, \
          [[true, _h, true, true, false], [false, _h, true, true, false]] call _press, call _form]",
    );
    assert_eq!(
        key,
        json!([
            [true, true, true, true, false],
            "hidden",
            [false, false, false, false, false, false],
            "hidden",
            [true, false],
            "open"
        ]),
        "US-111 2 and 3"
    );

    // US-112 1: hidden, then `reset`.
    assert_eq!(toggle(&dir, "p1"), "hidden");
    let (code, r, err) = cmd(&dir, &["reset"]);
    assert_eq!(code, 0, "{r} {err}");
    nothing_left(&dir, "reset");

    // US-112 4: hidden, then a second hand over, whose list one press hides.
    hand_over(&dir);
    assert_eq!(toggle(&dir, "p1"), "hidden");
    hand_over(&dir);
    let press = exec(&dir, "p1", "[true, 35, true, true, false] call skd_fnc_handOverKey");
    assert_eq!(press, true, "US-112 4");
    assert_eq!(screen(&dir), json!([false, true, true]), "US-112 4");

    // US-112 2: hidden with the key still held, then a reload by mission restart.
    std::fs::write(dir.join("stage").join(TARGET), "\"2\"\n").unwrap();
    let (code, r, err) = cmd(&dir, &["reload"]);
    assert_eq!(code, 0, "{r} {err}");
    assert_eq!(r["level"], "mission-restart", "{r}");
    nothing_left(&dir, "a reload by mission restart");

    // US-112 2: hidden, then the next run's reset before its first check.
    hand_over(&dir);
    assert_eq!(toggle(&dir, "p1"), "hidden");
    let (code, r, err) = cmd(&dir, &["run", "after"]);
    assert_eq!(code, 0, "{r} {err}");
    nothing_left(&dir, "the next run");
    drop(session);
    drop(installed);
}

/// The demo's session (`US-111` 1 and 4, `US-112` 1): `run --setup dedicated` hands over to p1 in
/// front of the crate; the list changes its form on p1 only, a machine with no list answers
/// `none`, and after `reset` nothing is left.
#[test]
#[ignore = "starts a dedicated session of Arma 3"]
fn us_111_us_112_man_02_a_dedicated_client_hides_its_own_list() {
    let dir = project("dedicated");
    let session = Session(dir.clone());
    let (code, run, err) = cmd(&dir, &["run", "--setup", "dedicated", "long-list"]);
    assert_eq!(code, 0, "{run} {err}");
    assert_eq!(run["handed_over"]["machine"], "p1", "US-111 1: {run:#}");
    assert_eq!(run["handed_over"]["items"].as_array().unwrap().len(), 10, "US-111 1");
    for m in ["p2", "server", "hc1"] {
        assert_eq!(toggle(&dir, m), "none", "US-111 4: {m} shows no list");
    }
    assert_eq!(screen(&dir), json!([true, false, true]), "US-111 1");
    assert_eq!(toggle(&dir, "p1"), "hidden", "US-111 4");
    assert_eq!(screen(&dir), json!([false, true, true]), "US-111 2");
    let (code, r, err) = cmd(&dir, &["reset"]);
    assert_eq!(code, 0, "{r} {err}");
    nothing_left(&dir, "reset");
    drop(session);
}
