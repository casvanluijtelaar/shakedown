r"""The checks of M21 Release by merge: US-102 to US-107 and the milestone's exit criteria 1 and 5.

M21 changes no code of the runner, the extension or the addon, so no check starts the game.

The `offline` checks run on this machine and write nothing outside the work folder:

- `tools/commit_check.py <base> <head>`, as `NFR-MT-04` and the gates run it, over ranges of a scratch git repository
  in the work folder (US-103).
- The tools' own tests, `python -m unittest discover -s tools -p "test_*.py"`, as the gates of `NFR-MT-03` run them
  (exit criterion 1).
- `tools/winget.py check <folder>` over the three manifests of microsoft/winget-pkgs#487410, copied from its branch
  at `5e8004e` into `engineering/acceptance/m21/winget/0.2.1/`, and over copies without the key (US-107 3).
- `tools/winget.py submit` of a pre-release version, and of a release with the token missing and refused (US-106 4,
  US-107 1 and 2). Each such run has no credential it could write with: `GH_TOKEN`, `GITHUB_TOKEN` and
  `WINGET_TOKEN` are unset or hold a token GitHub refuses, `GH_CONFIG_DIR` is an empty folder of the work folder, and
  git reads no global or system configuration, so no stored credential is reachable. The pre-release run also has
  its HTTP traffic sent to a closed port, so it passes only if it needs no network.
- The documents that say how a release is made (exit criterion 5).

The `github` checks judge, read only, what the owner's steps on GitHub leave behind (M21, "The owner's steps"). They
read GitHub with the owner's `gh` login and only with requests that change nothing (`gh api` with no field, `gh pr`,
`gh run` and `gh release` views, `gh release download`, `git clone`), and build and run what they download in the work
folder. A run without `--check` leaves them out; a `--check` value selects them, after the owner's step each names.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from .core import check

ACC = Path(__file__).resolve().parent.parent
REPO_SLUG = "casvanluijtelaar/shakedown"
FORK = "casvanluijtelaar/winget-pkgs"
WINGET_PR = 487410
PKG_DIR = "manifests/c/casvanluijtelaar/Shakedown"
MANIFESTS = ("casvanluijtelaar.Shakedown.yaml", "casvanluijtelaar.Shakedown.installer.yaml",
             "casvanluijtelaar.Shakedown.locale.en-US.yaml")
FIXTURE = ACC / "m21" / "winget" / "0.2.1"
TYPES = ("feat", "fix", "perf", "refactor", "docs", "test", "build", "ci", "chore", "revert")
HIDDEN = ("docs", "chore", "refactor", "test", "build", "ci")
SHOWN_SECTIONS = {"Features", "Bug Fixes", "Performance Improvements", "Reverts", "⚠ BREAKING CHANGES",
                  "Miscellaneous Chores"}
# The lines DST-07 lets the move of the open submission change; ReleaseNotes is a block, judged apart.
DST07_KEYS = ("PackageVersion", "ReleaseDate", "InstallerUrl", "InstallerSha256", "ReleaseNotesUrl")
REFUSED = "ghp_" + "0" * 36


def proc(argv, cwd=None, env=None, ceiling=120):
    out = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=ceiling)
    return out.returncode, out.stdout, out.stderr


def work(ctx, name):
    d = Path(ctx.work) / "m21" / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    return d


# ================================================================ the commit form (US-103)

def git(repo, *args):
    code, out, err = proc(["git", *args], cwd=repo)
    assert code == 0, f"git {' '.join(args)}: {err}"
    return out.strip()


def scratch_repo(ctx, name):
    repo = work(ctx, name)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "tester@example.invalid")
    git(repo, "config", "user.name", "tester")
    git(repo, "commit", "-q", "--allow-empty", "-m", "chore: the base of the range (M21)")
    return repo


def commit(repo, message):
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "--short", "HEAD")


def commit_check(ctx, repo, base, head="HEAD"):
    return proc([sys.executable, str(ctx.repo / "tools" / "commit_check.py"), base, head], cwd=repo)


@check("US-103 NFR-MT-04 the commit form fails a range holding commits not in the form, naming each by its short "
       "hash and subject, with the form, an example and to push a commit in the form that names the change",
       "offline")
def us103_names_each(ctx):
    repo = scratch_repo(ctx, "cc-bad")
    base = git(repo, "rev-parse", "HEAD")
    commit(repo, "fix(cli): name the file to change (US-101)")
    bad1 = commit(repo, "Fix the runner")
    commit(repo, "docs: say where the changes are (M21)")
    bad2 = commit(repo, "fix the extension: no type")
    bad3 = commit(repo, "feature: a type NFR-MT-04 does not list (M21)")
    code, out, err = commit_check(ctx, repo, base)
    text = out + err
    assert code == 1, f"exit {code}, expected 1: {text}"
    for short, subject in ((bad1, "Fix the runner"), (bad2, "fix the extension: no type"),
                           (bad3, "feature: a type NFR-MT-04 does not list (M21)")):
        assert re.search(re.escape(short[:7]) + r"\w*\s+" + re.escape(subject), text), \
            f"the message does not name {short} {subject!r}: {text}"
    for good in ("name the file to change", "say where the changes are"):
        assert not any(good in line and "(" not in line[:3] for line in text.splitlines()
                       if re.match(r"\s*[0-9a-f]{7,}\s", line)), f"a commit in the form is named: {text}"
    assert "<type>[(<scope>)][!]: <description>" in text, f"the message does not show the form: {text}"
    assert all(t in text for t in TYPES), f"the message does not list every type of NFR-MT-04: {text}"
    assert re.search(r"\b(feat|fix)(\([\w-]+\))?: \S", text.split("<description>", 1)[-1]), \
        f"the message gives no example in the form: {text}"
    assert re.search(r"not rewritten", text) and re.search(r"(?i)push\s+a\s+commit\s+in\s+the\s+form", text), \
        f"the message does not say to push a commit in the form, since main is not rewritten: {text}"


@check("US-103 NFR-MT-04 the commit form passes a range in the form with every type, a scope and a !, and a merge "
       "commit such as Merge origin/main does not fail it", "offline")
def us103_merge_and_form(ctx):
    repo = scratch_repo(ctx, "cc-good")
    base = git(repo, "rev-parse", "HEAD")
    for t in TYPES:
        commit(repo, f"{t}: a change of type {t} (M21)")
    commit(repo, "fix(runner): name the file to change in every gap (SES-03, US-101)")
    commit(repo, "feat(cli)!: a breaking change of the contract (M21)")
    commit(repo, "feat!: another breaking change (M21)\n\nBREAKING CHANGE: the result file changed.")
    git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "docs: a commit on the side branch (M21)")
    git(repo, "checkout", "-q", "main")
    commit(repo, "test: a commit on main (M21)")
    git(repo, "merge", "-q", "--no-ff", "side", "-m", "Merge origin/main")
    code, out, err = commit_check(ctx, repo, base)
    assert code == 0, f"exit {code} on a range in the form with a merge commit, expected 0: {out}{err}"


# ================================================================ the gates' tests (exit criterion 1)

@check("NFR-MT-03 M21 the tools' tests, those of tools/winget.py and tools/commit_check.py among them, pass as the "
       "gates run them", "offline")
def m21_tool_tests(ctx):
    code, out, err = proc([sys.executable, "-m", "unittest", "discover", "-s", "tools", "-p", "test_*.py", "-v"],
                          cwd=ctx.repo, ceiling=600)
    text = out + err
    assert code == 0 and re.search(r"\nOK", text), f"exit {code}: {text[-3000:]}"
    for module in ("test_winget", "test_commit_check"):
        assert re.search(rf"\({module}\.", text), f"no test of {module} ran: {text[-2000:]}"


# ================================================================ winget.py on this machine (US-106 4, US-107)

def winget_py(ctx, *args, env=None, ceiling=120):
    return proc([sys.executable, str(ctx.repo / "tools" / "winget.py"), *args], cwd=ctx.repo, env=env,
                ceiling=ceiling)


def no_credential_env(ctx, token=None, offline=False):
    """An environment in which no GitHub credential is reachable but the given token, if any."""
    d = work(ctx, "nocred")
    (d / "gh").mkdir()
    (d / "gitconfig").write_text("", encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in ("GH_TOKEN", "GITHUB_TOKEN", "WINGET_TOKEN", "GH_ENTERPRISE_TOKEN",
                                "GITHUB_ENTERPRISE_TOKEN")}
    env.update({"GH_CONFIG_DIR": str(d / "gh"), "GIT_CONFIG_GLOBAL": str(d / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GH_PROMPT_DISABLED": "1"})
    if token:
        env.update({"GH_TOKEN": token, "GITHUB_TOKEN": token, "WINGET_TOKEN": token})
    if offline:
        env.update({"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9",
                    "https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": ""})
    return env


def sha_file(ctx):
    d = work(ctx, "sha")
    f = d / "shakedown-windows-x64.zip.sha256"
    f.write_text("a" * 64 + "  shakedown-windows-x64.zip\n", encoding="utf-8")
    return f


def open_submission():
    """(head sha, title, state) of microsoft/winget-pkgs#487410, read with the owner's gh."""
    code, out, err = proc(["gh", "api", f"repos/microsoft/winget-pkgs/pulls/{WINGET_PR}"], ceiling=60)
    assert code == 0, f"gh api of #{WINGET_PR}: {err}"
    pr = json.loads(out)
    return pr["head"]["sha"], pr["title"], pr["state"]


