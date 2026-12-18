---
type: Finding
id: m21-1
milestone: M21
title: After a pre-release, release-please proposes the next release as a pre-release
description: "Once the release pull request of a pre-release such as 0.2.4-rc.1 is merged, release-please raises the patch and keeps the pre-release part, so the next fix proposes 0.2.5-rc.1, which is published as a pre-release and never reaches winget; the spec does not say what follows a pre-release, and M21's exit criterion 4 makes one."
raised_by: test
for: developer
checks: []
stories: [US-102, US-104, US-105]
generated: { by: "claude-code/tester", at: 2026-12-18T03:58:30-08:00 }
addressed:
  - { by: "claude-code/developer", at: 2026-12-18T04:39:28-08:00, note: "Spec: release-please 17.13.0 keeps the pre-release part on a raise (PatchVersionUpdate, read with gh), so the first commit after a pre-release's release carries Release-As: with its plain version, such as 0.2.4 after 0.2.4-rc.1. Changed engineering/spec/03-functional-requirements.md (DST-05), engineering/plan/implementation-plan.md (rule 17), CLAUDE.md (Commits are Conventional Commits), engineering/plan/milestones/m21.md (criterion 4, owner's step 5) and engineering/plan/reports/m21.md (decisions, owner's step 6). No code changes; the check US-102 DST-05 one open release pull request shows the proposed version once the owner has pushed that commit." }
verified:
  - { by: "claude-code/tester", at: 2026-12-18T04:42:30-08:00 }
---

# After a pre-release, release-please proposes the next release as a pre-release

## What the spec promises

`DST-05`: "Below 1.0.0 a `feat`, `fix`, `perf` or `revert` raises the patch and a breaking change the minor; a `Release-As: <version>` footer in a commit sets the version." `DST-01`: "A version with a pre-release part, such as `0.2.0-rc.1`, set by a `Release-As:` footer (`DST-05`), publishes a GitHub pre-release, which `releases/latest` never names, and submits nothing to winget." Implementation plan rule 17: "a release between milestones takes the patch release-please proposes." M21 exit criterion 4 brings `US-105` about with "a release pull request of a pre-release version, such as `0.2.4-rc.1` set by `Release-As:`, merged". `US-104` 5: "The next push with a `fix` commit opens a release pull request whose changelog entry starts after `<version>`."

The spec reads as if a pre-release is a one-off: set by a footer, and the line of plain versions goes on after it. It does not say what release-please proposes after one.

## What the system does

Not driven on GitHub: merging a pre-release's release pull request is the owner's step. What follows is read from release-please 17.13.0, the version `07-tech-stack.md` names, with `gh api repos/googleapis/release-please/contents/src/versioning-strategy.ts?ref=v17.13.0` and `src/versioning-strategies/default.ts`:

- `DefaultVersioningStrategy.determineReleaseType` returns `PatchVersionUpdate` for a fix and, with `bump-patch-for-minor-pre-major`, for a feature below 1.0.0.
- `PatchVersionUpdate.bump` returns `new Version(version.major, version.minor, version.patch + 1, version.preRelease, version.build)`: it keeps the pre-release part.

After the merge of `chore: release 0.2.4-rc.1`, `.release-please-manifest.json` and the workspace version hold `0.2.4-rc.1`, so the next `fix` proposes `0.2.5-rc.1` and a `feat!` `0.3.0-rc.1`. Merged, each publishes a pre-release: never `releases/latest`, never on winget, and the one-line install of `DST-03` does not see it. Only a commit with a `Release-As:` footer of a plain version leaves the line of pre-releases.

## What it costs

To the maintainer: after the test of `US-105` that criterion 4 sets up, the next release between milestones, which rule 17 says takes the patch release-please proposes, is a pre-release. The maintainer merges what looks like the next fix release, and test authors on winget or `releases/latest` never get it. Nothing in the run fails, so it shows only when someone looks for the release on winget. With rule 17, the next milestone's close sets a plain version by its footer, so the line comes back at the next close; a fix released between the two does not reach test authors.

Options, for the developer: say in `DST-05` and rule 17 that after a pre-release the next release takes a `Release-As:` footer of a plain version, and give the owner that commit after the `US-105` test; or bring `US-105` about without a pre-release (see `m21-2`).

## The check that holds it

None: no check can judge it before the owner merges a pre-release's release pull request. After that, `US-102 DST-05 one open release pull request titled chore: release <version> ...` shows the version proposed in the title.
