# Coordinator playbook

Load this file at the start of every coordinator session, together with `CLAUDE.md`, which it does not repeat. It holds the loop, the frame of every subagent prompt, the checks after every report, and the state at the end of the last session. Product decisions never go here; they go into the spec through a framework developer round. A standing rule the owner sets for every session goes into `CLAUDE.md`. A coordinator adds what it learns to the section it belongs in, as a dated entry.

## The coordinator's job

The coordinator writes no code, no checks, no spec and no plan, and edits no repository file except this playbook. It starts subagents in one of the three roles from `CLAUDE.md` (framework developer, test developer, technical writer), each with one task, reads each final report, checks the repository and the machine after each one, and decides what to start next or stops and asks the owner. Every repository change goes through a subagent in the role that owns the file. A plan or spec change is a framework developer's task, even a one-line one. A technical writer round runs only for a document change with no code change. The coordinator never reads the code.

The coordinator runs on a Windows machine with Arma 3 and Steam, because every round that builds or checks the framework starts the game.

## The loop for one milestone

The project is MVP first (`CLAUDE.md`, "How this project runs"). The loop serves the milestone's demo, not completeness.

1. **Build.** A framework developer builds the milestone. If the report leaves deliverables open, start another round on what remains. That round sorts the open items by the milestone's stories and exit criteria, builds those, and moves the rest to the milestone that owns them or to `plan/deferred/`. It may not defer an item the milestone's demo needs.
2. **Test.** A test developer builds the checks for the milestone and writes findings. If it calls the work done but lists stories it did not drive, start another tester round for those first.
3. **Fix.** Show the owner each set of findings and go on without waiting. Start a framework developer on the open findings in `acceptance/findings/mNN/`. It grounds a finding that questions the spec before it fixes it.
4. **Verify.** Start a fresh test developer to verify every new `addressed` entry and add `verified` entries. A finding that does not hold becomes a new finding that links to the old one.
5. Repeat 3 and 4 until every finding is verified and every story in the milestone has a passing check.
6. **The owner looks.** When the milestone's exit criteria include something only a person can judge in the game, hand it to the owner: the command that sets up the situation and what to look for. A framework developer round records what the owner saw.
7. **Close.** A small framework developer round runs the milestone's repeated-demo test if its exit criteria have one, sets the milestone's `state` to `complete`, writes `engineering/plan/reports/mNN.md`, gives its closing commit the footer `Release-As: <version>` if the milestone has a `version`, so the release pull request names it, and tags nothing: the owner releases by merging that pull request (`DST-06`), and names the next milestone. Report that `main` is ready to push.

A phase closes when the full acceptance suite is green on a local Windows machine and the GitHub Actions gates are green on `main`. There is no CI run of the game.

### Keep the fix loop narrow

- Every finding names its checks. The suite takes a filter that runs only the named checks.
- A fix round runs the checks its findings name, through the filter, before it hands back. A finding whose checks stay red is not addressed.
- A fix round runs only the tests of the parts it touched and the one end-to-end test that covers its change.
- A verify round runs only the checks behind the new `addressed` entries, three times, in one game session. That is the flake check.
- The full acceptance suite runs once, at the last verify before the milestone closes.

### What is not worth a round before the MVP

- A finding about an edge case that no story of the milestone promises is not a finding. The tester lists it in its report as a candidate for `plan/deferred/`, and the coordinator passes the list to the owner at the end of the milestone.
- A finding that is real but outside the milestone's demo path goes to `plan/deferred/` through a framework developer round, when the owner agrees.

## When to stop and ask the owner

| Stop | By default | What lifts it |
|---|---|---|
| A finding questions the spec, and the research and the client requirements cannot settle it | Show the finding and the developer's report. Fix nothing for it. The other findings go on. | Nothing. The owner decides. |
| A spike fails and its fallback changes what the spec promises | Show the spike's result and the fallback. Build nothing that depends on it. | Nothing. The owner decides. |
| A look in the game that only the owner can do | Give the command and what to look for. | Nothing. Only the owner can look. |
| The end of a milestone: every finding verified | Report that `main` is ready to push. Ask whether to push and whether to start the next milestone. | "Go on to the next milestone without asking." The push still waits for the owner. |
| An agent the owner stopped | Report what is left and ask. | Nothing. |

A lift holds until the owner takes it back, also in a resumed session. Record it with its date in the state entry of the session. Do not ask for a push between rounds.

## Sequencing rules

- One round at a time. Two rounds never run at once, because both would start Arma 3 on one machine: one Steam session, one set of ports, limited memory. A round that starts no game, such as a technical writer round, may run beside one that does.
- Do not start the next milestone while the current one has open findings.

## The frame of every subagent prompt

