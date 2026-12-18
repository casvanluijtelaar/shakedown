---
type: Research
title: "Spike SPK-25: releasing with release-please"
description: "How release-please 17.13.0 and its action 5.0.3 fit this repository: release type rust fails on a workspace whose crates inherit their version, release type simple with two toml extra-files raises the workspace version in Cargo.toml and Cargo.lock so that cargo --locked accepts them, a dry run against the repository finds v0.2.2 as the last release, skips the commits before Conventional Commits and proposes 0.2.3, 0.3.0 for a breaking change or a Release-As footer and nothing for docs and chores; and, from the action's own documentation and source, why the build must run in the same workflow when GITHUB_TOKEN creates the tag, which repository setting the release pull request needs, and how the open first winget submission and later komac update fit in."
status: draft
generated: { by: "claude-code/developer", at: 2026-12-18T03:30:19-08:00 }
sources:
  - { id: owner, resource: "the owner's request of 2026-12-18: spike release-please and automate every release step with it as a milestone; every push to main goes into release-please, merging its pull request creates and publishes everything; Conventional Commits in every document; the milestone goes ahead of FLT-01", read: 2026-12-18 }
  - { id: versions, resource: "gh release list for googleapis/release-please (v17.13.0, 2026-12-17), googleapis/release-please-action (v5.0.3, 2026-12-14, tag commit 551209b7dd10cb61b2fbcdce28aa097d1e689759), russellbanks/Komac (v2.17.2, 2026-11-03); https://nodejs.org/dist/index.json (Node.js 26.15.1 LTS, 2026-12-17)", read: 2026-12-18 }
  - { id: src, resource: "release-please v17.13.0 source: src/strategies/rust.ts, src/strategies/simple.ts, src/updaters/rust/cargo-toml.ts, src/updaters/rust/cargo-lock.ts, src/updaters/generic-toml.ts, src/plugins/cargo-workspace.ts, and build/src/github-api.js (createRelease with forceTag) and build/src/local-github.js of the npm package release-please@17.13.0", read: 2026-12-18 }
  - { id: mdoc, resource: "release-please v17.13.0 docs/manifest-releaser.md and schemas/config.json: bootstrap-sha, the manifest's initial version, bump-minor-pre-major, bump-patch-for-minor-pre-major, draft, force-tag-creation, extra-files", read: 2026-12-18 }
  - { id: action, resource: "release-please-action v5.0.3 action.yml and README.md: inputs, the outputs release_created, tag_name, version, sha and body, the permissions contents: write and pull-requests: write, and the section on GITHUB_TOKEN, which quotes GitHub: events triggered by the repository's GITHUB_TOKEN, except workflow_dispatch and repository_dispatch, will not create a new workflow run", read: 2026-12-18 }
  - { id: updaters, resource: "A Node.js script run on this machine with Node.js 26.15.1 that applies release-please 17.13.0's CargoToml, CargoLock and GenericToml updaters to the blobs of Cargo.toml, crates/shakedown/Cargo.toml and Cargo.lock at 879aa03, then cargo metadata --locked --offline on a copy of the workspace with the results", read: 2026-12-18 }
  - { id: dryrun, resource: "release-please release-pr --dry-run --local against casvanluijtelaar/shakedown, read only, with a scratch clone of 879aa03 plus a commit holding the config below and sample commits, on four branches of a scratch origin; GitHub was read for the repository, its releases and its pull requests, and nothing was written", read: 2026-12-18 }
  - { id: repo, resource: "gh api, read only: repos/casvanluijtelaar/shakedown (public, every merge method allowed), its actions/permissions/workflow (default_workflow_permissions read, can_approve_pull_request_reviews false), branches/main/protection (not protected), git/ref/tags/v0.2.2 (54938c9), and git log of main (no commit before 879aa03 is in Conventional Commits form)", read: 2026-12-18 }
  - { id: winget, resource: "gh pr view 487410 --repo microsoft/winget-pkgs and the fork branch casvanluijtelaar.Shakedown-0.2.0-D4CAA3199CF845C2935DA2D289F54935 of casvanluijtelaar/winget-pkgs: open, title 'New package: casvanluijtelaar.Shakedown version 0.2.1', labels Azure-Pipeline-Passed, Validation-Completed, New-Package, its three manifests under manifests/c/casvanluijtelaar/Shakedown/0.2.1/ with PackageVersion, ReleaseDate, InstallerUrl, InstallerSha256, ReleaseNotes and ReleaseNotesUrl naming 0.2.1; manifests/c/casvanluijtelaar is not in microsoft/winget-pkgs; komac 2.17.2 update --help and submit --help, and src/commands/update_version.rs and src/commands/submit.rs of Komac at v2.17.2, in which update with --dry-run returns before it writes the --output folder and --exit writes it and stops", read: 2026-12-18 }
  - { id: cc, resource: "https://www.conventionalcommits.org/en/v1.0.0/: type, optional scope, optional !, description; BREAKING CHANGE footer; fix is a patch and feat a minor in SemVer", read: 2026-12-18 }
