---
type: User Story
title: "A commit not in Conventional Commits form"
description: "When a maintainer pushes a commit whose message is not in Conventional Commits form, the gates of that push fail naming the commit and the form, and the release leaves it out until a commit in the form names the change."
status: draft
id: US-103
role: maintainer
kind: mistake
requirements: [NFR-MT-04, DST-05]
---

# US-103 A commit not in Conventional Commits form

As a maintainer, I want a commit message that release-please cannot read caught on the push that brought it, so that a fix never leaves out of a release unnoticed.

## Acceptance criteria

1. A push to `main` with a commit whose subject is not `<type>[(<scope>)][!]: <description>`, with one of the types of `NFR-MT-04`, fails the gates of that push; the failed step names each such commit by its short hash and subject, shows the form with an example, and says to push a commit in the form that names the change, since `main` is not rewritten.
2. A merge commit in the same push, such as `Merge origin/main`, does not fail the gates.
3. That push opens or updates no release pull request (`DST-05`).
4. After a later push of a commit in the form, whose gates pass, the release pull request holds that commit and not the one before it.

## Next to

- [US-102](US-102-release-pull-request.md) (feature): every push to main keeps one release pull request up to date.