> You are the [framework developer | test developer | technical writer] for this repository, [repository path]. You run as a subagent. A coordinator reads your final report. Nobody watches you live and nobody answers questions.
>
> Read CLAUDE.md in full and follow it. [For a tester: Do not open the source code folders or fixture mod sources that `spec/07-tech-stack.md` names, and do not edit them, except the reload target files `spec/contract/fixture-mod.md` names, in the installed copy only.] [For a developer: Of `acceptance/`, read only `acceptance/README.md` and `acceptance/findings/`. Do not edit any check.]
>
> [The task, pointing at files. No summary of findings and no suggested fix.]
>
> - This project is MVP first. Build or check what the milestone's stories and exit criteria need, and stop. List what you left out in your report.
> - Answer your own questions from the user stories and the spec. Where they are silent or disagree, choose the reading that fits the spec's design principles, write it into the spec, and name it in your report. A finding that questions the spec is the exception: ground it in the research and the client requirements, or report it as open.
> - Give every background shell and every wait a ceiling: a counted loop, never an open-ended wait. Before you report, list the `arma3_x64` and `arma3server_x64` processes and stop any you started, by id, never by name.
> - Run `git worktree list` first. Do not touch another session's worktree or processes.
> - Use `[scratch folder]/[worktree name]/` for temporary files. Nothing else in the scratch folder is yours.
> - Never use `git stash`. Never use memory. Publish nothing outside this machine.
> - Commit when you are done, each message in Conventional Commits form with the ID it serves, as CLAUDE.md says (`NFR-MT-04`). This overrides the rule of waiting to be asked. Work in `git worktree add .worktrees/[role]-[topic] -b [role]/[topic]`, inside the repository. When done, rebase on main, fast-forward merge into main, remove the worktree and delete the branch. If the main checkout has uncommitted changes, do not merge, and say so. Do not push.
>
> End with a short numbered report: each item done or not, the tests and checks you ran and their results, the decisions you made and where you recorded them, what you left out, the commit hashes, that the worktree is removed, the game processes you stopped, and that no background shell is running.

Never pass a model override. Every subagent runs on the coordinator's model, however small the task.

## Rules for tester prompts

- Never tell a tester what to test. It derives every check from the stories and requirements. The coordinator may say which findings to verify and what a previous tester left uncovered.
- A developer's claim about which checks must change is a claim to check against the contract, not an instruction.
- An answer that changed the contract must itself agree with the stories and requirements, or it is a finding.
- No failure is load. A failure in one run out of three is a flaky framework (a finding) or a flaky check (the tester fixes it). Flaky results are the problem this framework exists to end.
- A reason not to drive a story is checked against the story.
- A failure caused only by another session's work in progress is not a finding.
- Continue the same tester by message for follow-up rounds. Start a fresh tester for the verify round.

## Rules for developer prompts

- Point at the findings folder and the contract. Do not retell the findings or suggest fixes.
- Every fix comes with a test that proves it.
- A round that changes a rule searches every live document for it first.
- Seen is not fixed. A round that reports a defect in the milestone's path that it did not fix goes back to fix it. A defect outside the path goes to `plan/deferred/`.
- A report that claims a path works because a test covers a helper is sent back for a test that drives the real path in the game.

## Checks after every report

Run these in PowerShell before reporting to the owner or starting the next agent:

```powershell
$R = '<repository path>'
git -C $R log --oneline -3
git -C $R status --short
git -C $R status -sb | Select-Object -First 1      # commits ahead of origin
git -C $R worktree list
Get-Process arma3_x64, arma3server_x64 -ErrorAction SilentlyContinue | Select-Object Id, ProcessName, StartTime
Get-PSDrive C | Select-Object Used, Free
python $R/tools/okf_check.py
```

Look for a worktree left behind, game or server processes from an interrupted run, and run folders piling up under `%TEMP%`. If a subagent was denied a command, do not run it for the subagent. Tell the owner and offer it.

## Machine hygiene

- Steam must be running and logged in before any run; without it `arma3_x64.exe` exits at once.
- Check free disk on the game's drive before a full acceptance run.
- Leave alone what is not this session's: another project's game processes, and other sessions' worktrees.

## Handling interruptions

- A resumed session is not proof the old one ended. Before resuming an agent, list the running agents and check for an older `claude` process whose shells work in that agent's worktree.
- When the owner stops a subagent, inspect its worktree and the game processes, report what is left and ask. Do not restart or clean up on your own. When the owner resumes it, wait for its next report.
- A message to a subagent that is about to finish can arrive too late. Check the report for the item and send it again if it is missing.
- When the owner writes findings by hand, a framework developer round copies them word for word into the milestone's findings folder.

## State at the end of the last session

2026-12-08:

