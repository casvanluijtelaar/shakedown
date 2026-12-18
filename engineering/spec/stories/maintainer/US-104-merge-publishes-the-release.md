---
type: User Story
title: "Merging the release pull request publishes the release"
description: "A maintainer merges the release pull request, and the same workflow run tags the merge commit v<version>, builds the zip, its .sha256 and install.ps1 from it, and publishes the GitHub release with the changelog entry as its notes, with no tag pushed or release made by hand."
status: draft
id: US-104
role: maintainer
kind: feature
requirements: [DST-06, DST-01]
---

# US-104 Merging the release pull request publishes the release

As a maintainer, I want the merge of the release pull request to be the only step of a release, so that a release is never half done because a step by hand was forgotten.

## Acceptance criteria

1. After the release pull request of `<version>` is merged, with no other step, the workflow run of that push ends with the tag `v<version>` on the merge commit and a published GitHub release `Shakedown <version>` marked as the latest release.
2. The release holds `shakedown-windows-x64.zip`, its `.sha256` and `install.ps1`, as `DST-01` says, built from the tagged commit, and its notes are the version's entry of `CHANGELOG.md`.
3. `shakedown version` from the release's zip prints `<version>`, and the one-line install of `DST-03` with the `latest` URL installs it.
4. Until the run publishes the release, `releases/latest` names the release before it, and the release of `<version>` is a draft.
5. The next push with a `fix` commit opens a release pull request whose changelog entry starts after `<version>`.

## Next to

- [US-105](US-105-failed-release-build.md) (system fail): a release build that fails publishes nothing.
