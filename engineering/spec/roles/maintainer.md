---
type: Role
title: Maintainer
description: Changes Shakedown itself in commits in Conventional Commits form and releases it by merging the release pull request; the owner, and the AI agent sessions that write its code.
status: draft
id: maintainer
group: person-or-agent
---

# Maintainer

**Who.** Whoever changes Shakedown itself: the owner, and the AI agent sessions that write its code, specs and documents and commit them to `main` (PRD section 3). Only the owner merges the release pull request and holds the repository's settings and secrets.

**Trying to get done.** Get what is pushed to `main` into a release a test author can install, by winget, by the one-line script or by hand, with one merge and no release step by hand (`CR-71`).

**What they understand.** The repository, its commits and GitHub. Not the details of release-please, Komac or winget's manifests: a release is told to them as the pull request that proposes it, the version and notes it holds, and, when a step fails, which step of which workflow run and what to do about it.

The maintainer's requirements are `DST-05` to `DST-07` and `NFR-MT-04`. Their stories are in [stories/maintainer/](../stories/maintainer/).