@check("US-107 DST-02 winget.py check refuses an installer manifest without ArchiveBinariesDependOnPath: true, "
       "naming it and saying nothing was submitted, and accepts the open submission's", "offline")
def us107_check_key(ctx):
    code, out, err = winget_py(ctx, "check", str(FIXTURE))
    assert code == 0, f"the open submission's manifests: exit {code}: {out}{err}"
    for name, edit in (("nokey", lambda t: re.sub(r"ArchiveBinariesDependOnPath: true\r?\n", "", t)),
                       ("false", lambda t: t.replace("ArchiveBinariesDependOnPath: true",
                                                     "ArchiveBinariesDependOnPath: false"))):
        d = work(ctx, f"manifest-{name}")
        for f in MANIFESTS:
            text = (FIXTURE / f).read_bytes().decode("utf-8")
            (d / f).write_bytes((edit(text) if "installer" in f else text).encode("utf-8"))
        assert "ArchiveBinariesDependOnPath: true" not in (d / MANIFESTS[1]).read_text(encoding="utf-8")
        code, out, err = winget_py(ctx, "check", str(d))
        text = out + err
        assert code != 0, f"an installer manifest with the key {name}: exit 0: {text}"
        assert MANIFESTS[1] in text and "ArchiveBinariesDependOnPath" in text, \
            f"the refusal does not name the installer manifest and the key: {text}"
        assert re.search(r"(?i)nothing (was|is) submitted|submits nothing|not submitted", text), \
            f"the refusal does not say nothing was submitted: {text}"


