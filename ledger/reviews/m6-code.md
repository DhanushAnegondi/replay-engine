# M6 reviews (verbatim returns, workflow wf_df411a9d-329; reviewers data-reviewer on Fable)

## T1: PASS

Skills loaded: agent-contract (injected command block); ponytail-review (injected command block); verification-gate (injected command block); de-design-principles (injected command block); poteto-mode (Read worker.md and SKILL.md from disk); principle-test-behavior-not-implementation (Read SKILL.md from disk)

Blocking: none

Later: none

Checks:

Status: PASS. T1 at 87de437 (test in 07c9c13) does what the plan asks; no blocking finding. I edited nothing and committed nothing, so there is no commit from me. Working tree clean before and after.
Goal: "fix the airflow part as well, use pstack skills"; T1 is the test of Airflow's own reprocess selection on the real metadata DB.
Checks (all run by me at 87de437):
- `make test-dags` three times: exit 0 each, `18 passed`, 0 skipped. The 3 new cases alone: `3 passed`.
- Metadata DB before and after those runs and after the mutant runs: `dag_run` 279, `probe_%` 0, `task_instance` 2183, and the 8 real `weather_hourly` rows for 2024-01-01..08 identical (diff empty).
- `uv run ruff check tests/dags/test_reprocess_selection.py` exit 0. `rg -n '^\s*(#|--)|"""'` on the test prints nothing (exit 1).
- Installed Airflow is 3.4.1. I read `_do_dry_run`, `_get_dag_run_no_create_reason`, `_get_info_list` and `_get_latest_dag_run_row_query` in the airflow-scheduler container. The plan's table matches the source: a run that is not success or failed is never recreated, `none` recreates nothing, `failed` recreates failed only, `completed` recreates both, a date with no run is always selected. `_do_dry_run` only reads, so the rollback is enough.
Test (RED reproduced independently, on the committed test, in memory, no repo file touched): 5 mutants of the selection rule, each exit 1.
- State ignored: 2 failed, `{1,2,3,4,5,6,...} != {2,4,5,8}`. Same as the builder's RED, and for the right reason (an assertion, not an import error).
- Running and queued runs allowed: 3 failed. `failed` treated as `completed`: 1 failed. `none` recreating failed runs: 1 failed (this kills the `none` case the builder's mutant left green). `completed` treated as `failed`: 1 failed.
Principles: principle-test-behavior-not-implementation shaped the verdict. The test asserts the set of dates a dry run shows the operator, with expectations taken from the plan's hand-derived table, and it fails on each behaviour break above. Its dependence on a private function is stated in the test name, as the plan required.
ponytail-review: What this change does: it seeds 7 fake runs in a transaction, asks Airflow which dates each reprocess mode would rerun, and rolls back. No must-fix. Should fix: the unexercised wait helper (lines 31-37). Verdict: Ship. Lean: -8 lines possible.
Problems noticed: none beyond the `later` list.
Open: the 120 s wait branch is unproven. Whether the builder's own mutation ran after its commit cannot be shown from git; my mutants did. No flake seen in 4 runs, which is a small sample. The verdict still has to be written to `ledger/reviews/` by the lead (L-011); the separate `ponytail-review` on tests named in PLAN M6.1 is covered by the section above only if the lead accepts one reviewer for both.
Files: /home/user/Downloads/Vertical/replay-engine/tests/dags/test_reprocess_selection.py, /home/user/Downloads/Vertical/replay-engine/docs/evidence/M6/tdd/T1.md

## T2: PASS

Skills loaded: poteto-mode worker.md (Read); poteto-mode SKILL.md (Read); principle-test-behavior-not-implementation SKILL.md (Read); ponytail-review (injected command block, named per L-019 amended); verification-gate (injected command block); agent-contract (injected command block); de-design-principles (injected command block)

Blocking: none

Later: ['/home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_df411a9d-329-1/tests/unit/test_backfill_script.py:142 - the PAUSED fixture uses JSON `true`, but installed Airflow 3.4.1 prints the string: `AirflowConsole().print_as(..., output="json")` run in the airflow-scheduler container gave `[{"dag_id": "weather_hourly", "is_paused": "True"}]` (`_normalize_data` turns every value into `str`). Today\'s code is right only because a non-empty string is truthy. Evidence: a scratch copy with `row["is_paused"] is True` passes all 23 tests and returns False on the real string, so it would never re-pause. Fix: make the fixture `"is_paused": "True"`.', '/home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_df411a9d-329-1/scripts/backfill.py:148-150 - a DAG in 3.4.1\'s draining state (is_paused false, is_draining true; set only through the API, `models/backfill.py:769`, `dag_run.py:849`) is matched by `dags unpause` (`dag_command.py:279`) and printed as `"is_paused": "False"`, which is truthy. The script then pauses a DAG it did not find paused. Nothing in this project sets draining, so no user hits it today. Fix if draining is ever used: `row["is_paused"] == "True"`.', "/home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_df411a9d-329-1/scripts/backfill.py:166-167 - the pause runs while the one live run created at unpause may still be running. The scheduler picks task instances only where `~DM.is_paused` (`scheduler_job_runner.py:1075`), so that run could sit in running until the next unpause. The plan accepts the live run as a limit. Drill D should record that run's state after the script exits.", '/home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_df411a9d-329-1/scripts/backfill.py:166-169 - the pause call comes before the summary print. If `dags pause` fails, the script exits 3 and the operator never sees the success and failed day counts. Swapping the two statements fixes it.']

Checks:

Status: done. Verdict PASS on T2 at worktree head b34fe3b (fix 8bdf4f5), branch worktree-wf_df411a9d-329-1. I edited nothing and committed nothing, because a reviewer has no change to commit.
Changed: none. Scratch copies only, under /tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/t2review.
Checks (all run in /home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_df411a9d-329-1):
- `uv run pytest tests/unit/test_backfill_script.py -q`: exit 0, 23 passed, repeated 3 more times with the same result.
- `uv run pytest tests/unit -q`: exit 0, 94 passed.
- `uv run ruff check` and `uv run ruff format --check` on both files: exit 0.
- `rg -n '^\s*(#|--)|"""'` on both files: exit 1, no hits.
- Airflow 3.4.1 source read in the airflow-scheduler container: `set_is_paused` prints the old state, or `[]` when nothing matched; `-o json` stdout is exactly `[]\n` or one JSON line; no prompt without the regex flag; the scheduler skips paused DAGs at `scheduler_job_runner.py:1075`. The code matches the plan on all four exit paths.
Test: RED reproduced by me on a scratch copy of the 8bdf4f5^ script: exit 1, 2 failed and 21 passed, both on `calls[-1] == PAUSE`, which is the named behaviour. The builder's mutation evidence in `docs/evidence/M6/tdd/T2-mutation.txt` shows 1 failed on the timeout test; it was run after commit 8bdf4f5 and the tree is clean. I did not rerun that mutation.
Principle: principle-test-behavior-not-implementation shaped the review. The tests assert the CLI calls Airflow receives and the exit code, and each "never pauses" case is paired with one that does. The same principle produced the first later finding: the fixture is not what Airflow really prints.
Problems noticed: 4, all later (see list). The main one is that `is_paused` arrives as the string "True", not a boolean, and the fixture hides that.
Open: the real `airflow dags unpause -o json` was not run against the live stack, since it changes the metadata DB; drill D owns that. No flake source found: no timing, no shared metadata state, no serialization. The lead persists this verdict to `ledger/reviews/`.

## T3: PASS

Skills loaded: ponytail-review (injected command block); verification-gate (injected command block); agent-contract (injected command block); de-design-principles (injected command block); orchestration (Skill tool); pipeline-testing (Skill tool); poteto-mode (Read worker.md and SKILL.md); principle-test-behavior-not-implementation (Read SKILL.md); principle-boundary-discipline (Read SKILL.md)

Blocking: none

Later: none

Checks:

Goal: "fix the airflow part as well". T3 makes a replay with a missing or corrupt raw file fail at land without retry. Verdict PASS at HEAD 5b28943 (fix f8b8f59). I edited no files and made no commit; git status is clean.

Status: done (review). Reviewer of record for M6.3 is data-reviewer; the lead persists this verdict to ledger/reviews/.

Checks (all run by me, measured):
- `make test-dags`: 26 passed, exit 0. Repeated 3 more times with T1's file first: 26 passed each. New test alone (`-k fails_without_retry`): 8 passed. No flake seen; the test touches no metadata rows and monkeypatch restores the task globals.
- `make test-int`: 100 passed, exit 0 (the target collects all of tests/integration, not only test_jobs.py as the plan says).
- `uv run pytest tests/unit -q`: 90 passed, exit 0.
- `ruff check` and `ruff format --check` on the changed files: clean, exit 0.
- RED reproduced on a container copy with the two DAGs at f8b8f59^: 4 failed, 19 passed, exit 1. The failing cases are no_raw_file x2 and raw_integrity x2, each because the lander's own error reached the caller. That is the right reason.
- Mutation reproduced on a container copy of the committed DAGs (except changed to ValueError): 4 failed, 19 passed, exit 1. The failing cases are no_raw_file x2 and value_error x2. The copies lived in /tmp inside the scheduler container and were removed; the repo was not touched.

Airflow 3.4.1 source (airflow/sdk/execution_time/task_runner.py in the scheduler container):
- Line 1736 catches AirflowFailException and sets FAILED with the comment "task should not retry".
- Any other exception goes to `_handle_current_task_failed`, which returns UP_FOR_RETRY when the server says should_retry (line 2111).
- So R23 holds: a plain ValueError from `_refuse_rejects` (/home/user/Downloads/Vertical/replay-engine/src/replay/jobs.py:176-179) is not caught by `except (NoRawFile, RawIntegrityError)` and still retries. The value_error test case pins this and asserts the same object propagates unwrapped.

ponytail-review: Looks good. Ship. The diff is 3 lines of library code and one except clause per DAG. Two callers do not justify a shared helper. jobs.py imports no Airflow.

Principles that shaped the review:
- test-behavior-not-implementation: I accepted the test because it asserts the exception type Airflow branches on, and it pairs the two fail-fast cases with two that must propagate. I checked both imagined edits by running them.
- boundary-discipline: I checked that the Airflow exception appears only in the DAG adapter.

Not examined: a live task run showing try 1 only in ops.run_log (that is drill D's job); T1 and T2 code; the evidence commit 5b28943 beyond reading T3.md.

Open: none blocking. Five later items are listed.

## Drill D independent check (governor on Fable): PASS

Skills loaded: poteto-mode (Read /home/user/Downloads/Vertical/replay-engine/.claude/skills/poteto-mode/worker.md and SKILL.md); principle-prove-it-works (Bash cat of .claude/skills/principle-prove-it-works/SKILL.md, full file; no Skill tool in this agent); pipeline-operations (Bash cat of .claude/skills/pipeline-operations/SKILL.md, first 60 lines; no Skill tool); verification-gate (harness-injected command block, L-019 amended); agent-contract (harness-injected command block, L-019 amended); results-capture: NOT loaded (listed on the M6.4 row; I captured nothing, so I did not read it)

Later:
- /home/user/Downloads/Vertical/replay-engine/docs/evidence/M6/drill-reprocess-failed.md:61 says the pre-drill ops.partition_hash query returned '51 rows'. It does not reproduce: I get 60 rows with logged_at <= T0 (core.quake_event 9, core.weather_hourly 15, mart.quake_daily 18, mart.weather_daily 18) and 61 now. No expected result depends on this count, and the 13 distinct (table, ds, hash) triples match, so I did not fail the drill on it. Correct 51 to 60.
- Same file, lines 34-38 and 142-143: the '[]' under 'list-runs --no-backfill' only reproduces with a window filter. Unfiltered, the command returns the 2 failed scheduled runs that section 4b lists. With `--start-date 2024-02-21 --end-date 2024-02-24` it returns []. The doc should print the exact command.
- Same file, line 61: 'Distinct (table, ds, hash) in `1e`' should read `1f`.
- Hash claim wording: 'one hash per table/day' holds for 11 of 12 table/days. core.quake_event 2024-02-23 has 2 hashes (702b2fda with 73 rows, ae7051c0 with 71 rows). The doc discloses this in note 1 and it predates T0; the cause is still unverified and has no owner.
- Trace: the drill agent (a2d321a5908fd1f1a) made Skill calls for verification-gate (trace L4301) and results-capture (L4302) and Read poteto-mode (L4297-4298) and principle-prove-it-works (L4303). It made no Skill call for pipeline-operations; that skill is preloaded by the agent's frontmatter (.claude/agents/uni-de/pipeline-maintainer.md), which L-019 as amended accepts. Not a violation.
- I did not append a row to ledger/governance.md. This step was scoped read-only to re-verifying drill D, and the M6.5 governor gate owns that row. I changed no file and made no commit.

Checks:

Goal: "fix the airflow part as well". This step re-derives drill D (M6.4) read-only. Verdict PASS: every headline number reproduces on the live stack (measured, DB time 2026-12-12 06:33:38Z, HEAD 4b176a1, working tree clean). One non-headline count in the doc is wrong (51 should be 60, see later).

Commands, all exit 0:
1. `docker exec replay-engine-postgres-1 psql -d warehouse` (read-only selects):
 - ops.run_log rows with logged_at > 2026-12-12T06:31:27Z: exactly 1. weather_hourly, ds 2024-02-22, run backfill__2024-02-23T00:00:00+00:00, try 6, published, 240 read / 240 written, logged 06:32:05.80591Z. Matches the doc.
 - weather_hourly run_log rows per ds: 02-21 = 5 (max try 5), 02-22 = 6 (max try 6), 02-23 = 5 (max try 5). 15 rows before T0. Matches.
 - ops.partition_hash rows since T0: exactly 1. core.weather_hourly 2024-02-22 try 6, 240 rows, hash 7ba5d36e...046b, equal to the pre-drill hash. Matches.
 - Distinct hashes per (table, ds), window 02-21..23: 11 of 12 have 1; core.quake_event 2024-02-23 has 2. The 13 distinct (table, ds, hash) triples are identical to the doc's 1f list, so the before/after diff is empty.
 - `select count(*) from ops.rerun_hash_mismatch` = 0. Matches.
2. `docker exec replay-engine-airflow-scheduler-1 airflow dags list-runs weather_hourly -o json`:
 - backfill__2024-02-22 (logical 02-21) success, start 2026-12-12T00:32:57.431665Z. Unchanged.
 - backfill__2024-02-23 (logical 02-22) success, start 2026-12-12T06:32:02.887425Z, end 06:32:06.272981Z. Moved from 00:33:01.252999Z.
 - backfill__2024-02-24 (logical 02-23) success, start 2026-12-12T00:33:01.253962Z. Unchanged.
 - 2 scheduled runs, both failed, started 2026-12-11T23:11:49Z and 2026-12-12T00:00:00Z, both before T0.
3. airflow metadata `dag_run` table (psql -d airflow): run_type is backfill for the 3 window runs and scheduled for the other 2. No run of any other type started after T0. Matches 4b.
4. `airflow dags list -o json` and `select dag_id, is_paused from dag`: daily_marts, quake_events, weather_hourly all paused (True / t). Matches.
5. `airflow dags list-runs weather_hourly --no-backfill --start-date 2024-02-21 --end-date 2024-02-24 -o json` -> [].

Not re-verified: steps 2 and 3 of the drill (the REST PATCH to failed, the dry-run listing 2024-02-22, the script's `3 success, 0 failed []`). Those are one-time events; rerunning them would write to the stack. Their after-state (new start_date, try 6, 1 new row) is what I measured.

Principle that shaped a decision: principle-prove-it-works. I queried the live warehouse and Airflow metadata instead of trusting the pasted outputs in the doc, which is how the 51-vs-60 count surfaced.

Handoff:
Status: done
Changed: none (read-only)
Checks: items 1-5 above, each exit 0
Test: none written
Problems noticed: /home/user/Downloads/Vertical/replay-engine/docs/evidence/M6/drill-reprocess-failed.md:61 wrong count (51, measured 60); lines 34-38 command shown without its window filter; core.quake_event 2024-02-23 has 2 hashes, cause unverified
Open: governance row for M6.4 not written (M6.5 governor gate); doc corrections go to pipeline-maintainer; I did not load results-capture

## Fact-check of M6 docs (fact-checker, Sonnet): FIX

Blocking: ['docs/evidence/M6/tdd/T2.md:3 "Fix commit 8bdf4f5" -> the fix commit is b76bbc7 (git log; README, runbook and lessons all cite b76bbc7). 8bdf4f5 is a commit object that is not an ancestor of HEAD (git merge-base --is-ancestor exit 1), so the evidence file points at an unreachable commit. Replace 8bdf4f5 with b76bbc7.']

Later: ['README.md:507 "lessons (L-001 to L-019)" -> ledger/lessons.md now runs to L-023. The line is stale from before M6 and is not part of the M6 diff.', 'docs/evidence/M6/drill-reprocess-failed.md note 2 and README.md:52 "Drill D saw none" -> true. The drill file itself says why none appeared is inferred, not tested, so the "may create one live run" wording is correctly hedged. No change needed.', 'T1.md "279 dag_run rows before and after" -> could not be rechecked, because the rows have changed since. I did not edit anything.']

Checks: ["Read-only run at HEAD 53898a5, git status clean at start.", "Test counts rerun with my own commands, all match README.md and docs/demo/test-output.md. `uv run pytest tests/unit -q` gave 94 passed (exit 0), `make test-dags` 26 passed, `make test-int` 100 passed, `make test-spark` 5 passed. Total is 94+100+26+5 = 225. The 26 dags tests are 15 + 3 + 8, matching governance.md. Timings differ by run (0.56 s vs 0.78 s and so on), which is normal.", "Airflow 3.4.1 source in the scheduler container (`airflow.__version__` printed 3.4.1) confirms each behaviour claim:", "`_get_dag_run_no_create_reason` (models/backfill.py:316-325): a non-success, non-failed run is IN_FLIGHT, `none` never recreates, `failed` recreates only failed runs, `completed` recreates success and failed runs.", "`_get_dag_run_no_create_reason` also gives the behaviour for a running or queued run: it is never recreated, and a date with no run is always selected.", "`_get_latest_dag_run_row_query` (:298-313) takes one latest run per date, so only the latest run per date counts.", "`_handle_clear_run` (:614-652) clears the run and sets run_type=BACKFILL_JOB, so a failed scheduled or manual run is rewritten as a backfill run.", "`dagrun.py` moves a QUEUED run only when `DagModel.is_paused == false()` (:871) and `not_(Backfill.is_paused)` (:901). This supports the claim that the unpause is required.", "`set_is_paused` (cli dag_command.py:267-307) returns `[]` when the DAG is already in the target state, and otherwise returns old is_paused values. The re-pause logic in `backfill.py:148-168` depends on both.", "Drill D numbers rechecked read-only against the live DB. `ops.rerun_hash_mismatch` is 0, and `ops.run_log` published counts are 02-21:5, 02-22:6, 02-23:5. There are 13 distinct (table, ds, hash) rows, matching the dedup list. `airflow dags list -o json` shows all 3 DAGs paused.", "`docker-compose.yml:6` is the FabAuthManager line. The `dag_run.py:196` PATCH route exists at 3.4.1.", "Code flow in `scripts/backfill.py` matches the docs: the re-pause comes after `wait` returns states and before the failed-day return. Timeout is exit 2, and the CLI error path `checked` exits 3 with no re-pause.", "README and runbook relative links: all resolve, nothing MISSING. Cited commits 07c9c13, f8b8f59 and b76bbc7 exist and are on main.", "T1-red.txt shows 2 failed, 16 passed, which matches T1.md and governance.md. T2-red.txt shows 2 failed, 21 passed, which matches T2.md."]

Fixed in 18b7587 (T2.md commit cite, lesson range).
