---
type: User Story
title: "The winget step fails"
description: "When the winget step cannot move the open submission or submit the update, or Komac's manifest lacks ArchiveBinariesDependOnPath, the published release stays as it is, nothing is committed to the fork or submitted, and the run names what failed and how to finish it."
status: draft
id: US-107
role: maintainer
kind: system fail
requirements: [DST-07, DST-02]
---

# US-107 The winget step fails

As a maintainer, I want a winget step that fails kept apart from the release it follows, so that a refused token or a bad manifest never takes the GitHub release down with it or puts a broken manifest in front of the winget maintainers.

## Acceptance criteria

1. When the winget step fails, as with the secret `WINGET_TOKEN` missing or refused, the GitHub release stays published with its three files, and the run fails naming the winget step and the cause.
2. A failed step leaves the fork's branch and the open pull request as they were, and opens no pull request.
3. When the installer manifest Komac writes for an update lacks `ArchiveBinariesDependOnPath: true`, the step submits nothing and says so, naming the manifest.
4. Running the failed job again, once the cause is gone, finishes the step as `US-106` says.

## Next to

- [US-106](US-106-release-reaches-winget.md) (feature): a published release reaches winget.