@check("US-106 DST-07 winget.py submit of a pre-release version submits nothing, needs no token and reaches no "
       "network", "offline")
def us106_prerelease(ctx):
    env = no_credential_env(ctx, offline=True)
    code, out, err = winget_py(ctx, "submit", "--version", "0.2.4-rc.1", "--sha256-file", str(sha_file(ctx)), env=env)
    text = out + err
    assert code == 0, f"exit {code}, expected 0 for a pre-release: {text}"
    assert re.search(r"(?i)pre-release", text) and re.search(r"(?i)nothing", text), \
        f"the step does not say a pre-release submits nothing: {text}"


@check("US-107 DST-07 winget.py submit with the token missing or refused fails naming the cause, and the open "
       "submission's branch and title stay as they were", "offline")
def us107_token(ctx):
    before = open_submission()
    sha = sha_file(ctx)
    failures = []
    for label, token, cause in (("missing", None, r"(?i)GH_TOKEN|WINGET_TOKEN|token|auth"),
                                ("refused", REFUSED, r"(?i)401|bad credentials|refused|token")):
        env = no_credential_env(ctx, token=token)
        code, out, err = winget_py(ctx, "submit", "--version", "0.2.3", "--sha256-file", str(sha), env=env)
        text = out + err
        if code == 0:
            failures.append(f"token {label}: exit 0: {text}")
        elif not re.search(cause, text):
            failures.append(f"token {label}: the failure does not name the cause: {text}")
        ctx.log(f"US-107 token {label}: exit {code}: {text.strip()}")
    after = open_submission()
    assert after == before, f"#{WINGET_PR} changed: {before} became {after}"
    assert not failures, "; ".join(failures)


# ================================================================ the documents (exit criterion 5)

HAND_TAG = re.compile(r"(?i)git tag |git push [^`\n]*\bv[0-9<]|\bpush(es|ed|ing)? (the|a|its) (release )?tag"
                      r"|gh release create")


@check("M21 DST-05 DST-06 DST-07 the documents say a release is the owner's merge of the release pull request, "
       "docs/install.md says where each version's changes are, and no live document says a tag is pushed by hand",
       "offline")
def m21_documents(ctx):
    root = ctx.repo
    files = [root / "README.md", root / "CLAUDE.md", root / "engineering" / "plan" / "implementation-plan.md"]
    files += sorted((root / "docs").rglob("*.md")) + sorted((root / "engineering" / "spec").rglob("*.md"))
    hits = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        if re.search(r"(?m)^status: deprecated", text):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if HAND_TAG.search(line) and not re.search(r"(?i)\bno session\b|\bno tag pushed\b", line):
                hits.append(f"{f.relative_to(root)}:{n}: {line.strip()[:200]}")
    assert not hits, "a live document says a tag is pushed or a release made by hand: " + " | ".join(hits)
    claude = (root / "CLAUDE.md").read_text(encoding="utf-8")
    assert re.search(r"(?i)release is made only by the owner merging the release pull request", claude) and \
        all(i in claude for i in ("DST-05", "DST-07")), "CLAUDE.md's rule does not say a release is the owner's merge"
    plan = (root / "engineering" / "plan" / "implementation-plan.md").read_text(encoding="utf-8")
    rule17 = re.search(r"(?m)^17\. .*$", plan)
    assert rule17 and "merging the release pull request" in rule17.group(0) and "DST-05" in rule17.group(0), \
        f"rule 17 does not say a release is made by merging the release pull request: {rule17 and rule17.group(0)}"
    install = (root / "docs" / "install.md").read_text(encoding="utf-8")
    assert re.search(r"merging the release pull request", install), \
        "docs/install.md does not say a release is made by merging the release pull request"
    assert "CHANGELOG.md" in install and re.search(r"notes of the version's \[?GitHub release", install), \
        "docs/install.md does not say each version's changes are in CHANGELOG.md and the release's notes"
    assert (root / "CHANGELOG.md").is_file(), "docs/install.md links CHANGELOG.md, which does not exist"


