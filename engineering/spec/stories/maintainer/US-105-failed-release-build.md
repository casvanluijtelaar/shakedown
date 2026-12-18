---
type: User Story
title: "A release build that fails publishes nothing"
description: "When the build or the upload of a release fails after the release pull request is merged, nothing is published, the draft and its tag stay, the run names the failed step, and running its failed jobs again finishes the release."
status: draft
id: US-105
role: maintainer
kind: system fail
requirements: [DST-06]
---

# US-105 A release build that fails publishes nothing

As a maintainer, I want a release that fails half way left where nobody installs it, so that a broken or empty release never becomes the one test authors get.

## Acceptance criteria

1. When a step of the build fails after the merge, such as the check of the tag against the workspace version, the run fails naming that step, the release of that version stays a draft with no or not all of its files, and `releases/latest` still names the release before it.
2. The winget step does not run for that version.
3. Once the cause is gone, running the run's failed jobs again publishes the release as `US-104` says, without a second tag, release or release pull request.

## Next to

- [US-104](US-104-merge-publishes-the-release.md) (feature): merging the release pull request publishes the release.
