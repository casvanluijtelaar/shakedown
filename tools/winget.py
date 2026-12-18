"""Takes a published release of Shakedown to winget (DST-07, DST-02, US-106, US-107).

    python tools/winget.py submit --version <version> --sha256-file <file> [--date <YYYY-MM-DD>]
    python tools/winget.py check <folder>

submit decides the route and, for the open first submission, takes it:

- The package is in microsoft/winget-pkgs: prints `route=update` and changes nothing; the release
  workflow then writes the update with Komac, checks it with `check` and submits it.
- The package's first submission is an open pull request to microsoft/winget-pkgs from the
  owner's fork: moves it to <version> in one commit to its branch (the manifest folder takes the
  version's name; PackageVersion, ReleaseDate, InstallerUrl, InstallerSha256, the release notes and
  ReleaseNotesUrl name it, every other line as it was) and sets the pull request's title. Prints
  `route=moved`. A branch that already holds <version> gets no commit, only the title, so running
  the step again after a failure finishes it.
- Neither: prints `route=none` and that the first version is the owner's to submit with komac new.

A version with a pre-release part changes nothing (`route=none`). The route is also appended to
$GITHUB_OUTPUT when that is set. It talks to GitHub with gh, which takes its token from GH_TOKEN.

check exits with code 1 naming the installer manifest under <folder> that lacks
`ArchiveBinariesDependOnPath: true`, or saying that there is none.

Every failure exits with code 1 and names its cause, before the fork's branch or the pull request
is changed.
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.parse

IDENTIFIER = "casvanluijtelaar.Shakedown"
REPOSITORY = "casvanluijtelaar/shakedown"
UPSTREAM = "microsoft/winget-pkgs"
FOLDER = "manifests/c/casvanluijtelaar/Shakedown"
INSTALLER = f"{IDENTIFIER}.installer.yaml"
LOCALE = f"{IDENTIFIER}.locale.en-US.yaml"
VERSION_MANIFEST = f"{IDENTIFIER}.yaml"
MANIFESTS = (INSTALLER, LOCALE, VERSION_MANIFEST)
TITLE = f"New package: {IDENTIFIER} version "
ZIP_NAME = "shakedown-windows-x64.zip"

KEY = re.compile(r"^(?P<lead>\s*(?:-\s+)?)(?P<key>[A-Za-z0-9]+):(?P<value>.*?)(?P<end>\r?\n)?$")
DEPENDS_ON_PATH = re.compile(r"^\s*(?:-\s+)?ArchiveBinariesDependOnPath:\s*true\s*$", re.MULTILINE)


class Failure(Exception):
    """A cause the step fails with, said as the step prints it."""


def version_pattern(version):
    """The version as a whole, not inside a longer one: 0.2.1 matches in v0.2.1/ but not in 0.2.10."""
    return re.compile(r"(?<![\d.])" + re.escape(version) + r"(?![\d]|\.\d|-[0-9A-Za-z])")


def manifest_version(text):
    for line in text.splitlines():
        m = KEY.match(line)
        if m and m["key"] == "PackageVersion":
            return m["value"].strip()
    raise Failure(f"{VERSION_MANIFEST} has no PackageVersion")


def move_manifest(name, text, old, new, date, sha256):
    """One manifest moved from version old to new; every line not named by DST-07 kept byte for byte."""
    same = version_pattern(old)
    changed = set()
    out = []
    in_notes = False
    for line in text.splitlines(keepends=True):
        m = KEY.match(line)
        if in_notes and (not line.strip() or m is None or m["lead"]):
            out.append(same.sub(new, line))
            continue
        in_notes = False
        if m is None:
            out.append(line)
            continue
        lead, key, end = m["lead"], m["key"], m["end"] or ""
        if key == "PackageVersion":
            line = f"{lead}{key}: {new}{end}"
        elif key == "ReleaseDate":
            line = f"{lead}{key}: {date}{end}"
        elif key == "InstallerSha256":
            line = f"{lead}{key}: {sha256.upper()}{end}"
        elif key in ("InstallerUrl", "ReleaseNotesUrl", "ReleaseNotes"):
            line = same.sub(new, line)
            in_notes = key == "ReleaseNotes"
        else:
            out.append(line)
            continue
        changed.add(key)
        out.append(line)
    want = {
        INSTALLER: {"PackageVersion", "ReleaseDate", "InstallerUrl", "InstallerSha256"},
        LOCALE: {"PackageVersion", "ReleaseNotes", "ReleaseNotesUrl"},
        VERSION_MANIFEST: {"PackageVersion"},
    }[name]
    missing = sorted(want - changed)
    if missing:
        raise Failure(f"{name} has no {', '.join(missing)}, so it cannot be moved to {new}")
    return "".join(out)


def move_manifests(files, new, date, sha256):
    """The three manifests of the new version from the three of whatever version they hold."""
    absent = [n for n in MANIFESTS if n not in files]
    if absent:
        raise Failure(f"the submission lacks {', '.join(absent)}")
    old = manifest_version(files[VERSION_MANIFEST])
    return old, {n: move_manifest(n, files[n], old, new, date, sha256) for n in MANIFESTS}


def read_sha256(path):
    """The hash of the release's zip from its .sha256 line (DST-01)."""
    with open(path, encoding="utf-8") as f:
        parts = f.read().split()
    if len(parts) != 2 or parts[1] != ZIP_NAME or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
        raise Failure(f"{path} is not one line of a SHA-256 and {ZIP_NAME}")
    return parts[0]