# ================================================================ on GitHub, read only

def gh(*args, ceiling=120):
    code, out, err = proc(["gh", *args], ceiling=ceiling)
    assert code == 0, f"gh {' '.join(args)}: exit {code}: {err.strip()[:500]}"
    return out


def gh_json(*args, ceiling=120):
    return json.loads(gh(*args, ceiling=ceiling))


def contents(repo, path, ref):
    """A file of a repository at a ref, as stored, read through the API."""
    import base64
    data = gh_json("api", f"repos/{repo}/contents/{path}?ref={ref}")
    return base64.b64decode(data["content"]).decode("utf-8")


def release_prs(state):
    return gh_json("pr", "list", "--repo", REPO_SLUG, "--state", state, "--search", "chore: release in:title",
                   "--json", "number,title,state,labels,headRefName,mergeCommit,body,closedAt,mergedAt", "--limit", "50")


def open_release_pr():
    prs = [p for p in release_prs("open") if p["title"].startswith("chore: release ")]
    assert len(prs) == 1, f"{len(prs)} open release pull requests, expected one: {[p['title'] for p in prs]}"
    return prs[0]


def latest_release():
    return gh_json("api", f"repos/{REPO_SLUG}/releases/latest")


def last_release():
    """The release last published, a pre-release included: release-please reads the commits since its tag (DST-05),
    while releases/latest never names a pre-release."""
    rels = [r for r in gh_json("api", f"repos/{REPO_SLUG}/releases?per_page=30") if not r["draft"]]
    assert rels, "no published release"
    return max(rels, key=lambda r: r["published_at"])


def entry_lines(text):
    """The bullet lines of a changelog entry, with the markdown link targets kept."""
    return [l.strip() for l in text.splitlines() if l.strip().startswith("* ")]


def commit_message(sha):
    return gh_json("api", f"repos/{REPO_SLUG}/commits/{sha}")["commit"]["message"]


@check("US-102 DST-05 one open release pull request titled chore: release <version> raises Cargo.toml, the "
       "workspace crates in Cargo.lock and .release-please-manifest.json to it, adds its CHANGELOG.md entry after the "
       "last release, and no second one was opened", "github")
def us102_one_pr(ctx):
    pr = open_release_pr()
    m = re.fullmatch(r"chore: release (\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)", pr["title"])
    assert m, f"the title {pr['title']!r} is not chore: release <version>"
    v = m.group(1)
    # The files are judged by name only; their contents are source, judged by running cargo on the branch.
    files = {f["path"] for f in gh_json("pr", "view", str(pr["number"]), "--repo", REPO_SLUG, "--json",
                                        "files")["files"]}
    assert files >= {"Cargo.toml", "Cargo.lock", ".release-please-manifest.json", "CHANGELOG.md"}, \
        f"the pull request changes {sorted(files)}"
    heading = [l for l in pr["body"].splitlines() if l.startswith("## ")]
    assert heading and v in heading[0], f"the entry in the body is not of {v}: {heading}"
    prev = last_release()
    last = prev["tag_name"]
    assert f"compare/{last}...v{v}" in heading[0], \
        f"the entry {heading[0]!r} does not start after the last release {last} (US-104 5)"
    if prev["prerelease"]:
        # After a pre-release's release, the first commit pushed sets its plain version by Release-As (DST-05, m21-1).
        plain = last.lstrip("v").split("-", 1)[0]
        assert v == plain, f"after the pre-release {last} the release pull request proposes {v}, expected {plain}"
    unmerged = [p for p in release_prs("closed") if not p["mergedAt"] and p["title"].startswith("chore: release ")]
    assert not unmerged, f"a second release pull request was opened and closed: {[p['title'] for p in unmerged]}"
    ctx.log(f"US-102 release pull request #{pr['number']} {pr['title']}")


