---
type: User Story
title: "A published release reaches winget"
description: "Once a release is published, the same run moves the package's open first winget submission to the new version, or, once the package is in microsoft/winget-pkgs, submits the update with Komac, so winget offers each release with no step by hand."
status: draft
id: US-106
role: maintainer
kind: feature
requirements: [DST-07, DST-02]
---

# US-106 A published release reaches winget

As a maintainer, I want each release offered to winget by the run that published it, so that `winget install casvanluijtelaar.Shakedown` gives the latest release without me editing manifests.

## Acceptance criteria

1. While the package's first submission, microsoft/winget-pkgs#487410, is open, publishing `<version>` adds one commit to its branch of the fork in which `manifests/c/casvanluijtelaar/Shakedown/<version>/` holds the three manifests and the folder of the version before is gone; `PackageVersion`, `ReleaseDate`, `InstallerUrl`, `InstallerSha256`, the release notes and `ReleaseNotesUrl` name `<version>` and its zip's hash, every other line is as it was, and the pull request's title is `New package: casvanluijtelaar.Shakedown version <version>`.
2. `winget validate` passes on those manifests, and `winget install --manifest` of their folder gives a `shakedown` whose `shakedown version` prints `<version>`.
3. Once the package is in `microsoft/winget-pkgs`, publishing a version opens one pull request to it for that version whose installer manifest holds `ArchiveBinariesDependOnPath: true`.
4. A release of a version with a pre-release part changes nothing on winget.

## Next to

- [US-107](US-107-winget-step-fails.md) (system fail): the winget step fails.
