---
type: Index
title: Maintainer stories
description: The user stories of the maintainer role, one User Story concept per file.
---

# Maintainer stories

* [US-102 Every push to main keeps one release pull request up to date](US-102-release-pull-request.md) - A maintainer pushes commits in Conventional Commits form to main, and once the gates pass one open release pull request proposes the next version, raises it in Cargo.toml and Cargo.lock, and holds the changelog entry of every fix and feature since the last release.
* [US-103 A commit not in Conventional Commits form](US-103-commit-not-in-the-form.md) - When a maintainer pushes a commit whose message is not in Conventional Commits form, the gates of that push fail naming the commit and the form, and the release leaves it out until a commit in the form names the change.
* [US-104 Merging the release pull request publishes the release](US-104-merge-publishes-the-release.md) - A maintainer merges the release pull request, and the same workflow run tags the merge commit v<version>, builds the zip, its .sha256 and install.ps1 from it, and publishes the GitHub release with the changelog entry as its notes, with no tag pushed or release made by hand.
* [US-105 A release build that fails publishes nothing](US-105-failed-release-build.md) - When the build or the upload of a release fails after the release pull request is merged, nothing is published, the draft and its tag stay, the run names the failed step, and running its failed jobs again finishes the release.
* [US-106 A published release reaches winget](US-106-release-reaches-winget.md) - Once a release is published, the same run moves the package's open first winget submission to the new version, or, once the package is in microsoft/winget-pkgs, submits the update with Komac, so winget offers each release with no step by hand.
* [US-107 The winget step fails](US-107-winget-step-fails.md) - When the winget step cannot move the open submission or submit the update, or Komac's manifest lacks ArchiveBinariesDependOnPath, the published release stays as it is, nothing is committed to the fork or submitted, and the run names what failed and how to finish it.