@check("US-102 DST-05 NFR-MT-04 the release pull request's entry lists only features, fixes, performance changes, "
       "reverts, breaking changes and the commit whose Release-As footer set the version, each with the ID its "
       "commit carries and a link to the commit", "github")
def us102_entry(ctx):
    pr = open_release_pr()
    body = pr["body"]
    sections = re.findall(r"(?m)^### (.+?)\s*$", body)
    assert sections, f"the body holds no section: {body[:1000]}"
    assert set(sections) <= SHOWN_SECTIONS, f"the entry holds sections {sections}, allowed: {sorted(SHOWN_SECTIONS)}"
    problems = []
    current = None
    for line in body.splitlines():
        h = re.match(r"^### (.+?)\s*$", line)
        if h:
            current = h.group(1)
            continue
        if not line.strip().startswith("* "):
            continue
        link = re.search(r"/commit/([0-9a-f]{7,40})", line)
        if not link:
            problems.append(f"no commit link: {line}")
            continue
        if not re.search(r"\b([A-Z]{1,4}(-[A-Z]{1,4})*-\d+|M\d+|m\d+-\d+)\b", line.split("](")[0]):
            problems.append(f"no ID: {line}")
        message = commit_message(link.group(1))
        subject_type = re.match(r"(\w+)", message).group(1).lower()
        if current == "Miscellaneous Chores":
            if not re.search(r"(?mi)^Release-As:", message):
                problems.append(f"a chore with no Release-As footer: {line}")
        elif subject_type in HIDDEN and "!" not in message.split(":", 1)[0] and "BREAKING CHANGE" not in message:
            problems.append(f"a {subject_type} commit listed under {current}: {line}")
    assert not problems, " | ".join(problems)


@check("US-102 DST-05 on the release pull request's branch every workspace crate has its version and cargo build "
       "--locked succeeds", "github")
def us102_locked(ctx):
    pr = open_release_pr()
    v = pr["title"].split()[-1]
    d = work(ctx, "release-branch")
    code, out, err = proc(["git", "clone", "-q", "--depth", "1", "--branch", pr["headRefName"],
                           f"https://github.com/{REPO_SLUG}.git", str(d / "src")], ceiling=600)
    assert code == 0, f"git clone of {pr['headRefName']}: {err}"
    env = dict(os.environ, CARGO_TARGET_DIR=str(d / "target"))
    code, out, err = proc(["cargo", "metadata", "--format-version", "1", "--no-deps", "--locked"], cwd=d / "src",
                          env=env, ceiling=600)
    assert code == 0, f"cargo metadata --locked on {pr['headRefName']}: {err[-1000:]}"
    versions = {p["name"]: p["version"] for p in json.loads(out)["packages"]}
    assert versions and set(versions.values()) == {v}, f"the workspace crates' versions are {versions}, expected {v}"
    code, out, err = proc(["cargo", "build", "--locked"], cwd=d / "src", env=env, ceiling=2400)
    assert code == 0, f"cargo build --locked on {pr['headRefName']}: exit {code}: {err[-2000:]}"


@check("US-102 DST-05 with only docs, chore, refactor, test, build and ci commits on main since the last release, no "
       "release pull request is open", "github")
def us102_none(ctx):
    last = last_release()["tag_name"]
    cmp = gh_json("api", f"repos/{REPO_SLUG}/compare/{last}...main")
    msgs = [c["commit"]["message"] for c in cmp["commits"]]
    # A commit not in the form raises nothing (DST-05); one in the form raises the version when its type is not
    # hidden, it is breaking, or it carries a Release-As footer.
    form = re.compile(rf"({'|'.join(TYPES)})(\([^)]*\))?(!)?: \S")
    shown = [m.splitlines()[0] for m in msgs if form.match(m)
             and (form.match(m).group(1) not in HIDDEN or form.match(m).group(3)
                  or re.search(r"(?m)^(Release-As|BREAKING CHANGE):", m))]
    assert not shown, (f"main holds commits since {last} that raise a version, so this check cannot judge now: "
                       f"{shown}; run it right after a push of only hidden types")
    prs = [p for p in release_prs("open") if p["title"].startswith("chore: release ")]
    assert not prs, f"a release pull request is open with only hidden commits since {last}: {[p['title'] for p in prs]}"


def runs(branch="main", limit=40):
    return gh_json("run", "list", "--repo", REPO_SLUG, "--workflow", "release.yml", "--branch", branch, "--limit",
                   str(limit), "--json", "databaseId,headSha,conclusion,status,attempt,event,createdAt")


def jobs(run_id, attempt=None):
    path = f"repos/{REPO_SLUG}/actions/runs/{run_id}" + (f"/attempts/{attempt}" if attempt else "") + "/jobs"
    return gh_json("api", path)["jobs"]


