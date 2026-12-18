"""Tests of tools/commit_check.py (NFR-MT-04, US-103). Run: python -m unittest discover -s tools -p "test_*.py"

The range tests make a scratch git repository, so they need git.
"""

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commit_check  # noqa: E402


class NFRMT04Form(unittest.TestCase):
    def test_nfr_mt_04_subjects_in_the_form(self):
        for subject in [
            "fix(runner): name the file to change in every gap (SES-03, US-101)",
            "feat: read shakedown.local.toml (CFG-03)",
            "feat(cli)!: rename run --each-setup (RUN-07)",
            "docs(plan): plan M21 (CR-71)",
            "chore: release 0.2.3 (#12)",
            "revert: feat(cli): drop the flag (US-101)",
            "build(release-please): raise the action",
        ]:
            self.assertTrue(commit_check.in_form(subject), subject)

    def test_nfr_mt_04_subjects_not_in_the_form(self):
        for subject in [
            "Close M20 One project file, many machines, version 0.2.2",
            "Fix the runner",
            "fix:no space",
            "fix : space before the colon",
            "fix(): empty scope",
            "feature: not a type",
            "style: not one of the types of NFR-MT-04",
            "fix(runner):",
        ]:
            self.assertFalse(commit_check.in_form(subject), subject)

    def test_us_103_merge_commits_are_exempt(self):
        bad = commit_check.offending([("a" * 40, 2, "Merge origin/main"), ("b" * 40, 1, "Fix it")])
        self.assertEqual(bad, [("b" * 40, "Fix it")])

    def test_us_103_report_names_each_commit_the_form_an_example_and_what_to_do(self):
        text = commit_check.report([("1234567890" + "0" * 30, "Fix it"), ("abcdef0123" + "0" * 30, "Close M20")])
        self.assertIn("1234567 Fix it", text)
        self.assertIn("abcdef0 Close M20", text)
        self.assertIn("<type>[(<scope>)][!]: <description>", text)
        self.assertIn(commit_check.EXAMPLE, text)
        self.assertIn("main is not rewritten", text)
        self.assertIn("Push a", text)
        self.assertIsNone(commit_check.report([]))


class US103Range(unittest.TestCase):
    """The gate over a range of real commits: what the gates run on a push."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.git("config", "commit.gpgsign", "false")
        self.base = self.commit("chore: start (M21)")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, message):
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def check(self, base, head):
        commits = commit_check.read_commits(base, head, cwd=self.repo)
        return commits, commit_check.offending(commits)

    def test_us_103_a_range_in_the_form_passes(self):
        self.commit("fix(cli): name the gap (US-101)")
        head = self.commit("feat(runner): read the local file (CFG-03)")
        commits, bad = self.check(self.base, head)
        self.assertEqual(len(commits), 2)
        self.assertEqual(bad, [])

    def test_us_103_a_range_holding_a_commit_not_in_the_form_fails_naming_it(self):
        self.commit("fix(cli): name the gap (US-101)")
        wrong = self.commit("Fix the runner")
        head = self.commit("docs: say so (US-103)")
        _, bad = self.check(self.base, head)
        self.assertEqual(bad, [(wrong, "Fix the runner")])
        self.assertIn(f"{wrong[:7]} Fix the runner", commit_check.report(bad))

    def test_us_103_a_merge_commit_in_the_range_does_not_fail(self):
        self.git("checkout", "-q", "-b", "side")
        self.commit("fix(cli): on the side (US-101)")
        self.git("checkout", "-q", "main")
        self.commit("feat(runner): on main (CFG-03)")
        self.git("merge", "-q", "--no-ff", "-m", "Merge origin/main", "side")
        head = self.git("rev-parse", "HEAD")
        commits, bad = self.check(self.base, head)
        self.assertEqual(len(commits), 3)
        self.assertEqual(bad, [])

    def test_us_103_no_base_checks_the_head_alone(self):
        self.commit("Not in the form")
        head = self.commit("fix: in the form (US-103)")
        commits, bad = self.check("0" * 40, head)
        self.assertEqual([c[0] for c in commits], [head])
        self.assertEqual(bad, [])

    def test_us_103_the_command_exits_1_on_a_bad_range_and_0_on_a_good_one(self):
        good = self.commit("fix: in the form (US-103)")
        bad = self.commit("Not in the form")
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commit_check.py")
        run = lambda b, h: subprocess.run([sys.executable, script, b, h], cwd=self.repo, capture_output=True, text=True)  # noqa: E731
        self.assertEqual(run(self.base, good).returncode, 0)
        failed = run(self.base, bad)
        self.assertEqual(failed.returncode, 1)
        self.assertIn(f"{bad[:7]} Not in the form", failed.stdout)


if __name__ == "__main__":
    unittest.main()
