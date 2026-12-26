//! M24's tests: the game clients `--sound` names start with their sound on and every other one is
//! silent, at the start, after a rejoin and after a reload by game restart (`US-113`, `MAN-03`),
//! and a run with `--sound` is refused while a session runs (`US-114`). They drive the installed
//! `shakedown` and the game, so they run only on a Windows machine with Arma 3, by hand, with no
//! runner running:
//!
//!     python tools/install.py
//!     cargo test -p shakedown --test m24 -- --ignored --nocapture --test-threads=1
//!
//! Whether a client is silent is read from its process's command line (`INT-AR-02`); what is
//! heard is the owner's to judge, in the demo.
//!
//! Every process a test starts is ended: the session by `session stop`, and any process of it left
//! after that by its id.

#![cfg(windows)]

mod support;

use std::path::{Path, PathBuf};
use std::process::Command;

use serde_json::{Value, json};
use support::{Mcp, mcp_error, repo};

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

/// A check that has p2 leave and join again and the late p3 join, then hands over to p2, so no
/// reset follows and p3 stays.
const REJOIN: &str = r#"// @check US-113 p2 leaves and joins again and p3 joins late
// @timeout 300
["p2"] call skd_fnc_leave;
["p2"] call skd_fnc_join;
["p3"] call skd_fnc_join;
["p2", ["Nothing to look for."]] call skd_fnc_handOver;
"#;

