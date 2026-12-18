---
type: Specification
title: Result file
description: The contract for what a run leaves behind - the run folder, the result file and what each of its fields means; the JSON Schema is result.schema.json.
status: stable
verified: [{ by: "human:casvanluijtelaar", at: 2026-11-05T09:26:08+01:00 }]
---

# Result file

Every run writes exactly one result file, also when it was stopped or its session broke (`RES-01`). Its shape is the JSON Schema [result.schema.json](result.schema.json) (2020-12); this file says what the fields mean. Where the two disagree, the schema is fixed to match this file.

## The run folder

```
<project>/.shakedown/runs/<run id>/
  result.json            the result file
  logs/<machine>.log     each machine's log lines for the run's time span, redacted
  checks/<n>/<machine>.log   each machine's log lines for check execution n (1-based, in run order), redacted
  dumps/<machine>/<file>     each crash dump a machine lost during the run left in its profile folder
  logs/<worker>/<machine>.log    in a parallel run, each worker's machine's log lines for the run's time span, redacted
  dumps/<worker>/<machine>/<file>   in a parallel run, each crash dump a worker's machine lost during the run left
```

In a parallel run (`RUN-08`), `n` of `checks/<n>/` counts the executions in the order they were handed to the workers.

Every path in `result.json` is relative to the run folder (`RES-04`). The folder is under `.shakedown/`, which git ignores (`CFG-02`). Nothing in it holds a Steam ID, a Steam name or a token (`NFR-PV-01`, `NFR-PV-02`, `NFR-SC-03`), except the crash dumps under `dumps/`, which are copied as the engine wrote them and may hold the Steam ID and names; like everything under `.shakedown/`, git ignores them.

## Fields

| Field | Meaning |
|---|---|
| `schema` | Always `"shakedown/result/1"`. A change that breaks a reader raises the number. |
| `framework_version` | The version of the `shakedown` binary that wrote the file. |
| `run` | The run's id, its end state (`finished`, or `stopped` with `stopped_reason`), its wall-clock start, end and duration, the selection it was given, ids as given, a repeated id each time, its `repeat` count (`OUT-02`, 1 when not repeated) and `slow_step_s`, the project's `slow_step` it flagged steps against (`TIM-01`). A run of `--each-setup` whose session did not start has state `finished`, its start and end both the moment it was given up. |
| `session.id` | The session's id; `null` when the run's session start was refused before a session existed (`RUN-07`), and in a parallel run, whose sessions are its workers'. |
| `session.setup` | The setup the session ran: its name, mode, client and headless client counts, world and mod names. |
| `session.machines` | Every machine start that took part in the run: name, kind, start number, the game version and the version of each mod with a `patch` key as that machine loaded it, and its state at the end of the run. A machine that was `lost` says whether it exited (with its exit code and the paths of its crash dumps under `dumps/`), stopped answering, or was ended by the runner because it joined a server that is not the session's own (`foreign-server`, `SEC-05`), and the wall-clock time it was lost (`RES-05`). Its crash dumps are the `.mdmp` and `.bidmp` files written to its profile folder after its process started (`P-09`). A client that joined during the run is listed with its own start number, and one that left, or was made to leave by the reset, ends `stopped` (`MCH-01`). Empty when the run's session did not start, and in a parallel run, whose machines are listed under each worker. |
| `summary` | The count of check executions per outcome, and of checks not run. `total` is `pass + fail + invalid + not_run`. |
| `checks` | One entry per check execution, in run order (below): a check given twice in the selection has two entries. |
| `not_run` | Selected checks that were not executed, one entry per execution the run would have made, with the `repeat` it would have had and its `reason`: `setup` when the check's `@setups` excludes the session's setup, `run-stopped` when the run stopped first, `session-failed` when the session of a `--each-setup` setup was refused or failed to start, with the start's reason in `message` (`RUN-07`), `session-broken` when the session broke before a repeat started in a run with `repeat` above 1 (`OUT-02`), `handed-over` when an earlier check of the run handed the session over to a manual tester (`MAN-01`), and in a parallel run `session-failed` or `session-broken` when no worker was left to run it, every worker's start having failed, or every worker having failed or broken, the last of them so (`RUN-08`). |
| `repeats` | Only when `run.repeat` is above 1: one entry per selected check, in the order first selected, with its summary `outcome` (`pass`, `fail`, `flaky`, `invalid` or `not-run`, `DM-09`) and `counts` of its executions per outcome and of its executions not run. |
| `reloads` | Every reload done in the session between the run's start and end. |
| `logs` | Each machine's log excerpt for the whole run; empty in a parallel run, whose logs are each worker's. |
| `parallel` | Only in a parallel run (`RUN-08`, `ENV-02`): `asked`, the workers asked for with `--parallel`; `started`, the workers whose session reached `ready`; `memory`, what `ENV-02` read once `w1` was `ready`: `free_gb`, the machine's free physical memory, `game_gb`, the working set of `w1`'s game, `per_game_gb`, that plus a quarter, `reserve_gb`, the 2 GB left free, and `fits`, how many more games that leaves room for, or `null` when `w1` never became `ready`; and `workers`, one entry per worker asked for, `w1` to `wn`, each with its `name`, its `session_id` (`null` for a worker not started), its `state` at the run's end (`finished`, `failed` when its start failed, `broken` when its session broke during the run, or `not-started`), its `reason`, why it failed, broke or was not started, `null` for `finished`, its `executions`, how many check executions it ran, its `machines` as `session.machines` lists them, and its `logs`, its machines' log excerpts for the whole run, `logs/<worker>/<machine>.log`. |