@check("US-103 NFR-MT-04 DST-05 the last push whose commit form failed failed its gates naming the commit and the "
       "form, ran no release-please, and the release pull request does not hold that commit", "github")
def us103_on_github(ctx):
    found = None
    for r in runs():
        if r["conclusion"] != "failure":
            continue
        js = jobs(r["databaseId"])
        failed = [j for j in js if j["conclusion"] == "failure" and re.search(r"(?i)commit", j["name"])]
        if failed:
            found = (r, js, failed[0])
            break
    assert found, "no run of release.yml on main failed its commit form; push a commit not in the form first"
    r, js, job = found
    log = gh("run", "view", "--repo", REPO_SLUG, "--job", str(job["id"]), "--log-failed", ceiling=300)
    named = re.findall(r"\b([0-9a-f]{7,12})\s+(\S.*)$", log, re.M)
    assert named and "Conventional Commits" in log and "<type>[(<scope>)][!]: <description>" in log, \
        f"the failed step does not name a commit and the form: {log[-2000:]}"
    rp = [j for j in js if re.search(r"(?i)release.please", j["name"])]
    assert all(j["conclusion"] in ("skipped", None) for j in rp), \
        f"release-please ran on the push that failed its commit form: {[(j['name'], j['conclusion']) for j in rp]}"
    prs = [p for p in release_prs("open") if p["title"].startswith("chore: release ")]
    for p in prs:
        for short, subject in named:
            assert short[:7] not in p["body"], f"the release pull request #{p['number']} holds {short} {subject}"
    ctx.log(f"US-103 run {r['databaseId']} named {named}")


def release_run(sha):
    found = [r for r in runs() if r["headSha"] == sha]
    assert found, f"no run of release.yml on {sha}"
    return found[-1]


@check("US-104 DST-06 DST-01 the latest release Shakedown <version> is tagged v<version> on the merge commit of its "
       "release pull request by that push's run, held its three files before it was published, and its notes are "
       "the version's CHANGELOG.md entry", "github")
def us104_release(ctx):
    rel = latest_release()
    tag = rel["tag_name"]
    v = tag[1:]
    assert rel["name"] == f"Shakedown {v}" and not rel["draft"] and not rel["prerelease"], \
        f"the latest release is {rel['name']!r}, draft {rel['draft']}, pre-release {rel['prerelease']}"
    merged = [p for p in release_prs("merged") if p["title"] == f"chore: release {v}"]
    assert len(merged) == 1, f"{len(merged)} merged release pull requests of {v}"
    merge_sha = merged[0]["mergeCommit"]["oid"]
    ref = gh_json("api", f"repos/{REPO_SLUG}/git/ref/tags/{tag}")["object"]
    tag_sha = ref["sha"] if ref["type"] == "commit" else gh_json("api", f"repos/{REPO_SLUG}/git/tags/{ref['sha']}")["object"]["sha"]
    assert tag_sha == merge_sha, f"{tag} is on {tag_sha}, the merge commit is {merge_sha}"
    run = release_run(merge_sha)
    assert run["conclusion"] == "success", f"the run {run['databaseId']} of the merge ended {run['conclusion']}"
    names = sorted(a["name"] for a in rel["assets"])
    assert names == ["install.ps1", "shakedown-windows-x64.zip", "shakedown-windows-x64.zip.sha256"], names
    late = [a["name"] for a in rel["assets"] if a["updated_at"] > rel["published_at"]]
    assert not late and rel["created_at"] <= rel["published_at"], \
        f"published {rel['published_at']} before its files were attached: {late}"
    # The release pull request's body is the version's CHANGELOG.md entry (US-102 3), so the notes are judged
    # against it; CHANGELOG.md itself is source.
    entry = entry_lines(merged[0]["body"])
    assert entry and entry == entry_lines(rel["body"]), \
        f"the notes differ from the version's entry: {entry_lines(rel['body'])} != {entry}"


@check("US-104 DST-01 shakedown version from the latest release's zip prints its version, and the zip matches its "
       ".sha256", "github")
def us104_zip(ctx):
    rel = latest_release()
    v = rel["tag_name"][1:]
    d = work(ctx, "latest")
    gh("release", "download", rel["tag_name"], "--repo", REPO_SLUG, "--dir", str(d), ceiling=600)
    import hashlib
    digest = hashlib.sha256((d / "shakedown-windows-x64.zip").read_bytes()).hexdigest()
    line = (d / "shakedown-windows-x64.zip.sha256").read_text(encoding="utf-8")
    assert line == f"{digest}  shakedown-windows-x64.zip\n" or line.strip() == f"{digest}  shakedown-windows-x64.zip", \
        f"the .sha256 {line!r} does not match the zip's {digest}"
    with zipfile.ZipFile(d / "shakedown-windows-x64.zip") as z:
        z.extractall(d / "unpacked")
    code, out, err = proc([str(d / "unpacked" / "shakedown.exe"), "version"], ceiling=60)
    assert code == 0 and v in out, f"shakedown version: exit {code}: {out}{err}"


