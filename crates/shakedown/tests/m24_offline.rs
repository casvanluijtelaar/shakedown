//! M24's tests that need no game and no Steam: `--sound` and the tools' `sound` are refused where
//! no session start could give it, with exit code 3 or `bad-arguments`, saying why (`US-114`
//! criteria 1, 3 and 4, `MAN-03`). They run on Windows and Linux, in CI.

mod support;

use std::path::PathBuf;

use serde_json::{Value, json};
use support::{Mcp, Place, mcp_error, run};

fn exe() -> PathBuf {
    PathBuf::from(env!("CARGO_BIN_EXE_shakedown"))
}

const PROJECT: &str = r#"game = "arma"

[setups.sp]
mode = "singleplayer"
mods = []

[setups.ded]
mode = "dedicated"
clients = 2
headless = 1
late = 1
mods = []
"#;

const CHECKS: &[(&str, &str)] = &[("a", "// @check US-114 a check\n[] call skd_fnc_machines;\n")];

/// `US-114` 1, 3 and 4, `MAN-03`: a machine that is no game client is refused by `session start`
/// and by `run --setup`, naming the setup's game clients, the late one too; so is `--sound` with
/// `--each-setup` and with `--parallel`. No runner was started, so no game was either.
#[test]
fn us_114_man_03_sound_that_cannot_be_given_is_refused_before_any_runner_starts() {
    let place = Place::new("m24-refusals", PROJECT, CHECKS);
    std::fs::create_dir_all(place.dir.join("arma")).unwrap();
    let mut cases: Vec<(Vec<&str>, &str, Value, Vec<&str>)> = Vec::new();
    for (setup, wrong, clients) in [
        ("ded", "server", "game clients: p1, p2, p3."),
        ("ded", "hc1", "game clients: p1, p2, p3."),
        ("ded", "p4", "game clients: p1, p2, p3."),
        ("sp", "server", "game clients: p1."),
        ("sp", "p2", "game clients: p1."),
    ] {
        cases.push((
            vec!["session", "start", "--setup", setup, "--sound", "p1", "--sound", wrong],
            "session_start",
            json!({"setup": setup, "sound": ["p1", wrong]}),
            vec![wrong, clients],
        ));
        cases.push((
            vec!["run", "--setup", setup, "--sound", wrong],
            "run_start",
            json!({"setup": setup, "sound": [wrong]}),
            vec![wrong, clients],
        ));
    }
    cases.push((
        vec!["run", "--each-setup", "--sound", "p1"],
        "run_start",
        json!({"each_setup": true, "sound": ["p1"]}),
        vec!["does not go with --each-setup", "same game clients"],
    ));
    cases.push((
        vec!["run", "--setup", "sp", "--parallel", "2", "--sound", "p1"],
        "run_start",
        json!({"setup": "sp", "parallel": 2, "sound": ["p1"]}),
        vec!["does not go with --parallel", "hands nothing over"],
    ));
    place.with(|dir, env| {
        let mut mcp = Mcp::start(&exe(), dir, env);
        for (args, tool, tool_args, says) in &cases {
            let (code, _, err) = run(&exe(), dir, env, args);
            assert_eq!(code, 3, "{args:?}: {err}");
            let text = mcp_error(&mcp.call(tool, tool_args.clone()), "bad-arguments");
            for s in says {
                assert!(err.contains(s), "{args:?}: {s}: {err}");
                assert!(text.contains(s), "{tool_args}: {s}: {text}");
            }
        }
    });
    place.no_runner();
}