### A check execution

| Field | Meaning |
|---|---|
| `check_id`, `name`, `tags` | From the check file as it was read for this execution. |
| `worker` | Only in a parallel run: the worker that ran this execution, `w1` to `w8` (`RUN-08`). Its `reason` concerns that worker's machine, and its `message` names the worker. |
| `repeat` | Which time the run executes this check, counting from 1: a check given more than once (`RUN-03`), or repeated (`OUT-02`), has 1, 2, ... in run order, so `check_id` and `repeat` name one execution. |
| `outcome` | `pass`, `fail` or `invalid` (`DM-01`). |
| `reason` | `null` for `pass`. Otherwise its `kind` (`DM-03`, `DM-04`, `DM-05`), a `message` that says what happened in one or two sentences, the `machine` it concerns when there is one, and `at`, the wall-clock time of the cause that decided the outcome, so the order of `DM-06` can be read from the file (`RES-05`). |
| `started_at`, `ended_at`, `duration_s` | Wall clock, from the start of `preparing` to the outcome. |
| `reload` | `partial` when the check ran after a reload that had a machine recompile a `CfgFunctions` function, until the next game restart (`RLD-05`), otherwise `full`. |
| `steps` | Every step in the order it started, nested steps after their parent, each with its path, the machine it ran on, its state, its start and end on the clocks of `OBS-05`, its duration, its error, and `slow`, `true` when its duration is above `run.slow_step_s` (`TIM-01`). A step that was running when the check ended has state `running` and no end. |
| `slow` | `true` when the execution's `duration_s` is more than half the check's `@timeout` (`TIM-01`). |
| `errors` | Every script error caught on any machine during the execution, from the start of its reset to the end of the wait for errors in flight, in the order of their wall-clock time, with its machine, text, file (empty for code that has none), line, stack (`file:line` and scope, outermost frame first), the check and step it was stamped with or attributed to (`P-05` step 7), whether the handler or the RPT scan caught it (`source`), whether an `expectError` block matched it, and its clocks. An error the RPT scan found has its `at.utc` to the second and `tick`, `time` and `frame` 0, which the RPT does not give. Errors during the reset and errors raised while compiling code the check sent are listed but do not decide a `script-error` (`ERR-03`). |
| `events` | Every event the check recorded with `skd_fnc_record`, on every machine, in the order of their wall-clock time: the machine, the event's name, its kind (`cba` or `mission`), its arguments as the machine received them (`DM-13`) and its clocks (`EVT-01`, `OBS-05`). Empty when the check recorded none. |
| `handed_over` | Only on the execution that handed the session over to a manual tester (`MAN-01`), which is `pass`: `machine`, the game client whose window to use, and `items`, the things to look for in the order the check gave them. The run ended after it, and the session was left up. |
| `evidence.failed_step` | The path of the step the outcome was decided in. |
| `evidence.observed` | The last value read on each machine by the wait or assertion that failed. |
| `evidence.attached` | The values the check attached with `skd_fnc_evidence`, kept for every outcome. |
| `evidence.logs` | The path of each machine's log lines for this check, `checks/<n>/<machine>.log`, kept for every outcome. |

