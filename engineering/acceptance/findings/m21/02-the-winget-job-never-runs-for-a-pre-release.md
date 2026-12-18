---
type: Finding
id: m21-2
milestone: M21
title: M21's exit criterion 4 offers to fail the winget job of a pre-release's run, which never runs it
description: "Exit criterion 4 lets US-107 be brought about by the winget job of the pre-release's run, but DST-01, DST-07 and US-106 4 say a pre-release submits nothing to winget, so that job has nothing to fail; only the other option, the WINGET_TOKEN removed for a run of a plain version, can show US-107."
raised_by: test
for: developer
checks:
  - "US-106 DST-07 winget.py submit of a pre-release version submits nothing, needs no token and reaches no network"
stories: [US-107, US-106]
generated: { by: "claude-code/tester", at: 2026-12-18T03:58:30-08:00 }
addressed:
  - { by: "claude-code/developer", at: 2026-12-18T04:39:28-08:00, note: "Plan: M21 criterion 4 brings US-107 about only in the demo's run of 0.2.3, with WINGET_TOKEN removed before the merge and set again before the failed winget job runs again; the pre-release option is gone. Changed engineering/plan/milestones/m21.md (demo, criterion 4, owner's step 5) and engineering/plan/reports/m21.md (criterion 4 row, owner's step 6 with the gh commands). The check US-106 DST-07 winget.py submit of a pre-release version ... passed on 2026-12-18." }
verified:
  - { by: "claude-code/tester", at: 2026-12-18T04:42:30-08:00 }
---

# M21's exit criterion 4 offers to fail the winget job of a pre-release's run, which never runs it

## What the spec promises

M21 exit criterion 4: "for `US-107`, the winget job of that pre-release's run, or of a run whose `WINGET_TOKEN` the owner has removed for the test and set again after." `DST-07`: "Once the release of a version with no pre-release part is published, the same run submits it to winget." `US-106` 4: "A release of a version with a pre-release part changes nothing on winget." `US-105` 2: "The winget step does not run for that version."

## What the system does

`python tools/winget.py submit --version 0.2.4-rc.1 --sha256-file <a .sha256>`, with no token and its HTTP traffic sent to a closed port, exits 0 and prints:

```
0.2.4-rc.1 is a pre-release, which winget is never given (DST-07); nothing was submitted.
route=none
```

So a pre-release's run has no winget step that can fail on a token or a manifest, as the spec wants. The first option of criterion 4 cannot show any criterion of `US-107`.

## What it costs

To the owner: a test round that takes the first option spends a pre-release, and its consequence `m21-1`, and shows nothing of `US-107`. The criterion is a plan text; the second option works, and this round proposes it to the owner: `WINGET_TOKEN` removed before the merge of `chore: release 0.2.3`, its winget job left to fail, the secret set again, and the failed job run again.

## The check that holds it

`US-106 DST-07 winget.py submit of a pre-release version submits nothing, needs no token and reaches no network`, which passed.