/// A project with the e2e project's file, the setup `late` with a late client, the demo's check
/// `engine` and the check `rejoin`; the fixture's watched source is a folder of its own.
fn project(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("skd-m24-{name}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(dir.join("tests")).unwrap();
    let main = dir.join(r"stage\main");
    std::fs::create_dir_all(&main).unwrap();
    std::fs::copy(
        install().join(r"fixtures\skdfx\addons\main\config.cpp"),
        main.join("config.cpp"),
    )
    .unwrap();
    let e2e = repo().join("e2e");
    let source = r"source = '..\target\shakedown\fixtures\skdfx\addons'";
    let toml = std::fs::read_to_string(e2e.join("shakedown.toml")).unwrap();
    assert!(toml.contains(source), "the e2e project watches the fixture");
    let toml = toml
        .replace(source, &format!("source = '{}'", dir.join("stage").display()))
        .replace(r"'..\target", &format!("'{}", repo().join("target").display()));
    let late = "\n[setups.late]\nmode = \"dedicated\"\nclients = 2\nlate = 1\nmods = [\"fixture\"]\n";
    std::fs::write(dir.join("shakedown.toml"), toml + late).unwrap();
    support::local_folders(&dir);
    std::fs::copy(
        e2e.join(r"tests\handover\US-113-engine.sqf"),
        dir.join(r"tests\engine.sqf"),
    )
    .unwrap();
    std::fs::write(dir.join(r"tests\rejoin.sqf"), REJOIN).unwrap();
    dir
}

/// The session of a project, stopped when dropped, also when the test panics; any process of it
/// left after the stop is ended by its id.
struct Session(PathBuf);

impl Drop for Session {
    fn drop(&mut self) {
        let pids: Vec<u64> = machines(&self.0).iter().filter_map(|m| m["pid"].as_u64()).collect();
        let (code, _, _) = cmd(&self.0, &["session", "stop"]);
        if code != 0 {
            for pid in pids {
                let _ = Command::new("taskkill").args(["/PID", &pid.to_string(), "/F"]).output();
            }
        }
    }
}

fn machines(dir: &Path) -> Vec<Value> {
    let (_, s, _) = cmd(dir, &["status"]);
    s["session"]["machines"].as_array().cloned().unwrap_or_default()
}

/// Each game client of the session with its start number and whether its process runs with its
/// sound on. Every option of a client but `-noSound` is there whichever it is.
fn sound(dir: &Path) -> Vec<(String, u64, bool)> {
    machines(dir)
        .iter()
        .filter(|m| m["name"].as_str().unwrap().starts_with('p'))
        .map(|m| {
            let name = m["name"].as_str().unwrap().to_string();
            let out = Command::new("powershell")
                .args([
                    "-NoProfile",
                    "-Command",
                    &format!(
                        "(Get-CimInstance Win32_Process -Filter 'ProcessId={}').CommandLine",
                        m["pid"]
                    ),
                ])
                .output()
                .unwrap();
            let line = String::from_utf8_lossy(&out.stdout).to_string();
            assert!(line.contains(&format!("-name={name}")), "{name}");
            assert!(line.contains("-noPauseAudio"), "US-113 1: {name} without the focus");
            (name, m["start"].as_u64().unwrap(), !line.contains("-noSound"))
        })
        .collect()
}

fn client(name: &str, start: u64, on: bool) -> (String, u64, bool) {
    (name.into(), start, on)
}

/// `US-113` 2 and 4 and `US-114` 2 and 4 on a dedicated session with a late client:
///
/// - `session start --sound p2 --sound p3` starts p2 with its sound on and p1 silent.
/// - `run --sound`, with and without `--setup`, and `run_start` with `sound` are refused naming
///   `shakedown session stop`, and the session's processes are the same after.
/// - p2 has its sound on after it leaves and joins again, and so has the late p3 when it joins.
/// - After a reload by game restart p2 has its sound on again and p1 is silent.
#[test]
#[ignore = "starts a dedicated session of Arma 3"]
fn us_113_us_114_man_03_the_choice_holds_for_a_rejoin_a_late_join_and_a_game_restart() {
    let dir = project("late");
    let session = Session(dir.clone());
    let (code, s, err) = cmd(
        &dir,
        &["session", "start", "--setup", "late", "--sound", "p2", "--sound", "p3"],
    );
    assert_eq!(code, 0, "{s} {err}");
    assert_eq!(sound(&dir), [client("p1", 1, false), client("p2", 1, true)], "US-113 2");

    let pids = |dir: &Path| -> Vec<Value> { machines(dir).iter().map(|m| m["pid"].clone()).collect() };
    let before = pids(&dir);
    for args in [
        &["run", "engine", "--sound", "p1"][..],
        &["run", "engine", "--setup", "late", "--sound", "p2"],
        &["run", "engine", "--setup", "dedicated", "--sound", "p1"],
    ] {
        let (code, _, err) = cmd(&dir, args);
        assert_eq!(code, 4, "US-114 2: {args:?}: {err}");
        assert!(
            err.contains("sound is chosen when a session starts") && err.contains("`shakedown session stop`"),
            "US-114 2: {err}"
        );
    }
    let mut mcp = Mcp::start(&exe(), &dir, &[]);
    for tool_args in [
        json!({"ids": ["engine"], "sound": ["p1"]}),
        json!({"ids": ["engine"], "setup": "late", "sound": ["p2"]}),
    ] {
        let text = mcp_error(&mcp.call("run_start", tool_args), "session-exists");
        assert!(text.contains("`shakedown session stop`"), "US-114 4: {text}");
    }
    assert_eq!(pids(&dir), before, "US-114 2: the session is left as it was");

    let (code, r, err) = cmd(&dir, &["run", "rejoin"]);
    assert_eq!(code, 0, "{r} {err}");
    assert_eq!(
        sound(&dir),
        [client("p1", 1, false), client("p2", 2, true), client("p3", 1, true)],
        "US-113 4: after a rejoin and a late join"
    );

    let (code, r, err) = cmd(&dir, &["reload", r"stage\main\config.cpp"]);
    assert_eq!(code, 0, "{r} {err}");
    assert_eq!(r["level"], "game-restart", "{r}");
    let after = sound(&dir);
    println!("after the reload: {after:?}");
    assert_eq!(
        after[..2],
        [client("p1", 2, false), client("p2", 3, true)],
        "US-113 4: after a game restart"
    );
    assert!(after[2..].iter().all(|c| c.2), "US-113 4: p3, if it is there");
    drop(session);
}

/// The demo's session (`US-113` 1 and 3): `run --setup dedicated --sound p2` hands over to p2 with
/// its sound on and p1 silent, and the truck's engine still runs, 100 m from p2 and beside p1,
/// half a minute later. The same run started by `run_start` without `sound` has both silent.
#[test]
#[ignore = "starts two dedicated sessions of Arma 3"]
fn us_113_man_03_the_demo_hands_over_to_p2_with_its_sound_on_and_silent_without_the_option() {
    let dir = project("demo");
    let session = Session(dir.clone());
    let (code, r, err) = cmd(&dir, &["run", "--setup", "dedicated", "--sound", "p2", "engine"]);
    assert_eq!(code, 0, "{r} {err}");
    assert_eq!(r["handed_over"]["machine"], "p2", "US-113 1: {r:#}");
    assert_eq!(sound(&dir), [client("p1", 1, false), client("p2", 1, true)], "US-113 1");
    let engine = "private _t = player nearEntities ['Truck_F', 150]; [count _t, isEngineOn (_t select 0), round (player distance (_t select 0))]";
    // The engine of a truck with no driver goes on: it is on through 30 s of mission time.
    let (code, w, err) = cmd(
        &dir,
        &[
            "wait",
            "--machine",
            "p2",
            "--condition",
            "if (isNil 'skd_t24') then { skd_t24 = time }; time > skd_t24 + 30",
            "--ceiling",
            "60",
        ],
    );
    assert!(code == 0 && w["met"] == true, "{w} {err}");
    for (machine, near, far) in [("p1", 4, 8), ("p2", 95, 105)] {
        let (code, e, err) = cmd(&dir, &["exec", "--machine", machine, "--code", engine]);
        assert_eq!(code, 0, "{e} {err}");
        let v = &e["results"][machine]["value"];
        assert_eq!((&v[0], &v[1]), (&json!(1), &json!(true)), "{machine}: {e}");
        let d = v[2].as_i64().unwrap();
        assert!((near..=far).contains(&d), "{machine} stands {d} m from the truck");
    }
    drop(session);

    let session = Session(dir.clone());
    let mut mcp = Mcp::start(&exe(), &dir, &[]);
    let started = mcp
        .call("run_start", json!({"ids": ["engine"], "setup": "dedicated"}))
        .data();
    let mut state = String::new();
    for _ in 0..8 {
        let status = mcp.call("run_status", json!({"run_id": started["run_id"], "wait_s": 50}));
        state = status.data()["state"].as_str().unwrap_or_default().to_string();
        if state == "finished" || state == "stopped" {
            break;
        }
    }
    assert_eq!(state, "finished");
    assert_eq!(
        sound(&dir),
        [client("p1", 1, false), client("p2", 1, false)],
        "US-113 3"
    );
    drop(session);
}

/// `US-113` 2 and 3 in singleplayer and through the tools: `session_start` with `sound` `["p1"]`
/// and `run_start` with it turn the game's sound on, and a start without it is silent.
#[test]
#[ignore = "starts three singleplayer sessions of Arma 3"]
fn us_113_man_03_singleplayer_and_the_tools_take_the_choice() {
    let dir = project("sp");
    std::fs::write(
        dir.join(r"tests\over.sqf"),
        "// @check US-113 A hand over in singleplayer\n[\"p1\", [\"Nothing to look for.\"]] call skd_fnc_handOver;\n",
    )
    .unwrap();
    let ready = |dir: &Path| {
        for _ in 0..240 {
            let (_, s, _) = cmd(dir, &["status"]);
            if s["session"]["state"] == "ready" {
                return;
            }
            std::thread::sleep(std::time::Duration::from_millis(500));
        }
        panic!("the session was never ready");
    };
    let session = Session(dir.clone());
    let mut mcp = Mcp::start(&exe(), &dir, &[]);
    mcp.call("session_start", json!({"setup": "sp", "sound": ["p1"]}))
        .data();
    ready(&dir);
    assert_eq!(sound(&dir), [client("p1", 1, true)], "US-113 2: session_start");
    drop(session);

    let session = Session(dir.clone());
    let started = mcp
        .call("run_start", json!({"ids": ["over"], "setup": "sp", "sound": ["p1"]}))
        .data();
    let mut state = String::new();
    for _ in 0..8 {
        let status = mcp.call("run_status", json!({"run_id": started["run_id"], "wait_s": 50}));
        state = status.data()["state"].as_str().unwrap_or_default().to_string();
        if state == "finished" || state == "stopped" {
            break;
        }
    }
    assert_eq!(state, "finished");
    assert_eq!(sound(&dir), [client("p1", 1, true)], "US-113 2: run_start");
    drop(session);

    let session = Session(dir.clone());
    let (code, s, err) = cmd(&dir, &["session", "start", "--setup", "sp"]);
    assert_eq!(code, 0, "{s} {err}");
    assert_eq!(sound(&dir), [client("p1", 1, false)], "US-113 3");
    drop(session);
}
