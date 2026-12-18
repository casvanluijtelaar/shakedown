//! M22's tests that need no game and no Steam: `run --parallel` and `run_start` with `parallel`
//! refuse a dedicated setup, a run over every setup, no setup and a number out of 2 to 8 with exit
//! code 3 or `bad-arguments`, saying why, before any runner starts (`US-108` criterion 6,
//! `RUN-08`). They run on Windows and Linux, in CI.

mod support;

use std::path::PathBuf;

use serde_json::json;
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
clients = 1
mods = []
"#;

const CHECKS: &[(&str, &str)] = &[("a", "// @check US-108 a check\n[] call skd_fnc_machines;\n")];

/// `US-108` criterion 6, `RUN-08`: every refusal of `--parallel` that needs no session exits 3
/// and its tool answers `bad-arguments`, each saying why, and no runner was started.
#[test]
fn us_108_run_08_parallel_is_refused_before_any_runner_starts() {
    let place = Place::new("m22-refusals", PROJECT, CHECKS);
    std::fs::create_dir_all(place.dir.join("arma")).unwrap();
    let cases: [(&[&str], serde_json::Value, &str); 5] = [
        (
            &["run", "--setup", "ded", "--parallel", "2"],
            json!({"setup": "ded", "parallel": 2}),
            "is dedicated, and a parallel run takes a singleplayer setup",
        ),
        (
            &["run", "--each-setup", "--parallel", "3"],
            json!({"each_setup": true, "parallel": 3}),
            "does not go with --each-setup",
        ),
        (&["run", "--parallel", "2"], json!({"parallel": 2}), "needs --setup"),
        (
            &["run", "--setup", "sp", "--parallel", "1"],
            json!({"setup": "sp", "parallel": 1}),
            "out of range: a parallel run takes 2 to 8 workers",
        ),
        (
            &["run", "--setup", "sp", "--parallel", "9"],
            json!({"setup": "sp", "parallel": 9}),
            "out of range: a parallel run takes 2 to 8 workers",
        ),
    ];
    place.with(|dir, env| {
        for (args, _, says) in &cases {
            let (code, _, err) = run(&exe(), dir, env, args);
            assert_eq!(code, 3, "{args:?}: {err}");
            assert!(err.contains(says), "{args:?}: {says}: {err}");
        }
        let mut mcp = Mcp::start(&exe(), dir, env);
        for (_, tool_args, says) in &cases {
            let text = mcp_error(&mcp.call("run_start", tool_args.clone()), "bad-arguments");
            assert!(text.contains(says), "{tool_args}: {says}: {text}");
        }
    });
    place.no_runner();
}
