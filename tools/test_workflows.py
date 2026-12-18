"""Tests of the release's shape in .github/workflows/ and release-please's config (DST-05 to DST-07,
NFR-MT-03, NFR-MT-04, Q-REL-01). Run: python -m unittest discover -s tools -p "test_*.py"

What the workflows do on GitHub is proven by M21's demo; these tests hold the structure that the
demo relies on, so that an edit that breaks it fails the gates first. Needs PyYAML.
"""

import json
import os
import re
import tomllib
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")


def load(name):
    with open(os.path.join(WORKFLOWS, name), encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    doc["on"] = doc.pop(True, doc.get("on"))  # YAML 1.1 reads the key on as true
    return doc


def steps_text(job):
    return "\n".join(str(s.get("run", "")) + str(s.get("uses", "")) for s in job.get("steps", []))


class Workflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ci = load("ci.yml")
        cls.release = load("release.yml")

    def test_every_action_is_pinned_to_a_commit(self):
        for name in os.listdir(WORKFLOWS):
            with open(os.path.join(WORKFLOWS, name), encoding="utf-8") as f:
                for line in f:
                    m = re.search(r"uses:\s*(\S+)", line)
                    if m and not m[1].startswith("./"):
                        self.assertRegex(m[1], r"@[0-9a-f]{40}$", f"{name}: {line.strip()}")

    def test_nfr_mt_03_ci_runs_on_pull_requests_and_is_callable_with_a_ref(self):
        self.assertIn("pull_request", self.ci["on"])
        self.assertIn("ref", self.ci["on"]["workflow_call"]["inputs"])
        self.assertNotIn("push", self.ci["on"])  # a push to main runs the gates once, in release.yml

    def test_nfr_mt_04_the_gates_check_the_commits_form(self):
        job = self.ci["jobs"]["commits"]
        self.assertIn("tools/commit_check.py", steps_text(job))
        self.assertEqual(job["steps"][0]["with"]["fetch-depth"], 0)

    def test_nfr_mt_03_the_python_tests_run_in_the_gates(self):
        self.assertIn('unittest discover -s tools -p "test_*.py"', steps_text(self.ci["jobs"]["rust"]))
        self.assertIn("PyYAML", steps_text(self.ci["jobs"]["rust"]))

    def test_dst05_release_runs_on_push_to_main_with_read_by_default(self):
        self.assertEqual(self.release["on"], {"push": {"branches": ["main"]}})
        self.assertEqual(self.release["permissions"], {"contents": "read"})

    def test_dst05_release_please_runs_after_the_gates_with_write_in_its_job_alone(self):
        jobs = self.release["jobs"]
        self.assertEqual(jobs["gates"]["uses"], "./.github/workflows/ci.yml")
        rp = jobs["release-please"]
        self.assertEqual(rp["needs"], "gates")
        self.assertEqual(rp["permissions"], {"contents": "write", "pull-requests": "write"})
        for name, job in jobs.items():
            if name != "release-please":
                self.assertNotIn("pull-requests", job.get("permissions", {}), name)
        self.assertFalse(rp["concurrency"]["cancel-in-progress"])

    def test_q_rel_01_the_token_is_named_in_one_place(self):
        with open(os.path.join(WORKFLOWS, "release.yml"), encoding="utf-8") as f:
            text = f.read()
        step = self.release["jobs"]["release-please"]["steps"][0]
        self.assertEqual(step["with"]["token"], "${{ secrets.GITHUB_TOKEN }}")
        self.assertEqual(text.count("token:"), 1)

    def test_dst06_the_build_runs_on_the_tagged_commit_after_its_gates(self):
        jobs = self.release["jobs"]
        tagged = jobs["gates-tagged"]
        self.assertEqual(tagged["uses"], "./.github/workflows/ci.yml")
        self.assertIn("outputs.sha != github.sha", tagged["if"])
        build = jobs["build"]
        self.assertEqual(build["needs"], ["release-please", "gates-tagged"])
        self.assertIn("release_created == 'true'", build["if"])
        self.assertIn("needs.gates-tagged.result == 'success'", build["if"])
        self.assertEqual(build["steps"][0]["with"]["ref"], "${{ needs.release-please.outputs.sha }}")

    def test_dst06_the_tag_is_checked_before_the_build_and_the_draft_is_published_last(self):
        names = [s.get("name", s.get("uses", s.get("run", ""))) for s in self.release["jobs"]["build"]["steps"]]
        order = [
            names.index("Check the tag against the workspace version"),
            names.index("Build and package"),
            names.index("Attach the files to the draft release"),
            names.index("Publish the release"),
        ]
        self.assertEqual(order, sorted(order))
        text = steps_text(self.release["jobs"]["build"])
        self.assertIn("--draft=false", text)
        self.assertIn("--prerelease", text)
        self.assertIn("--clobber", text)  # a rerun of the failed job attaches again

    def test_dst07_winget_follows_a_published_release_and_never_a_pre_release(self):
        job = self.release["jobs"]["winget"]
        self.assertEqual(job["needs"], ["release-please", "build"])
        self.assertIn("needs.build.result == 'success'", job["if"])
        self.assertIn("!contains(needs.release-please.outputs.tag_name, '-')", job["if"])
        self.assertNotIn("permissions", job)  # the workflow's read; the fork is written with WINGET_TOKEN
        text = steps_text(job)
        self.assertIn("tools/winget.py submit", text)
        self.assertIn("tools/winget.py check komac-out", text)
        self.assertLess(text.index("--exit --output komac-out"), text.index("winget.py check"))
        self.assertLess(text.index("winget.py check"), text.index("submit komac-out"))


class ReleasePleaseConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "release-please-config.json"), encoding="utf-8") as f:
            cls.config = json.load(f)
        with open(os.path.join(ROOT, ".release-please-manifest.json"), encoding="utf-8") as f:
            cls.manifest = json.load(f)

    def test_dst05_the_config_of_spk_25(self):
        c = self.config
        self.assertEqual(c["release-type"], "simple")
        self.assertFalse(c["include-component-in-tag"])
        self.assertTrue(c["include-v-in-tag"])
        self.assertTrue(c["bump-minor-pre-major"])
        self.assertTrue(c["bump-patch-for-minor-pre-major"])
        self.assertTrue(c["draft"])
        self.assertTrue(c["force-tag-creation"])
        self.assertEqual(c["pull-request-title-pattern"], "chore: release ${version}")

    def test_dst05_the_extra_files_name_every_workspace_crate(self):
        with open(os.path.join(ROOT, "Cargo.toml"), "rb") as f:
            members = tomllib.load(f)["workspace"]["members"]
        names = set()
        for member in members:
            with open(os.path.join(ROOT, member, "Cargo.toml"), "rb") as f:
                names.add(tomllib.load(f)["package"]["name"])
        files = {e["path"]: e for e in self.config["packages"]["."]["extra-files"]}
        self.assertEqual(files["Cargo.toml"]["jsonpath"], "$.workspace.package.version")
        lock = files["Cargo.lock"]["jsonpath"]
        self.assertEqual(set(re.findall(r"@\.name\.value=='([^']+)'", lock)), names)

    def test_dst05_the_manifest_holds_the_workspace_version(self):
        with open(os.path.join(ROOT, "Cargo.toml"), "rb") as f:
            version = tomllib.load(f)["workspace"]["package"]["version"]
        self.assertEqual(self.manifest, {".": version})


if __name__ == "__main__":
    unittest.main()
