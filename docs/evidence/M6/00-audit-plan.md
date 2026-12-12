# M6 plan: Airflow reprocess test and Airflow fixes (run_id 2026-12-12-M6)

**Goal (user).** "fix the airflow part as well, use pstack skills". The smallest change that meets it has three parts:
- One test of Airflow's own reprocess selection, run against the real metadata DB. This closes PLAN result 4.
- Two small Airflow fixes, each written test-first. `backfill.py` re-pauses a DAG it unpaused. A replay with a missing or corrupt raw file fails without retrying.
- One live drill.

There is no Makefile change, no CI change, and no change to what `ds` means.

## Principles applied (each leaf SKILL.md read this session)

| Principle | Choice it changed |
|---|---|
| principle-laziness-protocol | Re-pause reads the old pause state from the `dags unpause -o json` output (installed `set_is_paused` prints the old `is_paused`, or `[]` if already unpaused). That needs no extra CLI call and no `--repause` flag. There is one test file for selection, not two. |
| principle-subtract-before-you-add | Dropped the lagged-`ds` DAG change, `execution_timeout`, the IN_FLIGHT detector, `test_dag_is_serialized`, the enum-vs-choices assert, the Makefile line and the AuditFailed load test (see Dropped). |
| principle-fix-root-causes | L-008's first wrong step is `backfill.py` leaving a DAG unpaused that it found paused. The project has no live-schedule requirement (STATE says "DAGs paused"), so the fix goes there. The ERA5 lag mismatch only matters for a live schedule nobody asked for. |
| principle-boundary-discipline | `replay.jobs` names the failure (`NoRawFile`). The DAG, which is the Airflow adapter, decides that it does not retry. The library never imports Airflow. |
| principle-test-behavior-not-implementation | T1 asserts the set of dates the backfill would create (what `--dry-run` shows the operator) through `_do_dry_run`. It does not call the private `_get_dag_run_no_create_reason` row by row. T2 asserts the airflow CLI calls the script sends. T3 asserts the exception type Airflow receives, which is what Airflow branches on to decide a retry. |
| principle-prove-it-works | The drill runs the real stack and reads real hashes, run_log rows and pause state, not the script's own report. |
| principle-sequence-verifiable-units | Each unit is RED, then GREEN, then commit, then a mutation run on the committed fix (L-020). The drill runs only after T2 and T3 are committed. |
| principle-attack-the-premise | I tested the premise "the unpause can be removed or its live run suppressed" in source (findings F1 and F3) and it is false. So no more schedule levers get tried. |

## Corrections to the findings (go into docs, no code)
- A date that is IN_FLIGHT and skipped makes `wait()` time out with exit 2. It does not miscount, because `backfill_day_states` drops runs that `--no-backfill` lists.
- The unpause call is at `scripts/backfill.py:148`, not `:130`.
- A failed weather audit does not retry (`AirflowFailException`, try 1 only in `ops.run_log`). A marts `RuntimeError` does retry.

## Tasks

### T1. Test of Airflow's reprocess selection (closes PLAN result 4)
- **Owner:** `pipeline-tester`, model `claude-opus-5-5-high-fast`.
- **Skills:** poteto-mode via `/home/user/Downloads/Vertical/replay-engine/.claude/skills/poteto-mode/worker.md` (first kickoff line), principle-test-behavior-not-implementation, principle-laziness-protocol, pipeline-testing, orchestration, ponytail.
- **Files:** new `tests/dags/test_reprocess_selection.py`, about 40 lines. Start from the prototype `/tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/test_reprocess_selection.py`. Copy it into the brief now, because the scratchpad can be cleared. Drop its `test_dag_is_serialized`.
- **Fixture:**
  - Open `airflow.settings.Session()`.
  - Delete the `weather_hourly` dag_runs for 2024-01-01..2024-01-08.
  - Seed d1..d7 as in the table below and flush.
  - Yield, then `rollback()` and close.