def prereleases():
    return [r for r in gh_json("api", f"repos/{REPO_SLUG}/releases?per_page=30")
            if r["prerelease"] and r["created_at"] > "2026-12-18"]


@check("US-105 DST-06 the pre-release whose build was made to fail was published only by running its failed jobs "
       "again, as one tag and one release from one release pull request, never the latest, and winget did not run "
       "in the failed attempt", "github")
def us105_rerun(ctx):
    pre = prereleases()
    assert pre, "no pre-release since M21; the owner's step for US-105 has not run"
    rel = pre[0]
    v = rel["tag_name"][1:]
    assert not rel["draft"] and sorted(a["name"] for a in rel["assets"]) == \
        ["install.ps1", "shakedown-windows-x64.zip", "shakedown-windows-x64.zip.sha256"], \
        f"{rel['tag_name']} is a draft or lacks files: {[a['name'] for a in rel['assets']]}"
    assert latest_release()["tag_name"] != rel["tag_name"], f"releases/latest names the pre-release {v}"
    merged = [p for p in release_prs("merged") if p["title"] == f"chore: release {v}"]
    assert len(merged) == 1, f"{len(merged)} merged release pull requests of {v}"
    run = release_run(merged[0]["mergeCommit"]["oid"])
    assert run["attempt"] >= 2 and run["conclusion"] == "success", \
        f"the run {run['databaseId']} of {v}: attempt {run['attempt']}, {run['conclusion']}"
    first = jobs(run["databaseId"], 1)
    # The build is made to fail from outside, by cancelling it while it runs, so a cancelled step counts as failed.
    failed = [j for j in first if j["conclusion"] in ("failure", "cancelled")]
    assert failed, f"the first attempt of run {run['databaseId']} failed no job"
    steps = [s["name"] for j in failed for s in j.get("steps", []) if s["conclusion"] in ("failure", "cancelled")]
    assert steps, f"the failed jobs of the first attempt name no failed step: {[j['name'] for j in failed]}"
    winget = [j for j in first if re.search(r"(?i)winget", j["name"]) and j["conclusion"] not in ("skipped", None)]
    assert not winget, f"the winget job ran in the failed attempt: {[(j['name'], j['conclusion']) for j in winget]}"
    tags = gh_json("api", f"repos/{REPO_SLUG}/git/matching-refs/tags/{rel['tag_name']}")
    assert [t["ref"] for t in tags] == [f"refs/tags/{rel['tag_name']}"], f"tags of {v}: {[t['ref'] for t in tags]}"
    hits = gh_json("api", f"repos/{FORK}/commits?sha={winget_branch()}&path={PKG_DIR}/{v}")
    assert not hits, f"the pre-release {v} reached the winget fork (US-106 4): {[c['sha'] for c in hits]}"
    ctx.log(f"US-105 run {run['databaseId']}: failed steps {steps} in attempt 1")


def winget_branch():
    return gh_json("api", f"repos/microsoft/winget-pkgs/pulls/{WINGET_PR}")["head"]["ref"]


def changed_lines_ok(old, new, v):
    """The lines of a manifest that differ from the version before, outside the keys and block DST-07 names."""
    bad = []
    o, n = old.split("\r\n"), new.split("\r\n")
    if len(o) != len(n):
        return [f"{len(o)} lines became {len(n)}"]
    block = False
    for a, b in zip(o, n):
        if re.match(r"ReleaseNotes:", a):
            block = True
        elif block and not a.startswith(" "):
            block = False
        if a == b:
            continue
        if block or any(a.startswith(k + ":") and b.startswith(k + ":") for k in DST07_KEYS):
            continue
        bad.append(f"{a!r} became {b!r}")
    return bad


@check("US-106 DST-07 DST-02 the open winget submission names the latest release: one commit moved its one folder "
       "to the version, every line but those of DST-07 as before, the hash of the release's zip, its title, and "
       "winget validate passes", "github")
