---
type: Deferred
title: "A winget update from release.yml may drop ArchiveBinariesDependOnPath"
description: "The first winget manifest got ArchiveBinariesDependOnPath: true by hand, since komac new does not ask for it, and nothing has shown that the komac update release.yml runs for each later version carries it over from the previous manifest; without it winget links only shakedown.exe onto PATH and the binary does not find @shakedown."
id: DEF-36
state: planned
milestone: M21
status: draft
---

# A winget update from release.yml may drop ArchiveBinariesDependOnPath

## Summary

`DST-02` asks for a winget manifest with `ArchiveBinariesDependOnPath: true`, so winget puts the package's folder on `PATH` and `shakedown.exe` finds `@shakedown\` next to itself. For `0.2.0`, `komac new` (2.17.2) wrote the manifests without that key, because it does not ask for it, and the key was added by hand before `winget validate` and `komac submit` (microsoft/winget-pkgs#487410). Every later version is submitted by `release.yml` with `komac update casvanluijtelaar.Shakedown --version <v> --urls <zip> --submit`, which builds the new manifest from the one in `microsoft/winget-pkgs`. Whether it keeps `ArchiveBinariesDependOnPath` is not proved.

## Current behaviour

- `release.yml`, on a tag with no pre-release part whose package is already in `microsoft/winget-pkgs`, downloads Komac 2.17.2, checks its SHA-256 and runs `komac update ... --submit` with `WINGET_TOKEN`. It does not read the manifest it submits.
- The first manifest also had leading spaces in three locale fields, which Komac kept and which were trimmed by hand; whether `komac update` copies those fields from the merged manifest is not seen either.
- microsoft/winget-pkgs#487410 is not merged, so the package is not in `microsoft/winget-pkgs` and `release.yml`'s winget step submits nothing: for `v0.2.1` it printed its notice. The owner moved the open pull request itself to `0.2.1`, and its installer manifest holds `ArchiveBinariesDependOnPath: true`. That shows nothing of `komac update`, which has never run for this package and cannot run until the pull request merges.

## The gap

If `komac update` drops the key, the next version's manifest makes winget link `shakedown.exe` alone onto `PATH`. `shakedown` would run but not find `@shakedown\`, and every session start of a winget install would fail until a fixed manifest is merged. winget's validation of the pull request would not catch it.

## Options

1. **Look before the next release.** Locally, run `komac update` for the next version without `--submit`, and read the installer manifest it writes.
2. **Check in release.yml.** Have Komac write the manifests to a folder, fail the job when the installer manifest lacks `ArchiveBinariesDependOnPath: true`, and submit only after the check.
3. **Leave it** and read the pull request `release.yml` opens before the winget maintainers merge it.

## Recommendation

Option 2, in M21: the release is made by a workflow run with no step by hand (`DST-06`), so there is no moment for option 1, and Komac 2.17.2 already writes the manifests without submitting them with `--exit --output` and submits them with `komac submit`, so the check costs one step (`DST-07`, research `40-release-please.md`).

## Acceptance criteria

- The manifest `komac update` makes for the version after `0.2.0` holds `ArchiveBinariesDependOnPath: true`, seen before it is submitted.
- After that version merges, `winget upgrade casvanluijtelaar.Shakedown` gives a `shakedown` whose `session start` finds `@shakedown\`.
