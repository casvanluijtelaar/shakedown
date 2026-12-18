---
type: Index
title: M21 findings
description: The findings of M21 Release by merge.
---

# M21 findings

* [After a pre-release, release-please proposes the next release as a pre-release](01-a-pre-release-makes-the-next-release-a-pre-release.md) - Once the release pull request of a pre-release such as 0.2.4-rc.1 is merged, release-please raises the patch and keeps the pre-release part, so the next fix proposes 0.2.5-rc.1, which is published as a pre-release and never reaches winget; the spec does not say what follows a pre-release, and M21's exit criterion 4 makes one.
* [M21's exit criterion 4 offers to fail the winget job of a pre-release's run, which never runs it](02-the-winget-job-never-runs-for-a-pre-release.md) - Exit criterion 4 lets US-107 be brought about by the winget job of the pre-release's run, but DST-01, DST-07 and US-106 4 say a pre-release submits nothing to winget, so that job has nothing to fail; only the other option, the WINGET_TOKEN removed for a run of a plain version, can show US-107.