- **Test:** `_do_dry_run(dag_id="weather_hourly", from_date=2024-01-01, to_date=2024-01-08, reverse=False, reprocess_behavior=b, session=...)`, parametrized over the 3 behaviours. It asserts the set of selected day numbers.
- **Hand-derived expectations** (from the official rule: `none` never recreates; `failed` recreates only failed runs; `completed` recreates failed and success runs; a running or queued latest run is never recreated; a date with no run is always selected):

| day | seeded run | none | failed | completed |
|---|---|---|---|---|
| 1 | backfill success | | | x |
| 2 | backfill failed | | x | x |
| 3 | scheduled success | | | x |
| 4 | scheduled failed | | x | x |
| 5 | manual failed | | x | x |
| 6 | backfill running | | | |
| 7 | backfill queued | | | |
| 8 | no run | x | x | x |

  So the expected sets are `none` {8}, `failed` {2,4,5,8} and `completed` {1,2,3,4,5,8}.
- **RED:** Airflow already behaves correctly, so the honest RED is a mutation. Monkeypatch `backfill._get_dag_run_no_create_reason` to ignore state. The `failed` case must fail (the prototype printed `{1,2,3,4,5,6,...} != {2,4,5,8}`, 1 failed and 4 passed). Save the output.
- **GREEN:** `cd /home/user/Downloads/Vertical/replay-engine && make test-dags` should report 18 passed (15 existing plus 3). Before and after the run, `select count(*) from dag_run` in the metadata DB must be equal, and no seeded rows may be left.
- **Caveat:** the test depends on the private `_do_dry_run` and `ReprocessBehavior`. Name the test so it says so. A rename in an Airflow upgrade that turns it red is the intended signal.
- **CI:** none needed. `tests/dags` is already collected (Makefile:30, ci.yml:50).

### T2. `backfill.py` re-pauses a DAG it found paused (L-008)
- **Owner:** `data-engineer`, model `claude-opus-5-5-high-fast`.
- **Skills:** worker.md, principle-laziness-protocol, principle-fix-root-causes, principle-test-behavior-not-implementation, orchestration, pipeline-testing, ponytail.
- **Files:** `scripts/backfill.py`, `tests/unit/test_backfill_script.py`.
- **Change** (about 4 lines):
  - `was_paused = any(row["is_paused"] for row in json.loads(airflow("dags", "unpause", step.dag_id, "-o", "json")))`.
  - After the `states is None` return, add `if was_paused: airflow("dags", "pause", step.dag_id)`, before `if failed: return 1`.
  - Do not pause on the timeout path, the AlreadyRunningBackfill path or the exit 3 path. Runs are still active there, and the scheduler stops scheduling task instances for a paused DAG (`scheduler_job_runner.py:1075`).
  - In the existing `root_backfill_argv` helper, change the `airflow` stub from `""` to `"[]"`.
  - The installed `deprecated_for_airflowctl` docstring says the decorator emits no user-facing warning. The `list_runs` call already parses CLI JSON stdout the same way.
- **Tests first** (the stub records every `airflow(...)` call, which is what Airflow receives). There are 4 new tests, so the file goes from 19 to 23:
  1. Unpause prints `[{"dag_id":"weather_hourly","is_paused":true}]` and wait returns all success. The calls end with `("dags","pause","weather_hourly")` and the exit is 0.
  2. Unpause prints `[]` (the DAG was already unpaused). No pause call is made and the exit is 0.
  3. Wait returns None. No pause call is made and the exit is 2.
  4. Wait returns one failed day. A pause call is made and the exit is 1.
- **RED:** tests 1 and 4 fail on today's code. **Mutation:** move the pause above the `states is None` check, and test 3 must fail.
- **Check:** `cd /home/user/Downloads/Vertical/replay-engine && uv run pytest tests/unit/test_backfill_script.py -q` should show 23 passed.
- **Limit (state it in docs):** the single live run that the scheduler creates when the DAG is unpaused still happens (`_skip_to_latest`; findings F3 and F4).