## Example

```json
{
  "schema": "shakedown/result/1",
  "framework_version": "0.1.0",
  "run": {
    "id": "r-20261104-213706-1", "state": "finished",
    "started_at": "2026-11-04T21:37:06.123Z", "ended_at": "2026-11-04T21:37:19.880Z", "duration_s": 13.757,
    "selection": { "ids": [], "tags": ["US-012"] }, "repeat": 1, "slow_step_s": 10, "stopped_reason": null
  },
  "session": {
    "id": "s-20261104-213512",
    "setup": { "name": "dedicated-2", "mode": "dedicated", "clients": 2, "headless": 0, "world": "VR", "mods": ["cba", "agh"] },
    "machines": [
      { "name": "server", "kind": "server", "start": 1, "game_version": "2.22.154089 stable",
        "mods": [{ "mod": "cba", "patch": "cba_main", "version": "3.19.0.260811" }], "end_state": "ready" },
      { "name": "p1", "kind": "client", "start": 1, "game_version": "2.22.154089 stable",
        "mods": [{ "mod": "cba", "patch": "cba_main", "version": "3.19.0.260811" }], "end_state": "ready" },
      { "name": "p2", "kind": "client", "start": 1, "game_version": "2.22.154089 stable",
        "mods": [{ "mod": "cba", "patch": "cba_main", "version": "3.19.0.260811" }], "end_state": "ready" }
    ]
  },
  "summary": { "total": 1, "pass": 0, "fail": 1, "invalid": 0, "not_run": 0 },
  "checks": [
    {
      "check_id": "rope/US-012-hook-holds", "name": "US-012 A hook thrown at a wall holds a player's weight",
      "tags": ["US-012", "smoke"], "repeat": 1, "outcome": "fail",
      "reason": { "kind": "assertion", "message": "ropes attached to the wall: expected >= 1 on every machine; p2 read 0 for 10 s.", "machine": "p2", "at": "2026-11-04T21:37:19.650Z" },
      "started_at": "2026-11-04T21:37:06.200Z", "ended_at": "2026-11-04T21:37:19.700Z", "duration_s": 13.5,
      "reload": "full", "slow": false,
      "steps": [
        { "path": ["every machine sees the rope"], "machine": "server", "state": "failed",
          "start": { "utc": "2026-11-04T21:37:09.600Z", "tick": 412.5, "time": 301.2, "frame": 20311 },
          "end": { "utc": "2026-11-04T21:37:19.650Z", "tick": 422.6, "time": 311.3, "frame": 20817 },
          "duration_s": 10.05, "error": "ropes attached to the wall: p2 read 0", "slow": true }
      ],
      "errors": [],
      "events": [],
      "evidence": {
        "failed_step": ["every machine sees the rope"],
        "observed": { "server": 1, "p1": 1, "p2": 0 },
        "attached": [],
        "logs": { "server": "checks/1/server.log", "p1": "checks/1/p1.log", "p2": "checks/1/p2.log" }
      }
    }
  ],
  "not_run": [],
  "reloads": [],
  "logs": { "server": "logs/server.log", "p1": "logs/p1.log", "p2": "logs/p2.log" }
}
```
