"""Checks that the commits of a push are in Conventional Commits form (NFR-MT-04, US-103).

    python tools/commit_check.py <base> <head>

Reads the subjects of the commits in <base>..<head> with git, skips merge commits, and exits with
code 1 naming each commit whose subject is not `<type>[(<scope>)][!]: <description>` with one of
the types of NFR-MT-04. A <base> that is empty or all zeros, as GitHub gives for the first push of
a branch, checks <head> alone. Exits 0 when every commit is in the form.
"""

import re
import subprocess
import sys

TYPES = ("feat", "fix", "perf", "refactor", "docs", "test", "build", "ci", "chore", "revert")
FORM = re.compile(r"^(?:" + "|".join(TYPES) + r")(?:\([^()\s][^()]*\))?!?: \S")
EXAMPLE = "fix(runner): name the file to change in every gap (SES-03, US-101)"


def in_form(subject):
    return FORM.match(subject) is not None


def offending(commits):
    """The commits not in the form, from (sha, parent count, subject) triples; merges are exempt."""
    return [(sha, subject) for sha, parents, subject in commits if parents < 2 and not in_form(subject)]


def report(bad):
    """The message for the commits not in the form, or None when there are none."""
    if not bad:
        return None
    lines = [f"{len(bad)} commit(s) not in Conventional Commits form (NFR-MT-04):", ""]
    lines += [f"  {sha[:7]} {subject}" for sha, subject in bad]
    lines += [
        "",
        "A commit subject has the form <type>[(<scope>)][!]: <description>, with the type one of",
        "  " + ", ".join(TYPES) + ",",
        f"as: {EXAMPLE}",
        "",
        "main is not rewritten, so release-please leaves these commits out of the release. Push a",
        "commit in the form that names the change each of them carried, so that it reaches the",
        "changelog and the version.",
    ]
    return "\n".join(lines)


def read_commits(base, head, cwd=None):
    """(sha, parent count, subject) of each commit in base..head, or of head alone with no base."""
    rng = [head, "-1"] if not base or set(base) == {"0"} else [f"{base}..{head}"]
    out = subprocess.run(
        ["git", "log", "--format=%H%x00%P%x00%s"] + rng,
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    commits = []
    for line in out.splitlines():
        if line:
            sha, parents, subject = line.split("\x00", 2)
            commits.append((sha, len(parents.split()), subject))
    return commits


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    commits = read_commits(argv[0], argv[1])
    message = report(offending(commits))
    if message:
        print(message)
        return 1
    print(f"{len(commits)} commit(s) checked, all in Conventional Commits form (NFR-MT-04).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
