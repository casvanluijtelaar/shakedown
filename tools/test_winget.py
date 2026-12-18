"""Tests of tools/winget.py (DST-07, DST-02, US-106, US-107). Run: python -m unittest discover -s tools -p "test_*.py"

The manifests in testdata/winget/0.2.1/ are copied byte for byte, CRLF line ends included, from the
branch of microsoft/winget-pkgs#487410 at 5e8004e of casvanluijtelaar/winget-pkgs. GitHub is a fake:
nothing here talks to it.
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import winget  # noqa: E402

FIXTURE = os.path.join(HERE, "testdata", "winget", "0.2.1")
SHA = "0123456789abcdef" * 4
DATE = "2026-12-18"


def fixture():
    files = {}
    for name in winget.MANIFESTS:
        with open(os.path.join(FIXTURE, name), "rb") as f:
            files[name] = f.read().decode("utf-8")
    return files


def changed_lines(before, after):
    a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
    assert len(a) == len(b), "a moved manifest keeps its number of lines"
    return {x: y for x, y in zip(a, b) if x != y}


class DST07Move(unittest.TestCase):
    def setUp(self):
        self.before = fixture()
        self.old, self.after = winget.move_manifests(self.before, "0.2.3", DATE, SHA)

    def test_dst07_the_fixture_is_the_open_submission_at_0_2_1_with_crlf(self):
        self.assertEqual(self.old, "0.2.1")
        for text in self.before.values():
            self.assertIn("\r\n", text)

    def test_us_106_installer_changes_the_named_fields_and_nothing_else(self):
        diff = changed_lines(self.before[winget.INSTALLER], self.after[winget.INSTALLER])
        self.assertEqual(
            sorted(diff.values()),
            sorted([
                "PackageVersion: 0.2.3\r\n",
                "ReleaseDate: 2026-12-18\r\n",
                "  InstallerUrl: https://github.com/casvanluijtelaar/shakedown/releases/download/v0.2.3/shakedown-windows-x64.zip\r\n",
                f"  InstallerSha256: {SHA.upper()}\r\n",
            ]),
        )
        self.assertTrue(winget.depends_on_path(self.after[winget.INSTALLER]))

    def test_us_106_locale_changes_the_version_the_notes_and_their_url_and_nothing_else(self):
        diff = changed_lines(self.before[winget.LOCALE], self.after[winget.LOCALE])
        self.assertEqual(
            sorted(diff.values()),
            sorted([
                "PackageVersion: 0.2.3\r\n",
                "  Shakedown 0.2.3 for 64-bit Windows. Install it with:\r\n",
                "  irm https://github.com/casvanluijtelaar/shakedown/releases/download/v0.2.3/install.ps1 | iex\r\n",
                "ReleaseNotesUrl: https://github.com/casvanluijtelaar/shakedown/releases/tag/v0.2.3\r\n",
            ]),
        )

    def test_us_106_version_manifest_changes_only_its_version(self):
        diff = changed_lines(self.before[winget.VERSION_MANIFEST], self.after[winget.VERSION_MANIFEST])
        self.assertEqual(list(diff.values()), ["PackageVersion: 0.2.3\r\n"])

    def test_us_106_moving_again_from_any_version_gives_the_same(self):
        _, mid = winget.move_manifests(self.before, "0.2.2", "2026-12-17", "f" * 64)
        old, again = winget.move_manifests(mid, "0.2.3", DATE, SHA)
        self.assertEqual(old, "0.2.2")
        self.assertEqual(again, self.after)

    def test_dst07_a_version_inside_a_longer_one_is_kept(self):
        pattern = winget.version_pattern("0.2.1")
        self.assertEqual(pattern.sub("0.2.3", "v0.2.1/ 0.2.10 0.2.1. 10.2.1 0.2.1-rc.1"), "v0.2.3/ 0.2.10 0.2.3. 10.2.1 0.2.1-rc.1")

    def test_us_107_a_manifest_without_a_named_field_fails_naming_it(self):
        files = dict(self.before)
        files[winget.INSTALLER] = files[winget.INSTALLER].replace("ReleaseDate: 2026-12-03\r\n", "")
        with self.assertRaises(winget.Failure) as e:
            winget.move_manifests(files, "0.2.3", DATE, SHA)
        self.assertIn("ReleaseDate", str(e.exception))
        self.assertIn(winget.INSTALLER, str(e.exception))

    def test_us_107_a_missing_manifest_fails_naming_it(self):
        files = dict(self.before)
        del files[winget.LOCALE]
        with self.assertRaisesRegex(winget.Failure, "locale"):
            winget.move_manifests(files, "0.2.3", DATE, SHA)


class DST02Check(unittest.TestCase):
    def write(self, d, text):
        path = os.path.join(d, "manifests", "c", "casvanluijtelaar", "Shakedown", "0.2.3")
        os.makedirs(path)
        with open(os.path.join(path, winget.INSTALLER), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def test_dst02_the_installer_manifest_with_depends_on_path_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, fixture()[winget.INSTALLER])
            self.assertIsNone(winget.check_folder(d))

    def test_dst02_depends_on_path_under_an_installer_passes(self):
        self.assertTrue(winget.depends_on_path("Installers:\n- Architecture: x64\n  ArchiveBinariesDependOnPath: true\n"))

    def test_us_107_the_installer_manifest_without_it_fails_naming_it(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, fixture()[winget.INSTALLER].replace("ArchiveBinariesDependOnPath: true\r\n", ""))
            reason = winget.check_folder(d)
            self.assertIn(winget.INSTALLER, reason)
            self.assertIn("ArchiveBinariesDependOnPath", reason)
            self.assertIn("nothing was submitted", reason)
            self.assertEqual(self.main_quiet(["check", d]), 1)

    def test_us_107_depends_on_path_false_fails(self):
        self.assertFalse(winget.depends_on_path("ArchiveBinariesDependOnPath: false\n"))

    def test_us_107_no_installer_manifest_fails(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no installer manifest", winget.check_folder(d))

    def main_quiet(self, argv):
        with redirect_stdout(io.StringIO()):
            return winget.main(argv)


class DST01Sha256(unittest.TestCase):
    def test_dst07_the_hash_is_read_from_the_release_sha256_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.sha256")
            with open(path, "w") as f:
                f.write(f"{SHA}  shakedown-windows-x64.zip\n")
            self.assertEqual(winget.read_sha256(path), SHA)
            with open(path, "w") as f:
                f.write("not a hash\n")
            with self.assertRaises(winget.Failure):
                winget.read_sha256(path)


class FakeGitHub:
    """gh as the winget step calls it, over the open submission's branch at a version."""

    def __init__(self, in_upstream=False, prs=None, folder="0.2.1", files=None, fail_on=None):
        self.in_upstream = in_upstream
        self.prs = prs if prs is not None else [self.pr()]
        self.folder = folder
        self.files = files if files is not None else fixture()
        self.fail_on = fail_on
        self.calls = []
        self.writes = []

    @staticmethod
    def pr(number=487410, title="New package: casvanluijtelaar.Shakedown version 0.2.1"):
        return {
            "number": number, "title": title,
            "headRefName": "casvanluijtelaar.Shakedown-0.2.0-D4CAA3199CF845C2935DA2D289F54935",
            "headRepositoryOwner": {"login": "casvanluijtelaar"}, "headRepository": {"name": "winget-pkgs"},
        }

    def __call__(self, args, input=None):
        self.calls.append(args)
        joined = " ".join(args)
        if self.fail_on and self.fail_on in joined:
            raise winget.Failure(f"gh {' '.join(args[:2])} failed: HTTP 401: Bad credentials")
        body = json.loads(input) if input else None
        if "-X" in args:
            self.writes.append((args[args.index("-X") + 1], args[args.index("-X") + 2], body))
        if joined.startswith(f"api repos/{winget.UPSTREAM}/contents/"):
            if self.in_upstream:
                return b""
            raise winget.Failure("gh api repos/microsoft/winget-pkgs/contents/... failed: Not Found (HTTP 404)")
        if args[:2] == ["pr", "list"]:
            return json.dumps(self.prs).encode()
        if "Accept: application/vnd.github.raw" in args:
            name = args[-1].split("?")[0].rsplit("/", 1)[1]
            return self.files[name].encode("utf-8")
        if "/contents/" in joined:
            return json.dumps([{"name": self.folder, "type": "dir"}]).encode()
        if "/git/ref/heads/" in joined:
            return json.dumps({"object": {"sha": "head0"}}).encode()
        if "/git/commits/head0" in joined:
            return json.dumps({"tree": {"sha": "tree0"}}).encode()
        if joined.endswith("/git/trees --input -"):
            return json.dumps({"sha": "tree1"}).encode()
        if joined.endswith("/git/commits --input -"):
            return json.dumps({"sha": "commit1" + "0" * 33}).encode()
        if "/git/refs/heads/" in joined or "/pulls/" in joined:
            return b"{}"
        raise AssertionError(f"unexpected gh call: {joined}")