### T3. A replay with a missing or corrupt raw file fails without retrying
- **Owner:** `etl-developer`, model `claude-opus-5-5-high-fast`.
- **Skills:** worker.md, principle-boundary-discipline, principle-test-behavior-not-implementation, principle-laziness-protocol, pipeline-testing, orchestration, ponytail.
- **Files:** `src/replay/jobs.py`, `dags/weather_hourly.py`, `dags/quake_events.py`, `tests/dags/test_dag_integrity.py`, `tests/integration/test_jobs.py`.
- **Change:**
  - Add `class NoRawFile(RuntimeError): pass` next to `AuditFailed` (jobs.py:109) and raise it at jobs.py:152.
  - In each `land()`, wrap the lander call with `except (NoRawFile, RawIntegrityError) as err: raise AirflowFailException(str(err)) from err`.
  - Do not catch `ValueError` or `RuntimeError` broadly. R23 needs a plain `ValueError` to retry.
- **Tests first:**
  - In `test_dag_integrity.py`, reuse the monkeypatch pattern from `test_land_passes_the_replay_param_to_the_lander`, with the lander stubbed to raise. Parametrize over 2 DAGs × 4 exceptions (8 tests):
    - `NoRawFile` gives `AirflowFailException`.
    - `RawIntegrityError` gives `AirflowFailException`.
    - `ValueError("usgs: 1 features failed parsing")` propagates as `ValueError` and is not an `AirflowFailException`.
    - `RuntimeError("other")` propagates unchanged.
  - In `tests/integration/test_jobs.py:195,197`, change `pytest.raises(RuntimeError, match=...)` to `pytest.raises(NoRawFile)`.
- **RED:** the `NoRawFile` and `RawIntegrityError` cases fail before the DAG edit with "DID NOT RAISE". **Mutation:** change the except to `ValueError`, and the `ValueError` cases must fail.
- **Check:** `cd /home/user/Downloads/Vertical/replay-engine && make test-dags` should show 26 passed after T1. Then `make test-int`, which runs only `tests/integration/test_jobs.py`.

### D. Live drill: `--reprocess failed` on the real stack
- **Owner:** `pipeline-maintainer`, model `claude-opus-5-5-high-fast`.
- **Skills:** worker.md, principle-prove-it-works, pipeline-operations, orchestration, verification-gate, results-capture.
- **Window:** `weather_hourly` 2024-02-21..2024-02-23, local stack only. It is outside T1's window and the M3.1 chaos slice.
- **Steps, each with a UTC timestamp:**
  1. **Pre-checks.**
     - `airflow dags list -o json`: all 3 DAGs show `is_paused: true`.
     - `dags list-runs weather_hourly -s 2024-02-21 -e 2024-02-23 -o json`: 3 backfill runs, all success. Record their `start_date`.
     - `dags list-runs ... --no-backfill`: save it.
     - `airflow backfill create --dag-id weather_hourly --from-date 2024-02-21 --to-date 2024-02-23 --reprocess-behavior failed --dry-run`: lists 0 dates.
     - Save T0. Save `select table_name, ds, hash from ops.partition_hash where ds between '2024-02-21' and '2024-02-23'`.
  2. **Mark the middle day failed.** Send `PATCH /api/v2/dags/weather_hourly/dagRuns/<run_id for 2024-02-22>` with `{"state":"failed"}` (route at `dag_run.py:196` in 3.4.1). Re-run the dry-run. It must list exactly 2024-02-22.
  3. **Run** `uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-21 --to 2024-02-23 --reprocess failed --replay --no-downstream`. Expected output: `3 success, 0 failed []`, exit 0. `--replay` keeps it offline and deterministic.
- **Expected evidence:**
  - Exactly 1 new `ops.run_log` `published` row since T0, for ds 2024-02-22, and none for 02-21 or 02-23.
  - The 02-22 run is success with a new `start_date` and run_type backfill. The 02-21 and 02-23 `start_date` values are unchanged.
  - The `partition_hash` diff against step 1 is empty, there is one distinct hash per (table, ds), and `ops.rerun_hash_mismatch` = 0.
  - `airflow dags list -o json` shows weather_hourly `is_paused: true`, which proves T2.
  - Compare `--no-backfill` runs with the step 1 list and record any live run created at unpause (unverified today whether one appears).
