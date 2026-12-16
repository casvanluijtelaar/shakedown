//! M20's tests that need no game and no Steam: a `shakedown.local.toml` with a mistake is refused
//! by every command and tool that reads the project (`US-100`, `CFG-03`), and so is a project
//! whose files name no game, while a mod with no folder refuses only the start of a setup that
//! loads it (`US-101`, `SES-03`). They run on Windows and Linux, in CI. The starts run against a
//! runner inside the test, on a project whose game folder does not exist, so none can go further
//! than the gaps.

mod support;

use std::path::{Path, PathBuf};

use serde_json::json;
use shakedown::error::CliError;
use shakedown::runner::{Runner, session};
use shakedown::{config, ops};
use support::{Mcp, Place, mcp_error, run};

fn exe() -> PathBuf {
    PathBuf::from(env!("CARGO_BIN_EXE_shakedown"))
}

const SHARED: &str = r#"[mods.cba]
patch = "cba_main"

[mods.mymod]
path = "build"

[setups.sp]
mode = "singleplayer"
mods = ["mymod"]

[setups.sp-cba]
mode = "singleplayer"
mods = ["cba", "mymod"]
"#;

const CHECKS: &[(&str, &str)] = &[("a", "// @check US-101 a check\n[] call skd_fnc_machines;\n")];

/// A project with these two files, and the folder its own mod's `path` names.
fn place(name: &str, local: Option<&str>) -> Place {
    let place = Place::new(&format!("m20-{name}"), SHARED, CHECKS);
    std::fs::create_dir_all(place.dir.join("build")).unwrap();
    if let Some(text) = local {
        std::fs::write(place.dir.join("shakedown.local.toml"), text).unwrap();
    }
    place
}

/// `session start`, `run` and `list` exit 3 and their tools answer `config-error`, each with
/// every needle, and no runner was started, so no game process.
fn refused_everywhere(place: &Place, needles: &[&str]) {
    place.with(|dir, env| {
        for args in [&["session", "start", "--setup", "sp"][..], &["run"], &["list"]] {
            let (code, _, err) = run(&exe(), dir, env, args);
            assert_eq!(code, 3, "{args:?}: {err}");
            for needle in needles {
                assert!(err.contains(needle), "{args:?}: {needle}: {err}");
            }
        }
        let mut mcp = Mcp::start(&exe(), dir, env);
        for (tool, args) in [
            ("session_start", json!({"setup": "sp"})),
            ("run_start", json!({})),
            ("list_checks", json!({})),
        ] {
            let text = mcp_error(&mcp.call(tool, args), "config-error");
            for needle in needles {
                assert!(text.contains(needle), "{tool}: {needle}: {text}");
            }
        }
    });
    place.no_runner();
}

#[test]
fn us_100_cfg_03_a_mistake_in_the_local_file_is_refused_by_every_command() {
    let takes = ["`game`", "`base_port`", "`mods.<name>.path`"];
    for (name, local, needles) in [
        (
            "setup",
            "game = 'D:/Arma 3'\n\n[setups.sp]\nmode = \"singleplayer\"\nmods = []\n",
            [&["shakedown.local.toml, line 3:", "`setups`"][..], &takes].concat(),
        ),
        (
            "version",
            "game = 'D:/Arma 3'\n\n[mods.cba]\nversion = \"3.19.0\"\n",
            [&["shakedown.local.toml, line 4:", "`version`"][..], &takes].concat(),
        ),
        (
            "undeclared",
            "game = 'D:/Arma 3'\n\n[mods.ace]\npath = 'D:/ace'\n",
            vec!["shakedown.local.toml, line 3:", "`ace`", "it declares: cba, mymod"],
        ),
        (
            "port",
            "game = 'D:/Arma 3'\nbase_port = 80\n",
            vec!["shakedown.local.toml, line 2:", "base_port", "from 1024 to 65530"],
        ),
    ] {
        refused_everywhere(&place(name, Some(local)), &needles);
    }
}

#[test]
fn us_101_cfg_03_a_game_neither_file_names_is_refused_by_every_command() {
    for (name, local) in [("nogame", None), ("nogame-local", Some("base_port = 2502\n"))] {
        refused_everywhere(&place(name, local), &["`game`", "shakedown.local.toml"]);
    }
}

async fn start(dir: &Path, setup: &str) -> CliError {
    let runner = Runner::bind(dir.join("no-addon"), None).await.unwrap();
    let project = config::load(dir).unwrap();
    let spec = ops::spec(&project, setup).unwrap();
    match session::start(&runner, project.root.clone(), spec, &|m| println!("{m}")).await {
        Ok(s) => panic!("a session started: {}", s.view()),
        Err(e) => e,
    }
}

#[tokio::test]
async fn us_101_cfg_03_ses_03_a_mod_with_no_folder_refuses_only_the_setups_that_load_it() {
    let place = place("nofolder", Some("game = 'no-game'\n"));
    let cba = "a folder for mod cba, which neither project file names (set `mods.cba.path` in shakedown.local.toml)";
    let game = "(check `game` in shakedown.local.toml)";
    let e = start(&place.dir, "sp-cba").await;
    assert_eq!((e.code, e.tag.as_deref()), (4, Some("precondition-failed")));
    assert!(e.message.contains(cba) && e.message.contains(game), "{}", e.message);
    // The setup without the mod is refused for its other gaps alone.
    let e = start(&place.dir, "sp").await;
    assert!(e.message.contains(game) && !e.message.contains("cba"), "{}", e.message);
    place.with(|dir, env| {
        let (code, out, err) = run(&exe(), dir, env, &["list"]);
        assert_eq!(code, 0, "{err}");
        assert!(out.contains("US-101 a check"), "{out}");
    });
    place.no_runner();
}

/// Without a `shakedown.toml` beside it, the local file makes no project.
#[test]
fn us_100_cfg_03_a_local_file_alone_is_no_project() {
    let place = place("alone", Some("game = 'D:/Arma 3'\n"));
    std::fs::remove_file(place.dir.join("shakedown.toml")).unwrap();
    place.with(|dir, env| {
        let (code, _, err) = run(&exe(), dir, env, &["list", "--project", "."]);
        assert_eq!(code, 3);
        assert!(err.contains("holds no shakedown.toml"), "{err}");
    });
    place.no_runner();
}