class US106Submit(unittest.TestCase):
    def submit(self, gh, version="0.2.3"):
        said = []
        return winget.submit(gh, version, SHA, DATE, say=said.append), said

    def test_us_106_the_open_submission_moves_in_one_commit_and_is_retitled(self):
        gh = FakeGitHub()
        route, _ = self.submit(gh)
        self.assertEqual(route, "moved")
        methods = [(m, p) for m, p, _ in gh.writes]
        fork = "repos/casvanluijtelaar/winget-pkgs"
        self.assertEqual(methods, [
            ("POST", f"{fork}/git/trees"),
            ("POST", f"{fork}/git/commits"),
            ("PATCH", f"{fork}/git/refs/heads/casvanluijtelaar.Shakedown-0.2.0-D4CAA3199CF845C2935DA2D289F54935"),
            ("PATCH", "repos/microsoft/winget-pkgs/pulls/487410"),
        ])
        tree = gh.writes[0][2]
        self.assertEqual(tree["base_tree"], "tree0")
        added = {e["path"]: e["content"] for e in tree["tree"] if e.get("content") is not None}
        removed = {e["path"] for e in tree["tree"] if "sha" in e and e["sha"] is None}
        self.assertEqual(set(added), {f"{winget.FOLDER}/0.2.3/{n}" for n in winget.MANIFESTS})
        self.assertEqual(removed, {f"{winget.FOLDER}/0.2.1/{n}" for n in winget.MANIFESTS})
        _, want = winget.move_manifests(fixture(), "0.2.3", DATE, SHA)
        self.assertEqual(added[f"{winget.FOLDER}/0.2.3/{winget.INSTALLER}"], want[winget.INSTALLER])
        self.assertEqual(gh.writes[1][2]["parents"], ["head0"])
        self.assertEqual(gh.writes[2][2], {"sha": "commit1" + "0" * 33, "force": False})
        self.assertEqual(gh.writes[3][2], {"title": "New package: casvanluijtelaar.Shakedown version 0.2.3"})

    def test_us_107_run_again_on_a_branch_already_moved_only_sets_the_title(self):
        _, moved = winget.move_manifests(fixture(), "0.2.3", DATE, SHA)
        gh = FakeGitHub(folder="0.2.3", files=moved)
        route, said = self.submit(gh)
        self.assertEqual(route, "moved")
        self.assertEqual([(m, p) for m, p, _ in gh.writes], [("PATCH", "repos/microsoft/winget-pkgs/pulls/487410")])
        self.assertIn("no commit", said[0])

    def test_us_106_a_package_in_winget_pkgs_takes_the_komac_route_and_writes_nothing(self):
        gh = FakeGitHub(in_upstream=True)
        route, _ = self.submit(gh)
        self.assertEqual(route, "update")
        self.assertEqual(gh.writes, [])

    def test_dst07_neither_submits_nothing_and_says_it_is_the_owners(self):
        gh = FakeGitHub(prs=[FakeGitHub.pr(title="New package: someone.Else version 1.0")])
        route, said = self.submit(gh)
        self.assertEqual(route, "none")
        self.assertEqual(gh.writes, [])
        self.assertIn("komac new", said[0])

    def test_us_106_a_pre_release_changes_nothing_on_winget(self):
        gh = FakeGitHub()
        route, _ = self.submit(gh, "0.2.4-rc.1")
        self.assertEqual(route, "none")
        self.assertEqual(gh.calls, [])

    def test_us_107_a_refused_token_fails_naming_the_cause_and_changes_nothing(self):
        gh = FakeGitHub(fail_on="git/trees")
        with self.assertRaisesRegex(winget.Failure, "Bad credentials"):
            self.submit(gh)
        self.assertEqual([p for _, p, _ in gh.writes], [])

    def test_us_107_a_refused_ref_update_leaves_the_pull_request_title(self):
        gh = FakeGitHub(fail_on="git/refs/heads")
        with self.assertRaises(winget.Failure):
            self.submit(gh)
        self.assertNotIn("PATCH", [m for m, p, _ in gh.writes if "pulls" in p])

    def test_us_107_an_error_other_than_not_found_from_winget_pkgs_fails(self):
        gh = FakeGitHub(fail_on=f"repos/{winget.UPSTREAM}/contents")
        with self.assertRaisesRegex(winget.Failure, "Bad credentials"):
            self.submit(gh)

    def test_us_107_two_open_submissions_fail_naming_both(self):
        gh = FakeGitHub(prs=[FakeGitHub.pr(1), FakeGitHub.pr(2)])
        with self.assertRaisesRegex(winget.Failure, "#1, #2"):
            self.submit(gh)
        self.assertEqual(gh.writes, [])


if __name__ == "__main__":
    unittest.main()