---

# Spike SPK-25: releasing with release-please

The owner asked for every step of a release to follow from commits: each push to `main` goes into release-please, and merging its pull request creates and publishes everything[^owner]. Today the owner raises the workspace version in a commit, pushes `main`, waits for CI, tags `v<version>`, pushes the tag so `release.yml` builds and publishes the GitHub release, and moves the open first winget submission to the new version by hand. This topic grounds `SPK-25`, `CR-71` and `DST-05` to `DST-07`: what release-please does with this repository, what the workflow around it needs, and where it falls short.

## 1. Versions

release-please 17.13.0 (2026-12-17) and release-please-action 5.0.3 (2026-12-14), whose tag points at commit `551209b7dd10cb61b2fbcdce28aa097d1e689759`; the action runs on `node24` and takes the library inside its own `dist/`[^versions][^action]. Komac stays 2.17.2, still its latest release[^versions]. The spike ran the library from npm with Node.js 26.15.1, the current LTS, unpacked into the session's scratch folder; nothing in the repository needs Node.js, since the action brings its own[^versions].

## 2. The Rust workspace's version

Every crate of the workspace takes its version from `[workspace.package] version` in the root `Cargo.toml` (`version.workspace = true`), and the root manifest has no `[package]`. Release type `rust` cannot raise that[^src][^updaters]:

- Its updater of the root `Cargo.toml` throws "is not a package manifest (might be a cargo workspace)".
- Its updater of a member's `Cargo.toml` throws "value at path package.version is not tagged", since `package.version` is the table `{ workspace = true }`, not a string.
- Its `Cargo.lock` updater alone works: it raises the four workspace crates.

The `cargo-workspace` plugin builds on the same updaters and is for crates that are released one by one[^src].

Release type `simple` with two `toml` extra-files does it[^updaters]:

- `{ "type": "toml", "path": "Cargo.toml", "jsonpath": "$.workspace.package.version" }` changes line 6 and nothing else.
- `{ "type": "toml", "path": "Cargo.lock", "jsonpath": "$.package[?(@.name.value=='shakedown' || @.name.value=='shakedown-ext' || @.name.value=='shakedown-protocol' || @.name.value=='skdfx-ext')].version" }` changes the four crates' `version` lines and nothing else. The filter names `@.name.value`, because release-please parses TOML with a parser that wraps each value; `@.name` alone matches nothing and the updater only warns.
- `cargo metadata --locked --offline` on a copy of the workspace with both files raised to 0.2.3 succeeds and lists the four crates at 0.2.3, so the raised `Cargo.lock` is the one cargo would write.

Each extra-file names the crates, so a crate added to the workspace must be added to the `Cargo.lock` filter. `simple` also looks for a `version.txt`; with none it says "file version.txt did not exist" and goes on[^dryrun].

The updaters parse the files as stored in git, with LF line ends. On a Windows checkout with `core.autocrlf`, the same updaters fail on the CRLF copies in the working tree[^updaters]. The action reads the files through GitHub's API, as stored, so this matters only to a local run, which must read blobs, as `--local` does.

