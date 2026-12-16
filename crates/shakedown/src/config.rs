//! The project file `shakedown.toml` (`CFG-01`, `contract/cli.md`) and, beside it, the
//! `shakedown.local.toml` with the folders of one machine (`CFG-03`). Both are read fresh by every
//! command; an unknown key, a missing required key or a wrong value is refused with the file, the
//! key and its line.

use std::collections::BTreeMap;
use std::ops::Range;
use std::path::{Path, PathBuf};

use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};
use toml::Spanned;

use crate::error::CliError;

pub const FILE: &str = "shakedown.toml";
pub const LOCAL_FILE: &str = "shakedown.local.toml";

/// The file to change for a value: the one that names it, or `Local` for a value neither names,
/// since the game folder, the base port and the mod folders differ per machine (`CFG-03`).
#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum ProjectFile {
    Shared,
    Local,
}

impl ProjectFile {
    pub fn name(self) -> &'static str {
        match self {
            ProjectFile::Shared => FILE,
            ProjectFile::Local => LOCAL_FILE,
        }
    }
}

#[derive(Debug, Clone)]
pub struct Project {
    pub root: PathBuf,
    pub game: PathBuf,
    pub game_file: ProjectFile,
    /// The folder of the check files, the key `tests`.
    pub tests: PathBuf,
    /// The library folder of shared helpers, the key `lib`, by default `_lib` in the tests
    /// folder (`API-06`).
    pub lib: PathBuf,
    pub base_port: u16,
    pub base_port_file: ProjectFile,
    /// Seconds a step may take before it is flagged slow, the key `slow_step` (`TIM-01`).
    pub slow_step: f64,
    pub mods: BTreeMap<String, Mod>,
    pub setups: BTreeMap<String, Setup>,
    /// The setups' names in the order the file declares them (`RUN-07`).
    pub setup_order: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Mod {
    pub name: String,
    /// `None` when neither project file names it, which refuses the start of a setup that loads
    /// the mod and nothing else (`CFG-03`, `SES-03`).
    pub path: Option<PathBuf>,
    pub path_file: ProjectFile,
    pub patch: Option<String>,
    /// The `versionStr` of `patch` every machine must load, the key `version` (`ENV-01`).
    #[serde(default)]
    pub version: Option<String>,
    pub source: Option<PathBuf>,
    pub prefix: Option<String>,
    /// The command a game-restart reload runs while no game process runs, which makes the
    /// build the game loads from the developer's files (`RLD-06`).
    #[serde(default)]
    pub rebuild: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Setup {
    pub name: String,
    pub mode: Mode,
    pub clients: u32,
    pub headless: u32,
    /// Game clients the session does not start, which a check joins (`MCH-01`).
    #[serde(default)]
    pub late: u32,
    pub mods: Vec<String>,
    pub world: String,
    pub spawn: [f64; 2],
    pub start_timeout: u64,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Mode {
    Singleplayer,
    Dedicated,
}

impl Mode {
    pub fn as_str(self) -> &'static str {
        match self {
            Mode::Singleplayer => "singleplayer",
            Mode::Dedicated => "dedicated",
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawProject {
    game: Option<Spanned<String>>,
    tests: Option<Spanned<String>>,
    lib: Option<Spanned<String>>,
    base_port: Option<Spanned<i64>>,
    slow_step: Option<Spanned<f64>>,
    #[serde(default)]
    mods: BTreeMap<Spanned<String>, RawMod>,
    #[serde(default)]
    setups: BTreeMap<Spanned<String>, RawSetup>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawMod {
    path: Option<Spanned<String>>,
    patch: Option<String>,
    version: Option<Spanned<String>>,
    source: Option<Spanned<String>>,
    prefix: Option<String>,
    rebuild: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawSetup {
    mode: Mode,
    clients: Option<Spanned<i64>>,
    headless: Option<Spanned<i64>>,
    late: Option<Spanned<i64>>,
    mods: Spanned<Vec<Spanned<String>>>,
    world: Option<String>,
    spawn: Option<[f64; 2]>,
    start_timeout: Option<Spanned<i64>>,
}

/// `shakedown.local.toml`: only what differs between the machines of one project's contributors.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawLocal {
    game: Option<Spanned<String>>,
    base_port: Option<Spanned<i64>>,
    #[serde(default)]
    mods: BTreeMap<Spanned<String>, RawLocalMod>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawLocalMod {
    path: Option<Spanned<String>>,
}

/// Finds the project: the folder given, or the nearest folder from `start` upward with a
/// `shakedown.toml`.
pub fn find_root(given: Option<&Path>, start: &Path) -> Result<PathBuf, CliError> {
    if let Some(dir) = given {
        if dir.join(FILE).is_file() {
            return Ok(dir.to_path_buf());
        }
        return Err(CliError::wrong(format!(
            "{} holds no {FILE}. Give --project the folder that holds the project file.",
            dir.display()
        ))
        .tag("config-error"));
    }
    let mut dir = Some(start);
    while let Some(d) = dir {
        if d.join(FILE).is_file() {
            return Ok(d.to_path_buf());
        }
        dir = d.parent();
    }
    Err(CliError::wrong(format!(
        "No {FILE} in {} or any folder above it. Run the command inside a project, or give --project <dir>.",
        start.display()
    ))
    .tag("config-error"))
}

pub fn load(root: &Path) -> Result<Project, CliError> {
    let unreadable = |path: &Path, e: std::io::Error| {
        CliError::wrong(format!("Cannot read {}: {e}.", path.display())).tag("config-error")
    };
    let path = root.join(FILE);
    let text = std::fs::read_to_string(&path).map_err(|e| unreadable(&path, e))?;
    let path = root.join(LOCAL_FILE);
    let local = match std::fs::read_to_string(&path) {
        Ok(text) => Some(text),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => None,
        Err(e) => return Err(unreadable(&path, e)),
    };
    parse(root, &text, local.as_deref()).map_err(|e| e.tag("config-error"))
}

/// The path with every `.` dropped and every `..` taking away the part before it, without asking
/// the file system. The game refuses a `-mod` folder whose path holds `..` (`CFG-01`), so every
/// path of the project file reaches a game start in this form.
fn lexical(path: &Path) -> PathBuf {
    use std::path::Component;
    let mut out = PathBuf::new();
    for part in path.components() {
        match part {
            Component::CurDir => {}
            Component::ParentDir => {
                if !matches!(out.components().next_back(), Some(Component::Normal(_))) || !out.pop() {
                    out.push("..");
                }
            }
            other => out.push(other.as_os_str()),
        }
    }
    out
}

/// The text of one of the two files, which words its refusals with the file and the line.
struct Source<'a> {
    file: ProjectFile,
    text: &'a str,
}

impl Source<'_> {
    fn fail(&self, span: Range<usize>, msg: String) -> CliError {
        let line = self.text[..span.start.min(self.text.len())].matches('\n').count() + 1;
        CliError::wrong(format!("{}, line {line}: {msg}", self.file.name()))
    }

    fn read<T: DeserializeOwned>(&self) -> Result<T, CliError> {
        toml::from_str(self.text).map_err(|e| {
            let msg = e.message().trim().to_string();
            let Some(span) = e.span() else {
                return CliError::wrong(format!("{}: {msg}.", self.file.name()));
            };
            // The key of a value of the wrong type is the left side of its line.
            let start = self.text[..span.start.min(self.text.len())]
                .rfind('\n')
                .map_or(0, |i| i + 1);
            let key = self.text[start..]
                .lines()
                .next()
                .and_then(|l| l.split_once('='))
                .map(|(k, _)| k.trim())
                .filter(|k| !k.is_empty() && !msg.contains(&format!("`{k}`")))
                .map(|k| format!("key `{k}`: "))
                .unwrap_or_default();
            let fix = match self.file {
                ProjectFile::Shared => "Fix the key as contract/cli.md describes the project file.".to_string(),
                ProjectFile::Local => format!(
                    "{LOCAL_FILE} takes only `game`, `base_port` and `mods.<name>.path`; every other key goes in {FILE}."
                ),
            };
            self.fail(span, format!("{key}{msg}. {fix}"))
        })
    }

    fn base_port(&self, port: Option<Spanned<i64>>) -> Result<Option<u16>, CliError> {
        let Some(port) = port else { return Ok(None) };
        let v = *port.get_ref();
        if !(1024..=65530).contains(&v) {
            return Err(self.fail(
                port.span(),
                format!("base_port must be a whole number from 1024 to 65530, got {v}. Set a port in that range."),
            ));
        }
        Ok(Some(v as u16))
    }
}

/// The names a refusal lists as the ones declared.
fn declared<'a>(names: impl Iterator<Item = &'a String>) -> String {
    let names: Vec<&str> = names.map(String::as_str).collect();
    if names.is_empty() {
        "none".to_string()
    } else {
        names.join(", ")
    }
}

/// A value of the local file before the same one of the shared file, with the file to change for it.
fn merged<T>(shared: Option<T>, local: Option<T>) -> (Option<T>, ProjectFile) {
    match (local, shared) {
        (None, Some(v)) => (Some(v), ProjectFile::Shared),
        (local, _) => (local, ProjectFile::Local),
    }
}

/// Parses the text of `shakedown.toml` and, where there is one, of `shakedown.local.toml`; `root`
/// resolves the relative paths of both. Each file is checked in full, also where a value of the
/// local file takes the place of a shared one (`CFG-03`).
pub fn parse(root: &Path, text: &str, local: Option<&str>) -> Result<Project, CliError> {
    let shared = Source {
        file: ProjectFile::Shared,
        text,
    };
    let fail = |span: Range<usize>, msg: String| shared.fail(span, msg);
    let raw: RawProject = shared.read()?;
    let resolve = |p: &str| {
        let p = PathBuf::from(p);
        lexical(&if p.is_absolute() { p } else { root.join(p) })
    };
    let name_ok = |n: &str| {
        n.chars().next().is_some_and(|c| c.is_ascii_alphabetic())
            && n.chars().all(|c| c.is_ascii_alphanumeric() || c == '-')
    };

    let shared_port = shared.base_port(raw.base_port)?;

    let slow_step = match raw.slow_step {
        None => 10.0,
        Some(s) => {
            let v = *s.get_ref();
            if !(v.is_finite() && v > 0.0) {
                return Err(fail(
                    s.span(),
                    format!("slow_step must be a number of seconds above 0, got {v}."),
                ));
            }
            v
        }
    };

    let mut mods = BTreeMap::new();
    for (name, m) in raw.mods {
        if !name_ok(name.get_ref()) {
            return Err(fail(
                name.span(),
                format!(
                    "the mod name `{}` must be letters, digits and -, starting with a letter.",
                    name.get_ref()
                ),
            ));
        }
        if m.source.is_some() && m.prefix.is_none() {
            let span = m.source.as_ref().map(|s| s.span()).unwrap_or(name.span());
            return Err(fail(
                span,
                format!("mods.{}.prefix is required with source.", name.get_ref()),
            ));
        }
        if let (Some(version), None) = (&m.version, &m.patch) {
            return Err(fail(
                version.span(),
                format!(
                    "mods.{}.patch is required with version: the version is the versionStr of that CfgPatches class.",
                    name.get_ref()
                ),
            ));
        }
        let name = name.into_inner();
        let (path, path_file) = merged(m.path.map(|p| resolve(p.get_ref())), None);
        mods.insert(
            name.clone(),
            Mod {
                name,
                path,
                path_file,
                patch: m.patch,
                version: m.version.map(Spanned::into_inner),
                source: m.source.map(|s| resolve(s.get_ref())),
                prefix: m.prefix,
                rebuild: m.rebuild,
            },
        );
    }

    let mut order: Vec<(usize, String)> = raw
        .setups
        .keys()
        .map(|k| (k.span().start, k.get_ref().clone()))
        .collect();
    order.sort();
    let setup_order = order.into_iter().map(|(_, n)| n).collect();
    let mut setups = BTreeMap::new();
    for (name, s) in raw.setups {
        if !name_ok(name.get_ref()) {
            return Err(fail(
                name.span(),
                format!(
                    "the setup name `{}` must be letters, digits and -, starting with a letter.",
                    name.get_ref()
                ),
            ));
        }
        let ranged = |v: &Option<Spanned<i64>>, key: &str, lo: i64, hi: i64, default: i64| -> Result<i64, CliError> {
            match v {
                None => Ok(default),
                Some(v) if (lo..=hi).contains(v.get_ref()) => Ok(*v.get_ref()),
                Some(v) => Err(fail(
                    v.span(),
                    format!(
                        "setups.{}.{key} must be a whole number from {lo} to {hi}, got {}.",
                        name.get_ref(),
                        v.get_ref()
                    ),
                )),
            }
        };
        let single = s.mode == Mode::Singleplayer;
        let clients = ranged(&s.clients, "clients", 1, 8, 1)?;
        let headless = ranged(&s.headless, "headless", 0, 8, 0)?;
        let late = ranged(&s.late, "late", 0, 8, 0)?;
        let start_timeout = ranged(&s.start_timeout, "start_timeout", 30, 1800, 180)?;
        for m in s.mods.get_ref() {
            if !mods.contains_key(m.get_ref()) {
                return Err(fail(
                    m.span(),
                    format!(
                        "setups.{}.mods names the mod `{}`, which [mods] does not declare; it declares: {}.",
                        name.get_ref(),
                        m.get_ref(),
                        declared(mods.keys())
                    ),
                ));
            }
        }
        let name = name.into_inner();
        setups.insert(
            name.clone(),
            Setup {
                name,
                mode: s.mode,
                clients: if single { 1 } else { clients as u32 },
                headless: if single { 0 } else { headless as u32 },
                late: if single { 0 } else { late as u32 },
                mods: s.mods.into_inner().into_iter().map(Spanned::into_inner).collect(),
                world: s.world.unwrap_or_else(|| "VR".into()),
                spawn: s.spawn.unwrap_or([100.0, 100.0]),
                start_timeout: start_timeout as u64,
            },
        );
    }

    let tests = resolve(raw.tests.as_ref().map(|c| c.get_ref().as_str()).unwrap_or("tests"));
    let lib = match raw.lib.as_ref() {
        Some(l) => resolve(l.get_ref()),
        None => tests.join("_lib"),
    };

    let local = Source {
        file: ProjectFile::Local,
        text: local.unwrap_or_default(),
    };
    let own: RawLocal = local.read()?;
    let local_port = local.base_port(own.base_port)?;
    let known = declared(mods.keys());
    for (name, m) in own.mods {
        let Some(shared) = mods.get_mut(name.get_ref()) else {
            return Err(local.fail(
                name.span(),
                format!(
                    "[mods] names the mod `{}`, which {FILE} does not declare; it declares: {known}. Name one of those, or declare the mod in {FILE}.",
                    name.get_ref()
                ),
            ));
        };
        (shared.path, shared.path_file) = merged(shared.path.take(), m.path.map(|p| resolve(p.get_ref())));
    }
    let (game, game_file) = merged(raw.game, own.game);
    let Some(game) = game else {
        return Err(CliError::wrong(format!(
            "Neither {FILE} nor {LOCAL_FILE} names `game`, the Arma 3 installation folder. Write it in {}, such as: game = 'C:\\Program Files (x86)\\Steam\\steamapps\\common\\Arma 3'.",
            root.join(LOCAL_FILE).display()
        )));
    };
    let (base_port, base_port_file) = merged(shared_port, local_port);
    Ok(Project {
        root: root.to_path_buf(),
        game: resolve(game.get_ref()),
        game_file,
        tests,
        lib,
        base_port: base_port.unwrap_or(2402),
        base_port_file,
        slow_step,
        mods,
        setups,
        setup_order,
    })
}

impl Project {
    /// The named setup, or a refusal listing the setups the file declares.
    pub fn setup(&self, name: &str) -> Result<&Setup, CliError> {
        self.setups.get(name).ok_or_else(|| {
            CliError::wrong(format!(
                "{FILE} has no setup `{name}`; it declares: {}. Use one of those with --setup.",
                declared(self.setups.keys())
            ))
            .tag("unknown-setup")
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The shared file alone.
    fn parse(root: &Path, text: &str) -> Result<Project, CliError> {
        super::parse(root, text, None)
    }

    const GOOD: &str = r#"
game = 'C:\Games\Arma 3'
tests = "tests"

[mods.cba]
path = 'C:\mods\cba'
patch = "cba_main"

[setups.sp]
mode = "singleplayer"
mods = ["cba"]
"#;

    fn root() -> PathBuf {
        PathBuf::from("project")
    }

    #[test]
    fn us_070_api_06_the_library_folder_defaults_to_lib_in_the_tests_folder() {
        let p = parse(&root(), GOOD).unwrap();
        assert_eq!(p.lib, root().join("tests").join("_lib"));
        let p = parse(&root(), &GOOD.replace("tests = \"tests\"", "tests = \"checks\"")).unwrap();
        assert_eq!(p.lib, root().join("checks").join("_lib"));
    }

    #[test]
    fn us_070_api_06_cfg_01_lib_names_the_library_folder_relative_to_the_project() {
        let p = parse(
            &root(),
            &GOOD.replace(
                "tests = \"tests\"",
                "tests = \"tests\"
lib = \"helpers\"",
            ),
        )
        .unwrap();
        assert_eq!(p.lib, root().join("helpers"));
    }

    #[test]
    fn cfg_01_reads_a_singleplayer_setup_with_defaults() {
        let p = parse(&root(), GOOD).unwrap();
        let sp = p.setup("sp").unwrap();
        assert_eq!(sp.mode, Mode::Singleplayer);
        assert_eq!((sp.clients, sp.headless), (1, 0));
        assert_eq!(sp.world, "VR");
        assert_eq!(sp.spawn, [100.0, 100.0]);
        assert_eq!(sp.start_timeout, 180);
        assert_eq!(p.base_port, 2402);
        assert_eq!(p.tests, root().join("tests"));
        assert_eq!(p.mods["cba"].patch.as_deref(), Some("cba_main"));
    }

    #[test]
    fn cfg_01_m10_1_a_relative_path_that_climbs_out_of_the_project_folder_holds_no_dot_dot() {
        // `/` separates on every system, `\` only on Windows, where the game runs.
        let repo = std::env::temp_dir().join("repo");
        let root = repo.join("acceptance").join("shakedown");
        let built = repo.join(".hemttout").join("build");
        let text = GOOD.replace(r"C:\mods\cba", "../../.hemttout/./build");
        let p = parse(&root, &text).unwrap();
        assert_eq!(p.mods["cba"].path.as_deref(), Some(built.as_path()));
        assert_eq!(lexical(Path::new("a/../../b")), Path::new("..").join("b"));
        if cfg!(windows) {
            let text = GOOD.replace(r"C:\mods\cba", r"..\..\.hemttout\.\build");
            let p = parse(&root, &text).unwrap();
            assert_eq!(p.mods["cba"].path.as_deref(), Some(built.as_path()));
        }
    }

    #[test]
    fn us_066_mch_01_cfg_01_late_clients_default_to_none_and_are_none_in_singleplayer() {
        let text = format!(
            "{GOOD}
[setups.ded]
mode = \"dedicated\"
clients = 2
late = 1
mods = []
"
        );
        let p = parse(&root(), &text).unwrap();
        assert_eq!(p.setup("ded").unwrap().late, 1);
        assert_eq!(p.setup("sp").unwrap().late, 0);
        let sp = GOOD.replace(
            "mods = [\"cba\"]",
            "late = 2
mods = [\"cba\"]",
        );
        assert_eq!(parse(&root(), &sp).unwrap().setup("sp").unwrap().late, 0);
    }

    #[test]
    fn cfg_01_mch_01_a_late_count_out_of_range_is_refused_with_its_line() {
        let text = format!(
            "{GOOD}
[setups.ded]
mode = \"dedicated\"
late = 9
mods = []
"
        );
        let e = parse(&root(), &text).unwrap_err();
        assert_eq!(e.code, 3);
        assert!(
            e.message.contains("setups.ded.late") && e.message.contains("0 to 8"),
            "{}",
            e.message
        );
        assert!(e.message.contains("line 15"), "{}", e.message);
    }

    #[test]
    fn us_086_env_01_a_mod_names_the_version_of_its_patch() {
        let p = parse(
            &root(),
            &GOOD.replace(
                "patch = \"cba_main\"",
                "patch = \"cba_main\"
version = \"3.19.0\"",
            ),
        )
        .unwrap();
        assert_eq!(p.mods["cba"].version.as_deref(), Some("3.19.0"));
        assert_eq!(parse(&root(), GOOD).unwrap().mods["cba"].version, None);
    }

    #[test]
    fn us_086_env_01_cfg_01_a_version_without_a_patch_is_refused_with_its_line() {
        let text = GOOD.replace("patch = \"cba_main\"", "version = \"3.19.0\"");
        let e = parse(&root(), &text).unwrap_err();
        assert_eq!(e.code, 3);
        assert!(
            e.message.contains("mods.cba.patch is required with version"),
            "{}",
            e.message
        );
        assert!(e.message.contains("line 7"), "{}", e.message);
    }

    #[test]
    fn cfg_01_an_unknown_key_is_refused_with_its_line() {
        let text = format!("{GOOD}colour = \"red\"\n");
        let e = parse(&root(), &text).unwrap_err();
        assert_eq!(e.code, 3);
        assert!(e.message.contains("colour"), "{}", e.message);
        assert!(e.message.contains("line 12"), "{}", e.message);
    }

    #[test]
    fn cfg_01_a_wrong_type_is_refused_with_its_line() {
        let text = GOOD.replace("tests = \"tests\"", "tests = 5");
        let e = parse(&root(), &text).unwrap_err();
        assert!(e.message.contains("line 3"), "{}", e.message);
    }

    #[test]
    fn us_078_tim_01_slow_step_defaults_to_10_and_takes_an_integer_or_a_decimal() {
        assert_eq!(parse(&root(), GOOD).unwrap().slow_step, 10.0);
        let with = |v: &str| {
            GOOD.replace(
                "tests = \"tests\"
",
                &format!(
                    "tests = \"tests\"
slow_step = {v}
"
                ),
            )
        };
        assert_eq!(parse(&root(), &with("15")).unwrap().slow_step, 15.0);
        assert_eq!(parse(&root(), &with("2.5")).unwrap().slow_step, 2.5);
    }

    #[test]
    fn us_080_tim_01_cfg_01_a_slow_step_that_is_not_a_positive_number_is_refused_with_its_line() {
        for v in ["-1", "0", "\"10\""] {
            let text = GOOD.replace(
                "tests = \"tests\"
",
                &format!(
                    "tests = \"tests\"
slow_step = {v}
"
                ),
            );
            let e = parse(&root(), &text).unwrap_err();
            assert_eq!(e.code, 3, "{v}");
            assert!(
                e.message.contains("slow_step") && e.message.contains("line 4"),
                "{v}: {}",
                e.message
            );
        }
    }

    #[test]
    fn us_074_run_07_the_setups_keep_the_order_the_file_declares() {
        let text = format!(
            "{GOOD}
[setups.zz]
mode = \"singleplayer\"
mods = []

[setups.aa]
mode = \"singleplayer\"
mods = []
"
        );
        assert_eq!(parse(&root(), &text).unwrap().setup_order, ["sp", "zz", "aa"]);
    }

    #[test]
    fn cfg_01_the_tests_folder_defaults_to_tests() {
        let p = parse(&root(), &GOOD.replace("tests = \"tests\"\n", "")).unwrap();
        assert_eq!(p.tests, root().join("tests"));
    }

    #[test]
    fn cfg_01_a_checks_key_is_refused_naming_tests() {
        let text = GOOD.replace("tests = \"tests\"", "checks = \"tests\"");
        let e = parse(&root(), &text).unwrap_err();
        assert_eq!(e.code, 3);
        assert!(
            e.message.contains("`checks`") && e.message.contains("`tests`") && e.message.contains("line 3"),
            "{}",
            e.message
        );
    }

    #[test]
    fn cfg_01_a_missing_required_key_is_refused() {
        let e = parse(&root(), &GOOD.replace("mode = \"singleplayer\"\n", "")).unwrap_err();
        assert!(
            e.message.contains("line 9") && e.message.contains("mode"),
            "{}",
            e.message
        );
    }

    const LOCAL: &str = r#"
game = 'D:\Arma 3'
base_port = 2502

[mods.cba]
path = 'D:\mods\cba'
"#;

    fn both(text: &str, local: &str) -> Result<Project, CliError> {
        super::parse(&root(), text, Some(local))
    }

    /// `path` as the project file resolves it, also on a system where `D:\` is no root.
    fn resolved(path: &str) -> PathBuf {
        lexical(&root().join(path))
    }

    #[test]
    fn us_099_cfg_03_the_local_file_names_what_the_shared_one_leaves_out() {
        let text = GOOD
            .replace("game = 'C:\\Games\\Arma 3'\n", "")
            .replace("path = 'C:\\mods\\cba'\n", "");
        let p = both(&text, LOCAL).unwrap();
        assert_eq!((p.game, p.game_file), (resolved(r"D:\Arma 3"), ProjectFile::Local));
        let cba = &p.mods["cba"];
        assert_eq!(cba.path, Some(resolved(r"D:\mods\cba")));
        assert_eq!(cba.path_file, ProjectFile::Local);
        assert_eq!(cba.patch.as_deref(), Some("cba_main"));
    }

    #[test]
    fn us_099_cfg_03_a_key_of_the_local_file_replaces_the_shared_one_and_no_other() {
        let text = GOOD
            .replace("tests = \"tests\"", "tests = \"checks\"\nbase_port = 2402")
            .replace("patch = \"cba_main\"", "patch = \"cba_main\"\nversion = \"3.19.0\"");
        let p = both(&text, LOCAL).unwrap();
        assert_eq!(p.game, resolved(r"D:\Arma 3"));
        assert_eq!((p.base_port, p.base_port_file), (2502, ProjectFile::Local));
        assert_eq!(p.mods["cba"].path, Some(resolved(r"D:\mods\cba")));
        assert_eq!(p.mods["cba"].version.as_deref(), Some("3.19.0"));
        assert_eq!(p.tests, root().join("checks"));

        let p = both(&text, "base_port = 2502\n").unwrap();
        assert_eq!((p.base_port, p.base_port_file), (2502, ProjectFile::Local));
        assert_eq!(
            (p.game, p.game_file),
            (resolved(r"C:\Games\Arma 3"), ProjectFile::Shared)
        );
        assert_eq!(p.mods["cba"].path, Some(resolved(r"C:\mods\cba")));
        assert_eq!(p.mods["cba"].path_file, ProjectFile::Shared);
    }

    #[test]
    fn us_099_cfg_03_a_shared_file_that_names_every_folder_works_alone() {
        let p = parse(&root(), GOOD).unwrap();
        assert_eq!(
            (p.game, p.game_file),
            (resolved(r"C:\Games\Arma 3"), ProjectFile::Shared)
        );
        assert_eq!(p.mods["cba"].path_file, ProjectFile::Shared);
        // A port neither file names is one machine's to change.
        assert_eq!((p.base_port, p.base_port_file), (2402, ProjectFile::Local));
    }

    #[test]
    fn us_099_cfg_03_a_relative_path_of_the_local_file_starts_at_the_project_folder() {
        let p = both(GOOD, "[mods.cba]\npath = '../cba/./build'\n").unwrap();
        assert_eq!(p.mods["cba"].path, Some(PathBuf::from("cba").join("build")));
    }

    #[test]
    fn us_100_cfg_03_a_key_the_local_file_does_not_take_is_refused_with_the_keys_it_takes() {
        for (local, key, line) in [
            ("[setups.sp]\nmode = \"dedicated\"\nmods = []\n", "`setups`", "line 1:"),
            (
                "base_port = 2502\n\n[mods.cba]\nversion = \"3.20.0\"\n",
                "`version`",
                "line 4:",
            ),
            ("\ntests = \"mine\"\n", "`tests`", "line 2:"),
        ] {
            let e = both(GOOD, local).unwrap_err();
            assert_eq!(e.code, 3, "{local}");
            assert!(e.message.starts_with(&format!("{LOCAL_FILE}, {line}")), "{}", e.message);
            for needle in [key, "`game`", "`base_port`", "`mods.<name>.path`"] {
                assert!(e.message.contains(needle), "{needle}: {}", e.message);
            }
        }
    }

    #[test]
    fn us_100_cfg_03_a_mod_the_shared_file_does_not_declare_is_refused_naming_those_it_does() {
        let e = both(GOOD, "game = 'D:/Arma 3'\n\n[mods.ace]\npath = 'D:/ace'\n").unwrap_err();
        assert_eq!(e.code, 3);
        assert_eq!(
            e.message,
            "shakedown.local.toml, line 3: [mods] names the mod `ace`, which shakedown.toml does not declare; it declares: cba. Name one of those, or declare the mod in shakedown.toml."
        );
    }

    #[test]
    fn us_100_cfg_03_a_wrong_value_is_refused_in_either_file() {
        let e = both(GOOD, "base_port = 80\n").unwrap_err();
        assert_eq!(e.code, 3);
        assert_eq!(
            e.message,
            "shakedown.local.toml, line 1: base_port must be a whole number from 1024 to 65530, got 80. Set a port in that range."
        );
        let e = both(GOOD, "\ngame = 5\n").unwrap_err();
        assert!(
            e.message.starts_with("shakedown.local.toml, line 2: ") && e.message.contains("`game`"),
            "{}",
            e.message
        );
        // A shared value the local file replaces is checked too.
        let text = GOOD.replace("tests = \"tests\"", "base_port = 80");
        let e = both(&text, LOCAL).unwrap_err();
        assert!(
            e.message.starts_with("shakedown.toml, line 3: base_port"),
            "{}",
            e.message
        );
    }

    #[test]
    fn us_101_cfg_03_a_game_neither_file_names_is_refused_naming_the_local_file() {
        let text = GOOD.replace("game = 'C:\\Games\\Arma 3'\n", "");
        for e in [
            parse(&root(), &text).unwrap_err(),
            both(&text, "base_port = 2502\n").unwrap_err(),
        ] {
            assert_eq!(e.code, 3);
            assert!(
                e.message.contains("`game`") && e.message.contains(LOCAL_FILE),
                "{}",
                e.message
            );
        }
    }

    #[test]
    fn us_101_cfg_03_a_mod_folder_neither_file_names_is_left_to_the_start() {
        let text = GOOD.replace("path = 'C:\\mods\\cba'\n", "");
        for p in [parse(&root(), &text).unwrap(), both(&text, "[mods.cba]\n").unwrap()] {
            assert_eq!(p.mods["cba"].path, None);
            assert_eq!(p.mods["cba"].path_file, ProjectFile::Local);
        }
    }

    #[test]
    fn cfg_01_an_unknown_mod_in_a_setup_is_refused_with_its_line() {
        let text = GOOD.replace("mods = [\"cba\"]", "mods = [\"ace\"]");
        let e = parse(&root(), &text).unwrap_err();
        assert!(
            e.message.contains("line 11") && e.message.contains("ace"),
            "{}",
            e.message
        );
    }

    #[test]
    fn cfg_01_a_value_out_of_range_is_refused() {
        let text = format!("{GOOD}start_timeout = 5\n");
        let e = parse(&root(), &text).unwrap_err();
        assert!(
            e.message.contains("start_timeout") && e.message.contains("line 12"),
            "{}",
            e.message
        );
    }

    #[test]
    fn cfg_01_an_unknown_setup_lists_the_declared_ones() {
        let p = parse(&root(), GOOD).unwrap();
        let e = p.setup("dedicated-2").unwrap_err();
        assert!(e.message.contains("sp"), "{}", e.message);
    }
}
