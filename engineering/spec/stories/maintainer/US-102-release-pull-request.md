---
type: User Story
title: "Every push to main keeps one release pull request up to date"
description: "A maintainer pushes commits in Conventional Commits form to main, and once the gates pass one open release pull request proposes the next version, raises it in Cargo.toml and Cargo.lock, and holds the changelog entry of every fix and feature since the last release."
status: draft
id: US-102
role: maintainer
kind: feature
requirements: [DST-05, NFR-MT-04, NFR-MT-03]
---

# US-102 Every push to main keeps one release pull request up to date

As a maintainer, I want every push to `main` gathered into one release pull request, so that the next release, its version and its notes are always one look away and never written by hand.

## Acceptance criteria

1. After a push to `main` holding a `fix` commit since the last release, and its gates pass, one open pull request titled `chore: release <version>` proposes the version with the patch raised; a later push holding a `feat` commit updates the same pull request, and no second one is opened.
2. The pull request changes `[workspace.package] version` in `Cargo.toml`, the four workspace crates in `Cargo.lock` and `.release-please-manifest.json` to that version, and `cargo build --locked` on its branch succeeds.
3. Its `CHANGELOG.md` entry, which is also its body, lists each `feat`, `fix`, `perf` and `revert` commit since the last release under its section, with its scope, the ID it carries and a link to the commit, and lists no `docs`, `chore`, `refactor`, `test`, `build` or `ci` commit but the one whose `Release-As:` footer set the version, under "Miscellaneous Chores".
4. A commit with a breaking change makes the proposed version raise the minor, and a commit with the footer `Release-As: <version>` makes it that version.
5. A push whose commits since the last release are only of the types `docs`, `chore`, `refactor`, `test`, `build` and `ci` opens no release pull request.

## Next to

- [US-103](US-103-commit-not-in-the-form.md) (mistake): a commit not in Conventional Commits form.