def us106_submission(ctx):
    rel = latest_release()
    v = rel["tag_name"][1:]
    pr = gh_json("api", f"repos/microsoft/winget-pkgs/pulls/{WINGET_PR}")
    assert pr["state"] == "open", (f"#{WINGET_PR} is {pr['state']}: the package is in microsoft/winget-pkgs, and "
                                   "the Komac route of US-106 3 is not judged by this check")
    assert pr["title"] == f"New package: casvanluijtelaar.Shakedown version {v}", f"the title is {pr['title']!r}"
    head, ref = pr["head"]["sha"], pr["head"]["ref"]
    folders = [e["name"] for e in gh_json("api", f"repos/{FORK}/contents/{PKG_DIR}?ref={head}")]
    assert folders == [v], f"the branch holds the folders {folders}, expected [{v}]"
    c = gh_json("api", f"repos/{FORK}/commits/{head}")
    parent = c["parents"][0]["sha"]
    before = [e["name"] for e in gh_json("api", f"repos/{FORK}/contents/{PKG_DIR}?ref={parent}")]
    assert len(before) == 1 and before != [v], f"the commit before {head[:7]} held {before}"
    files = sorted(f["filename"] for f in c["files"])
    expected = sorted([f"{PKG_DIR}/{v}/{m}" for m in MANIFESTS] + [f"{PKG_DIR}/{before[0]}/{m}" for m in MANIFESTS])
    assert files == expected, f"the last commit changes {files}"
    sha = gh("release", "download", rel["tag_name"], "--repo", REPO_SLUG, "--pattern", "*.sha256", "--output", "-")
    digest = sha.split()[0].upper()
    d = work(ctx, "submission")
    problems = []
    for m in MANIFESTS:
        old = contents(FORK, f"{PKG_DIR}/{before[0]}/{m}", parent)
        new = contents(FORK, f"{PKG_DIR}/{v}/{m}", head)
        (d / m).write_bytes(new.encode("utf-8"))
        problems += [f"{m}: {p}" for p in changed_lines_ok(old, new, v)]
        if "PackageVersion:" in new and f"PackageVersion: {v}\r\n" not in new:
            problems.append(f"{m}: PackageVersion is not {v}")
    inst = (d / MANIFESTS[1]).read_text(encoding="utf-8")
    if f"InstallerSha256: {digest}" not in inst:
        problems.append(f"InstallerSha256 is not the release's {digest}")
    if f"/releases/download/v{v}/shakedown-windows-x64.zip" not in inst:
        problems.append(f"InstallerUrl does not name v{v}")
    if "ArchiveBinariesDependOnPath: true" not in inst:
        problems.append("the installer manifest lacks ArchiveBinariesDependOnPath: true")
    loc = (d / MANIFESTS[2]).read_text(encoding="utf-8")
    if f"ReleaseNotesUrl: https://github.com/{REPO_SLUG}/releases/tag/v{v}" not in loc:
        problems.append(f"ReleaseNotesUrl does not name v{v}")
    assert not problems, " | ".join(problems)
    code, out, err = proc(["winget", "validate", "--manifest", str(d)], ceiling=180)
    assert code == 0, f"winget validate: exit {code}: {out}{err}"
    ctx.log(f"US-106 #{WINGET_PR} at {head[:7]} on {ref}: {v}")


@check("US-107 DST-07 a release run whose winget job failed named the cause, left the release published with its "
       "three files, and once its failed job ran again moved the submission with one commit", "github")
def us107_on_github(ctx):
    found = None
    for r in runs():
        if r["attempt"] < 2:
            continue
        first = jobs(r["databaseId"], 1)
        w = [j for j in first if re.search(r"(?i)winget", j["name"]) and j["conclusion"] == "failure"]
        if w:
            found = (r, first, w[0])
            break
    assert found, "no run of release.yml has a failed winget job that ran again; the owner's step for US-107 has not run"
    r, first, wjob = found
    others = [j for j in first if j is not wjob and j["conclusion"] not in ("success", "skipped")]
    assert not others, f"jobs other than winget failed in the first attempt: {[(j['name'], j['conclusion']) for j in others]}"
    log = gh("run", "view", "--repo", REPO_SLUG, "--job", str(wjob["id"]), "--log-failed", ceiling=300)
    assert re.search(r"(?i)WINGET_TOKEN|GH_TOKEN|401|bad credentials|token", log), \
        f"the failed winget job does not name the cause: {log[-2000:]}"
    merged = [p for p in release_prs("merged") if p["mergeCommit"] and p["mergeCommit"]["oid"] == r["headSha"]]
    assert len(merged) == 1, f"run {r['databaseId']} is not the run of a merged release pull request"
    v = merged[0]["title"].split()[-1]
    rel = gh_json("api", f"repos/{REPO_SLUG}/releases/tags/v{v}")
    assert not rel["draft"] and len(rel["assets"]) == 3, f"v{v}: draft {rel['draft']}, {len(rel['assets'])} files"
    assert r["conclusion"] == "success", f"the run {r['databaseId']} ended {r['conclusion']} after its rerun"
    hits = gh_json("api", f"repos/{FORK}/commits?sha={winget_branch()}&path={PKG_DIR}/{v}")
    assert len(hits) == 1, f"{len(hits)} commits to the fork for {v}, expected one"