- **Record:** `docs/evidence/M6/drill-reprocess-failed.md`, holding commands, outputs and SQL. Raw logs stay local and git-ignored.

### T4. Docs and ledger (after D)
- **Owner:** `pipeline-maintainer`.
- **Skills:** worker.md, principle-laziness-protocol, pipeline-operations, technical-writing via poteto-mode (unslop).
- **Files:** `docs/runbook.md`, `ledger/lessons.md` (L-008), `ledger/governance.md` (result 4).
- **Runbook:**
  - Lines 18-19: `backfill.py` now re-pauses a DAG it found paused, after the step ends. The one live run created at unpause still fails its audit while the ERA5 lag stands.
  - Add 3 lines near line 134. Only the latest run per date counts. A running or queued run is never recreated, and the symptom is exit 2 on timeout. `failed` also recreates a failed scheduled or manual run in place, rewriting it to run_type backfill.
- **L-008:** the unpause was verified as required from the 3.4.1 source (`dagrun.py` QUEUED to RUNNING requires `is_paused == false`). Add the re-pause. Correct "retry" for the weather audit.
- **Governance:** result 4 becomes MET, citing T1's commit and test count.

## Serialization constraints
- T1 and T3 both run in the scheduler container, which mounts only the main checkout's `dags/`, `src/` and `tests/`. A worktree is invisible to it. So T1 runs first, then T3, in the main checkout, one at a time.
- T1 holds row locks on `weather_hourly` dag_runs for 2024-01-01..08 for about 2 s. It never runs alongside the drill or any backfill.
- T2 runs only on the host. It may run alongside T1 with `isolation: worktree` (L-016) because it touches only `scripts/backfill.py` and its test.
- Every mutation check runs on a committed fix, restored with `git checkout -- <file>` (L-020).
- D starts only after T2 and T3 are committed, with nothing else running on the stack (one heavy job at a time). T4 follows D because it cites D's numbers.
- Each spawn needs a PLAN.md row first (L-021) with owner, skills, model, reviewer and check. Each kickoff's first line is `Read /home/user/Downloads/Vertical/replay-engine/.claude/skills/poteto-mode/worker.md before anything else.`, then the TRACE_CONTEXT line (L-017).
- **Review:** one `data-reviewer` plus `ponytail-review` for each code unit, and a separate `ponytail-review` on the tests.
- No `cicd-engineer` task, because no CI change is needed.
- Push only when the user asks.

## Dropped, with reason
- **Lagged `ds` for scheduled runs in weather and marts** (unpause-premise F2). It would make `ds` mean different things for different run types across 2 DAGs. It rests on an ERA5 lag that is unverified (5 vs 6 days, no primary source), and there is no live-schedule requirement. Revisit only if a live schedule is wanted, after citing the Open-Meteo docs.
- **Schedule levers** (future `start_date`, `max_active_runs`, a custom timetable, a skip in `land`, more retries). Finding F3 shows each one hides the failure or leaves a data gap.
- **IN_FLIGHT detection in `backfill.py`.** Exit 2 on timeout already surfaces it.
- **Pure-function test of `_get_dag_run_no_create_reason`.** It pins a private helper. T1 covers the same table at the level the operator sees.
- **`test_dag_is_serialized` and the Makefile line.** `_do_dry_run` raises `DagNotFound` loudly on its own, and the existing target already collects `tests/dags`.
- **Assert that the enum matches the `--reprocess` choices.** It compares one hand-typed list with another, and Airflow's CLI already rejects an unknown value.
- **AuditFailed load-task test.** That path is unchanged here, and live `ops.run_log` already shows audit failures on try 1 only.
- **`execution_timeout`.** No hang has been seen, the 15 min value was never measured, and the marts duration is unknown. Record it as a known gap.
- **Marts vs weather midnight race, marts retry bump, merging the DAGs.** These only matter under a live schedule, which T2 now ends after each backfill.
- **Reproducing unpause on a scratch metadata DB** (F6). Mutating the metadata DB is forbidden, and the drill's `--no-backfill` listing records the real effect.