def depends_on_path(text):
    return DEPENDS_ON_PATH.search(text) is not None


def check_folder(folder):
    """None when the installer manifest under folder holds ArchiveBinariesDependOnPath: true, else why not."""
    found = [
        os.path.join(d, f) for d, _, names in os.walk(folder) for f in names if f.endswith(".installer.yaml")
    ]
    if not found:
        return f"no installer manifest under {folder}; nothing was submitted"
    for path in found:
        with open(path, encoding="utf-8") as f:
            if not depends_on_path(f.read()):
                return f"{path} lacks ArchiveBinariesDependOnPath: true (DST-02); nothing was submitted"
    return None


# GitHub, through gh. Each function takes gh(args, input=None) -> bytes, which raises Failure.


def run_gh(args, input=None):
    done = subprocess.run(["gh", *args], input=input, capture_output=True)
    if done.returncode != 0:
        raise Failure(f"gh {' '.join(args[:2])} failed: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def gh_json(gh, args, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    extra = [] if body is None else ["--input", "-"]
    return json.loads(gh(["api", *args, *extra], data) or b"null")


def in_winget_pkgs(gh):
    """Whether the package's folder is in microsoft/winget-pkgs; any answer but found or 404 fails."""
    try:
        gh(["api", f"repos/{UPSTREAM}/contents/{FOLDER}", "--silent"])
        return True
    except Failure as e:
        if "HTTP 404" in str(e):
            return False
        raise


def open_submission(gh):
    """The open first submission as (number, fork owner, fork repository, branch), or None."""
    owner = REPOSITORY.split("/")[0]
    found = json.loads(
        gh([
            "pr", "list", "--repo", UPSTREAM, "--state", "open", "--author", owner,
            "--search", f"{IDENTIFIER} in:title", "--json", "number,title,headRefName,headRepositoryOwner,headRepository",
        ])
    )
    found = [p for p in found if p["title"].startswith(TITLE)]
    if not found:
        return None
    if len(found) > 1:
        raise Failure("more than one open first submission: " + ", ".join(f"#{p['number']}" for p in found))
    p = found[0]
    return p["number"], p["headRepositoryOwner"]["login"], p["headRepository"]["name"], p["headRefName"]


def read_branch(gh, fork, branch):
    """The version folder on the branch and its three manifests, as text with their line ends."""
    ref = urllib.parse.quote(branch, safe="")
    entries = gh_json(gh, [f"repos/{fork}/contents/{FOLDER}?ref={ref}"])
    folders = [e["name"] for e in entries if e["type"] == "dir"]
    if len(folders) != 1:
        raise Failure(f"{fork} {branch} holds {len(folders)} version folders under {FOLDER}, not one")
    files = {}
    for name in MANIFESTS:
        raw = gh(["api", "-H", "Accept: application/vnd.github.raw", f"repos/{fork}/contents/{FOLDER}/{folders[0]}/{name}?ref={ref}"])
        files[name] = raw.decode("utf-8")
    return folders[0], files


def commit_move(gh, fork, branch, old_folder, new, files):
    """One commit to the branch: the new version's folder written and the old one removed."""
    ref = urllib.parse.quote(branch, safe="")
    head = gh_json(gh, [f"repos/{fork}/git/ref/heads/{ref}"])["object"]["sha"]
    tree = gh_json(gh, [f"repos/{fork}/git/commits/{head}"])["tree"]["sha"]
    entries = [{"path": f"{FOLDER}/{new}/{n}", "mode": "100644", "type": "blob", "content": files[n]} for n in MANIFESTS]
    entries += [{"path": f"{FOLDER}/{old_folder}/{n}", "mode": "100644", "type": "blob", "sha": None} for n in MANIFESTS]
    new_tree = gh_json(gh, ["-X", "POST", f"repos/{fork}/git/trees"], {"base_tree": tree, "tree": entries})["sha"]
    commit = gh_json(
        gh, ["-X", "POST", f"repos/{fork}/git/commits"],
        {"message": f"Update {IDENTIFIER} to {new}", "tree": new_tree, "parents": [head]},
    )["sha"]
    gh_json(gh, ["-X", "PATCH", f"repos/{fork}/git/refs/heads/{ref}"], {"sha": commit, "force": False})
    return commit


def submit(gh, version, sha256, date, say=print):
    """The route taken for version: 'update', 'moved' or 'none'."""
    if "-" in version:
        say(f"{version} is a pre-release, which winget is never given (DST-07); nothing was submitted.")
        return "none"
    if in_winget_pkgs(gh):
        say(f"{IDENTIFIER} is in {UPSTREAM}: the update is written with Komac.")
        return "update"
    pr = open_submission(gh)
    if pr is None:
        say(
            f"{IDENTIFIER} is not in {UPSTREAM} and has no open first submission, so nothing was submitted. "
            "The first version is the owner's to submit with komac new (DST-02)."
        )
        return "none"
    number, owner, name, branch = pr
    fork = f"{owner}/{name}"
    folder, files = read_branch(gh, fork, branch)
    if folder == version and manifest_version(files[VERSION_MANIFEST]) == version:
        say(f"{fork} {branch} already holds {version}; no commit.")
    else:
        _, moved = move_manifests(files, version, date, sha256)
        commit = commit_move(gh, fork, branch, folder, version, moved)
        say(f"Moved {UPSTREAM}#{number} from {folder} to {version} in {fork}@{commit[:7]}.")
    gh_json(gh, ["-X", "PATCH", f"repos/{UPSTREAM}/pulls/{number}"], {"title": f"{TITLE}{version}"})
    say(f"{UPSTREAM}#{number} is titled '{TITLE}{version}'.")
    return "moved"


def main(argv):
    parser = argparse.ArgumentParser(prog="winget.py")
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("submit")
    s.add_argument("--version", required=True)
    s.add_argument("--sha256-file", required=True)
    s.add_argument("--date", default=datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    c = sub.add_parser("check")
    c.add_argument("folder")
    args = parser.parse_args(argv)
    prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") else "winget: "
    try:
        if args.command == "check":
            reason = check_folder(args.folder)
            if reason:
                raise Failure(reason)
            print(f"The installer manifest under {args.folder} holds ArchiveBinariesDependOnPath: true.")
            return 0
        route = submit(run_gh, args.version, read_sha256(args.sha256_file), args.date)
    except Failure as e:
        print(f"{prefix}{e}")
        return 1
    print(f"route={route}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"route={route}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