- Every milestone, M0 to M19, is `complete`. Every finding is verified; m19-1 to m19-10 were answered and verified this session. `main` is at b5ecef0, 7 commits ahead of origin and not pushed.
- SPK-24 failed and is recorded (4eaf4d9): DEF-38 is closed and H9 stays. Its probe code was discarded with the owner's approval.
- GitHub issue 1 (the dedicated server's `a3_characters_f` start-up warning) is the engine's own line (research 39). The owner chose not to document it: DEF-39 is closed (8539b6f), and the issue was answered and closed as not planned.
- Seen once and not raised: the first singleplayer start of a day crashed before writing a log line, and the `in` example in `docs/waits-and-assertions.md` ("p1 stands") failed once on a dedicated client that stood with its weapon lowered. Raise either if it shows again.
- The runner exits by itself about 60 s after the last `session stop`. A round that replaces `shakedown.exe` sooner finds it still running; that is not a defect.
- Subagents twice listed processes with `tasklist` after a PowerShell `Get-Process` was refused, once when told not to. Tell the owner when it happens again.

2026-12-18:

- M20 is `complete` at version 0.2.2, with no finding: its test round passed 14 of 14 and 30 earlier checks, and the owner ran the demo. The owner pushed `main` (879aa03) and released `v0.2.2` on 54938c9 by hand on 2026-12-18.
- microsoft/winget-pkgs#487410 is still the open first submission, moved by hand to 0.2.1; `release.yml` submits nothing to winget until it merges. The owner moves it to each new version by hand; at 03:23 PST on 2026-12-18 it still held 0.2.1.
- `DEF-40` (refusals naming `contract/cli.md`, which a release lacks) was deferred with the owner's agreement. The plan has no milestone after M20; M21 (`FLT-01`) is still to be planned.
- The `shakedown` on PATH is the installed release, not the build under test: a demo of an unreleased milestone runs `target\shakedown\shakedown.exe`.
- A session that ended mid-round left the tester's work in its worktree; resuming the same tester by message finished it without loss.
- The owner asked on 2026-12-18 for a milestone that spikes release-please and automates the whole release from it: every push to `main` updates the release PR, and merging it creates and publishes everything. Every repository document is to ask for Conventional Commits. This milestone goes ahead of `FLT-01`.
- The owner settled `Q-REL-01` on 2026-12-18: release-please runs with `GITHUB_TOKEN`, "fine for now". The M21 fix round writes it into the spec.
- M21 is `complete` at 0.2.3, released by the owner's merge of #3; winget#487410 names 0.2.3. The owner closed criteria 1 to 4 and the demo on 2026-12-18 without `US-105` and `US-107` brought about on GitHub (report m21, "Next"). No milestone is planned after M21; `FLT-01` is next to plan.

2026-12-23:

- M23 is `complete` at 0.2.5, released by the owner's merge of #5. The owner ran the demo and approved it without an account of its steps (report m23, "The demo").
- Candidate for `plan/deferred/`, for the owner to decide: ten items longer than two lines may run off the bottom of the screen.
- The machine of this session has Arma 3 in `C:\SteamLibrary`. Its paths are in `e2e/shakedown.local.toml`, which git ignores. Rust 1.99.1 and the Visual Studio 2022 C++ build tools were installed on it with the owner's approval; its system Python lacks PyYAML, so the bundle check runs from a venv in the scratch folder. The `shakedown` on PATH is 0.2.1.
- `origin/developer/m23` holds only a commit that `main` has. Deleting it is the owner's call.

2026-12-26:

- M24 is `complete` at 0.2.6 (50bfa15): its test round passed 10 of 10 and 30 earlier checks with no finding, and the owner ran the demo. The owner had the plan commit f3de4dc pushed; the commits after it wait for the owner's word. No milestone is planned after M24; `FLT-01` is next to plan.
- `US-066` and `US-067` did not finish in the M24 round: their five games left 0.4 GB of this machine's 16 GB free. Whether to run them on a machine with more memory is the owner's call.
- The installer's upgrade failed now and then because Windows' telemetry service holds a just-started `shakedown.exe` for a moment; `tools/install.ps1` polls the removal for at most 10 s (791ce5b, `DST-03`). `DEF-45` (a restarted singleplayer game's `autotest.cfg`) and `DEF-46` (the tools' refusals in the command line's words) are deferred at the owner's request; each waits for the owner to choose an option.
- The owner asked on 2026-12-26 for GitHub issue 6 to be marked and closed with the release: once the owner says the 0.2.6 pull request is merged and `v0.2.6` is published, label it `enhancement`, comment how `--sound` answers it, and close it as completed.
- A plan the owner leaves uncommitted in the main checkout is committed by the build round as its first step, since a worktree and a merge both need it.