## 3. What a dry run against the repository showed

The config below and `.release-please-manifest.json` holding `{ ".": "0.2.2" }` were committed in a scratch clone of `879aa03`, with sample commits after them; `release-please release-pr --dry-run --local` read GitHub for the releases and pull requests and the scratch clone for commits and files[^dryrun].

```json
{
  "release-type": "simple",
  "include-component-in-tag": false,
  "include-v-in-tag": true,
  "bump-minor-pre-major": true,
  "bump-patch-for-minor-pre-major": true,
  "draft": true,
  "force-tag-creation": true,
  "changelog-path": "CHANGELOG.md",
  "pull-request-title-pattern": "chore: release ${version}",
  "packages": { ".": { "package-name": "shakedown", "extra-files": ["the two of section 2"] } }
}
```

| Commits after `v0.2.2` | Proposed |
|---|---|
| `chore:` config, `fix(cli): ... (US-101)`, `feat(runner): ... (CFG-03)`, `docs: ...`, and one with no prefix | One pull request, "chore: release 0.2.3", on branch `release-please--branches--main--components--shakedown`, raising `Cargo.toml`, `Cargo.lock` and the manifest and adding to `CHANGELOG.md`; its notes list the feature and the fix with their IDs, scopes and commit links under "Features" and "Bug Fixes" |
| the same and `feat(cli)!: ...` | "chore: release 0.3.0", with a "BREAKING CHANGES" section |
| `chore:` config, `docs: ...` and `chore: ...` only | No pull request: "No user facing commits found since 54938c9 - skipping" |
| the first row and `chore: close phase 3 (M21)` with the footer `Release-As: 0.3.0` | "chore: release 0.3.0" |
| `chore:` config and `chore: close M21` with the footer `Release-As: 0.2.3`, nothing else | "chore: release 0.2.3", the chore listed under "Miscellaneous Chores" |

What it proves:

- **The last release is found from the existing tags.** It found the release `v0.2.2` at `54938c9` and took 0.2.2 from the manifest. No `bootstrap-sha` is needed, and the warning "Release SHA ... did not have an associated pull request" is harmless[^dryrun].
- **The history before Conventional Commits is skipped, not an error.** `879aa03` and the sample commit with no prefix were "could not be parsed" and left out; no commit on `main` before it is in the form[^dryrun][^repo].
- **The version policy is set by the config.** Below 1.0.0, `bump-patch-for-minor-pre-major` makes a `feat` a patch, and `bump-minor-pre-major` makes a breaking change a minor; a `Release-As:` footer sets the version exactly, and opens a release pull request even when every other commit is a chore[^dryrun][^mdoc]. A `fix` or `feat` raises the patch as rule 17 does, and a phase's last milestone sets its minor with the footer.
- **The release notes are the changelog entry.** The pull request's body is the entry it adds to `CHANGELOG.md`, and the action's `body` output carries it to the release[^dryrun][^action].

The custom title pattern makes release-please warn that it misses `${scope}` and `${component}`; it still matches its own pull requests by their label `autorelease: pending`[^dryrun][^src].

What it does not prove: the steps that write to GitHub. Opening the pull request, its labels, finding it merged, the draft release and its tag, and the action's outputs were not run; they are the milestone's demo.

## 4. Which token, which trigger, which settings

- **`GITHUB_TOKEN` starts no workflow.** A pull request or a tag release-please makes with the repository's `GITHUB_TOKEN` triggers no `pull_request` and no `push` run[^action]. `release.yml`'s trigger `push: tags: ["v*"]` would never fire for a tag release-please made, so the build runs in the same workflow run as release-please, as a job gated on its output `release_created`, and builds the commit of its output `sha`[^action].
- **The release pull request gets no CI run** under `GITHUB_TOKEN`. That is acceptable here because `main` is not protected and requires no check[^repo], and the gates run on the push its merge makes before release-please creates the release. A personal access token or a GitHub App token would make both events start workflows, at the cost of a long-lived secret with write access to the repository; it is the fallback if the owner wants checks on the release pull request.
- **A draft first.** With `draft: true` and `force-tag-creation: true`, release-please creates the tag through the git references API, then a draft release[^src][^mdoc]. The build attaches its assets to the draft and publishes it. A release published by release-please before its assets are attached would be `releases/latest` for the minutes of the build, and the documented `irm .../releases/latest/download/install.ps1 | iex` would fail; a draft is never `latest`. Without the forced tag, GitHub creates a draft's tag only when it is published, and the next run of release-please would not find the last release[^mdoc].
- **Repository settings.** The action needs `contents: write` and `pull-requests: write`, which the workflow grants per job[^action]. GitHub refuses a pull request opened with `GITHUB_TOKEN` unless "Allow GitHub Actions to create and approve pull requests" is on; on this repository it is off (`can_approve_pull_request_reviews: false`), and the default workflow permission is read[^repo]. Turning it on is the owner's step.
- **The merge.** Any merge method works; a squash merge makes the pull request's title, `chore: release <version>`, the commit on `main`, in the form.

## 5. winget

- **While microsoft/winget-pkgs#487410 is open**, the package is not in `microsoft/winget-pkgs`, so `komac update` cannot run, and `komac new` would open a second pull request beside it[^winget]. The open one is moved to the new version on its branch of the fork `casvanluijtelaar/winget-pkgs`: the folder `manifests/c/casvanluijtelaar/Shakedown/<old>/` becomes `<new>/`, and in its three files `PackageVersion`, `ReleaseDate`, `InstallerUrl`, `InstallerSha256`, the release notes and `ReleaseNotesUrl` name the new version, then the pull request's title. That is a text change of three small files and one commit to the fork, which the existing `WINGET_TOKEN` (a classic token with `public_repo`) may push, since it is the token Komac forks and pushes with[^winget].
- **On 2026-12-18 at 11:24 UTC the pull request's branch still held 0.2.1**: its head is "Update casvanluijtelaar.Shakedown to 0.2.1" of 2026-12-03, while `v0.2.2` was published at 11:19 UTC[^winget][^repo]. The move to 0.2.2 had not reached GitHub when this was read.
- **Once it merges**, `komac update casvanluijtelaar.Shakedown --version <v> --urls <zip>` takes over as `release.yml` runs it today. Komac 2.17.2 can write the manifests without submitting them with `--exit --output <folder>`, since `--dry-run` returns before it writes any file, and submit them after with `komac submit <folder> --yes`[^winget], so the workflow can check that `ArchiveBinariesDependOnPath: true` survived before it submits: `DEF-36`'s second option, at no extra cost.
- **The winget step runs after the GitHub release is published.** A failure there leaves a published release that installs by script and by hand, and is the owner's to rerun.

## 6. The result

`SPK-25` passes for what can be proven without writing to GitHub: release-please, configured as above, raises this workspace's version and `Cargo.lock`, writes the changelog and the notes, keeps the tag form `v<version>` and the version below 1.0 as rule 17 wants, and skips the history before Conventional Commits. Release type `rust` is ruled out. The rest follows from the action's documentation and source and is proven by the milestone's demo: the release pull request opened under `GITHUB_TOKEN` once the owner turns the setting on, and the merge that tags, builds, publishes and moves the winget submission in one workflow run.

[^owner]: The owner's request of 2026-12-18.
[^versions]: GitHub releases of release-please, release-please-action and Komac, and the Node.js release index, read 2026-12-18.
[^src]: release-please v17.13.0 source.
[^mdoc]: release-please v17.13.0 docs/manifest-releaser.md and schemas/config.json.
[^action]: release-please-action v5.0.3 action.yml and README.md.
[^updaters]: release-please's updaters run offline on this repository's files, and cargo metadata --locked on the result.
[^dryrun]: release-please release-pr --dry-run --local against this repository, read only.
[^repo]: The repository's settings, tag and history, read with gh api.
[^winget]: microsoft/winget-pkgs#487410, its fork branch, and Komac 2.17.2's help and source.
[^cc]: Conventional Commits 1.0.0.
