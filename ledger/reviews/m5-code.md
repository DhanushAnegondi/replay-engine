# M5 code reviews T1-T8 (verbatim verdicts, workflow wf_05566575-e62, code-reviewer on Sonnet)

Each task: builder (project agent, Sonnet) then an independent code-reviewer that re-ran the tests. JSON fields copied as returned.

## T1: pass=True commit=7845ebc

Blocking:
- none

Later:
- T1.md says the restore used `git checkout -- src/replay/jobs.py`, which also dropped the uncommitted fix. The report is honest about it, and the re-run (19 passed) covers it. Process lesson only: commit the fix before the mutation.
- The check runs only on freshly fetched bodies. An adopted or existing file is not validated at land time. This is T4's scope and the plan says so.
- `check: Callable[[bytes], object]` throws away the parse result, so each body is parsed twice (once to land, once in the job). The cost is small and the plan chose it on purpose.

Evidence:

The diff is limited to src/replay/jobs.py, tests/integration/test_jobs.py and docs/evidence/M5/tdd/T1.*. No change touches docs/design.md, docs/runbook.md or README.md.

The change matches the plan's snippet: `_land` gains a `check` argument and calls `check(payload)` before `store.land`. `land_weather` passes `parse_weather(p, range(len(cities)))` and `land_quakes` passes `parse_quakes`. `_land` has only those two callers.

I ran `TEST_ADMIN_DSN=... uv run pytest tests/integration/test_jobs.py -q` and got 19 passed in 2.12s. `uv run ruff check .` printed "All checks passed!".

T1.red.txt shows both new tests failing with "Failed: DID NOT RAISE ValueError" at test_jobs.py:163 and :175, with 2 failed and 17 deselected. That is an assertion on the named behaviour, not an import error.

T1.mut.txt shows 2 failed after the `check(payload)` line was deleted.

The expectations are hand-derivable from the plan. The first test expects ValueError, no registered file, no *.json.gz on disk, a retry that lands one file, and the run-log row `("r1","published",66,66,0,0)`. The plan says the fixture has 66 features, counted by hand. The weather twin expects ValueError and nothing landed.

Both tests fail without the fix, because a file would land. The first test also covers the retry path. I did not run the spark or DAG tests, since no DAG or Spark file changed. I did not touch the warehouse beyond the test database the test fixtures create.

## T2: pass=True commit=0fb4d04

Blocking:
- none

Later:
- A quake file with a permanently malformed feature now blocks that day on every retry, because stage re-reads every landed file. This is the intended R19 behaviour. T7 should put the recovery step in the runbook, and the design.md line ~57 change is also T7's.
- rows_rejected stays 0 in the failed run_log row because the failure path logs an empty Staged. The rejected count appears only in the alert detail and the exception message. This is a known limit and is acceptable.
- The plan's '1 of 2' wording and its 'and not written' mutant were wrong. The builder documented both deviations in T2.md, and the substitutes are sound.

Evidence:

git show --stat 0fb4d04: 11 files, only src/replay/jobs.py (+4), src/replay/parse.py, the 2 test files and docs/evidence/M5/tdd/T2.*. Nothing in design.md, runbook.md or README.md changed. I re-ran tests/integration/test_jobs.py with TEST_ADMIN_DSN (21 passed), tests/unit/test_parse.py (21 passed) and uv run ruff check . (All checks passed). The only untracked item is .claude/worktrees/, which is not part of the commit. T2.red.txt shows 'Failed: DID NOT RAISE ValueError' on the new assertion, not an import error, and T2.md records the unit RED (caplog, 2 failed) and the mutation (guard weakened to `rejected == read`, the one-bad-feature test went red, then restored). The expectations are hand-derivable: 66 + 2 features gives 68, 5 of 5 for the drift case, and the collapsed-count test expects 68/66/0/2. The drift test would fail against the old code, which publishes an empty day. The fix is 4 lines in jobs.py plus one log call. I found no comments or docstrings added. The raise happens before the write, and the existing failure handler rolls back the stage transaction. The tests confirm the published day's hash is unchanged. I did not run make test-spark or make test-dags (no DAG or Spark change), and I did not touch the warehouse beyond the test DB the integration tests create.

## T3: pass=True commit=d6c3668

Blocking:
- none

Later:
- tests/dags: test_load_runs_after_a_skipped_land has a stale name and load keeps trigger_rule=none_failed; harmless now that land is never skipped, but rename or tighten in a cleanup or the docs task.
- docs/runbook.md still says land is skipped on replay (docs task T7 must update it); also ledger/handoffs/M2.md mentions it, which is history and can stay.
- RED is a TypeError for the missing keyword, not a behavioural assertion. Acceptable because the parameter did not exist; the mutation check supplies the behavioural proof (offline stub fires: AssertionError network call during replay).
- Mutation was done with git checkout that wiped the uncommitted implementation. It was re-applied and the file rerun (23 passed), so no harm, but commit the implementation before mutating next time.
- No test drives the DAG land task with replay=True end to end; DAGs were only imported (make test-dags). Drill D1 covers it.

Evidence:

git show --stat d6c3668: 11 files (src/replay/jobs.py, 2 DAGs, scripts/backfill.py help text, tests/integration/test_jobs.py, 6 T3 evidence files); no changes to docs/design.md, docs/runbook.md or README.md. Diff read in full: _land raises RuntimeError inside the fetch branch when replay is set, before fetch(), so replay+refetch is refused too. The _land edit is 3 lines. Both land_* functions pass replay through. The DAGs drop AirflowSkipException and pass replay=params["replay"]. Re-ran: integration tests/integration/test_jobs.py gave 23 passed. uv run ruff check . gave All checks passed. make test-dags gave 11 passed. T3.red.txt shows 2 failed with TypeError unexpected keyword 'replay' (test_jobs.py:174 and :194). T3.mut.txt shows the missing-file test failing with AssertionError network call during replay (1 failed, 1 passed) after removing the replay branch. Expectations are hand-derivable: the hashes after wipe and replay must equal the pre-wipe hashes because the bytes on disk are the same; count(raw.landed_file)==2; the missing usgs file must raise RuntimeError matching 'replay never fetches' for both replay and replay+refetch; the weather file is adopted (len==1); store.files('usgs') stays empty. The tests fail for the real defect, because with the offline stub any fetch raises AssertionError. wipe_warehouse_state truncates raw, stage, core and ops except core.city and ops.schema_migration, which matches the plan (and is slightly broader: it also covers other raw/stage/core/ops tables). grep found no remaining AirflowSkipException in live code (only in .claude/worktrees copies). Did not touch the warehouse or run the DAGs. Not run: make test-spark (not relevant to this task) and the full unit suite."

## T5: pass=True commit=9675d00

Blocking:
- none

Later:
- T5.md says the fix was uncommitted during the mutation check, so the GREEN line for the whole-file run is the builder's word. I re-ran it myself and it passed.
- The docs quote is from the builder's fetch. I did not re-fetch the FDSN page.
- The filter only drops rows at or after the next midnight. It does not check the start side. That is fine because starttime is inclusive and the plan did not ask for it.
- The plan's D6 live check, whether USGS cuts endtime to whole seconds, is still open. T5 does not depend on it.

Evidence:

git log shows e730534 (fix, test, T5.md) and 9675d00 (drops one redundant assert in the test). The stat shows only src/replay/jobs.py, tests/integration/test_jobs.py and docs/evidence/M5/tdd/T5.md changed. docs/design.md, docs/runbook.md and README.md are untouched (empty diff stat). I ran tests/integration/test_jobs.py with TEST_ADMIN_DSN set: 24 passed in 2.78s. `uv run ruff check .` printed "All checks passed!". I did not run make test-spark or make test-dags, because T5 touches neither. T5.md has a RED trace: AuditFailed ... stage.quake_event:in_window=1, an assertion-level failure on the named behaviour, not an import error. It also has a mutation check that repeats the same failure with the filter line deleted. The test expectations (67 read, 66 written, 1 collapsed; NEXT_DS 1/1/0/0; core rows [(DS,66),(NEXT_DS,1)]) are hand-derivable from the fixture, which has 66 features, plus one added midnight feature. The code change is one `end` computation and one list comprehension in QuakeJob.stage. It is naive UTC, which matches parse.EPOCH, and `read - written` gives the collapsed count. I found no scope creep, no extra abstraction and no data-loss path: the dropped row is re-fetched by the next day, because starttime is inclusive. I did not touch the warehouse or the DAGs.

## T6: pass=True commit=90a7fe1

Blocking:
- none

Later:
- T7 should state in R18 and R21 that a quake revision with an equal `updated` is decided by `row_sha256`, as the builder noted.
- The quake test's last assertion compares the two logged hashes. That is the same fact as the `current_hash` assertion, so it adds little. Keeping it is harmless.
- `input_digests` has no `ops.run_log` ordering tiebreak beyond `logged_at`. This is fine on a fresh test database, and I saw no flake in two runs.

Evidence:

The commit touches only `tests/integration/test_jobs.py` and four `docs/evidence/M5/tdd/T6*` files. It does not touch `docs/design.md`, `docs/runbook.md`, `README.md`, any source file, the DAGs or the warehouse. I did not run `make test-dags` or `make test-spark`. They do not apply because no source or DAG changed.

I ran `uv run pytest tests/integration/test_jobs.py -q` with `TEST_ADMIN_DSN` set. It printed `26 passed in 3.03s`. I ran `uv run ruff check .`, which printed `All checks passed!`.

`T6.md` honestly says there was no RED for the new behaviour. The plan allows this, because the tests describe current behaviour. The evidence is in `T6.mut.txt`.
- **Weather:** the hash assertion went red after a one-value change to the refetched copy.
- **Quake:** the hash assertion went red after `mag += 0.1` together with `updated += 1`. The `T6.md` text says the first attempt, with `updated` unchanged, survived, and it gives the reason: ties fall to `row_sha256`. I did not re-run the mutations. The recorded assertion failures match the `T6.mut.txt` output.

The expectations are hand-derivable.
- **Weather:** the input digest is the `sha256` of the body.
- **Quake:** the digest is the `sha256` of the sorted joined file shas. The test builds it with the same formula as the existing collapsed-count test.
- Both tests assert 2 raw files after the refetch, a different input digest, and a hash equal to `before`. A real defect would fail them: a hash that depended on the envelope would change after the refetch, and a refetch that did not land a second file would break the file-count assertion.

Ponytail review: the diff adds 54 lines, which are two tests and two small helpers. There is no comment or docstring, no wrapper layer and no speculative code. The only finding is a duplicate assertion in the quake test, and it is not blocking. I found no bug or data-loss path.

## T8: pass=True commit=c723bea

Blocking:
- none

Later:
- Migration 003 is not applied to the warehouse. It has to be applied at deploy (L-007) before the next quake run that fetches includedeleted, or a deleted row will violate the old status check and mag_type NOT NULL. No test mutates 003; the schema RED run is its only cover.
- The evidence says it is unverified that USGS stamps a deletion with a higher `updated` than the earlier revision. R20 has a fallback for this case, but the repo holds no real example of a flip.
- A deleted event that comes back with a null magnitude, latitude or depth would fail valid_row and hold the whole day. All 38 sampled deleted events had these fields, so this is only a risk.
- The integration mart test fakes Spark, so the mart count drop is covered only by tests/spark, which I did not run, and by the dq reconcile tests.
- The stale 'not built' entry for USGS deletions is left to T7.
- ruff format --check still flags test_jobs.py from T5 and T6 hunks, not T8.

Evidence:

Commit c723bea touches 20 files: src/replay/sources.py and spark_marts.py, two dq SQL files, migration 003, 6 test files and docs/evidence/M5/tdd/T8.*. `git show --stat -- docs/design.md docs/runbook.md README.md` prints nothing, so those three are untouched. Re-runs: `uv run pytest tests/unit -q` gave 82 passed. Integration test_jobs, test_dq, test_schema and test_migrate with TEST_ADMIN_DSN gave 79 passed. `uv run ruff check .` was clean. I did not run make test-spark or make test-dags: spark writes to the warehouse, which I was told not to touch, and the DAGs are unchanged. T8.red-int.txt shows the new jobs test failing with AuditFailed on valid_row at src/replay/jobs.py:229, a failure for the right reason. T8.md records the unit RED as KeyError 'includedeleted', and the spark RED as CheckViolation on quake_event_status_check. T8.mut.txt shows three mutations: the spark filter removed gives 2 failed, the reconcile filter removed gives 2 failed, and the includedeleted param removed gives 1 failed. The test expectations are hand-derivable: 66 core rows with 65 not deleted, a mart of (2,1,5.123) from rows made in the test, and (3,3,4.5) with one of 4 events deleted. The diff is minimal: one param, one SQL filter in each of spark_marts and reconcile, a valid_row relaxation, and a migration limiting the null mag_type to deleted. jobs.py is correctly left unchanged because the newer-wins MERGE already applies a higher `updated`. The change to the bad_status test case from 'deleted' to 'rumoured' is justified because 'deleted' is now valid.

## T4: pass=True commit=7504ef9040e2d1f176c4800c478eab91b648d1a5

Blocking:
- none

Later:
- docs/evidence/M5/tdd/T4.md: the RED and mutation results are only a written summary, because the raw log was deleted. The plan said to keep the output locally, and the summary names the right exception types, so this is not blocking.
- The mutation was `except KeyError`, not the plan's 'remove the try block'. It is equivalent in effect. The mutation also ran on the uncommitted tree before a re-apply, which the builder disclosed.
- The builder skipped its own ponytail-review. I did it here and found nothing to fix.
- src/replay/raw.py:52 and :69 repeat the same except tuple. This is fine at two sites, and the plan asked for exactly this wrap.

Evidence:

I ran these in the worktree /home/user/Downloads/Vertical/replay-engine/.claude/worktrees/wf_05566575-e62-1.
- `git show --stat 7504ef9` changes 3 files: src/replay/raw.py (+4/-1), tests/unit/test_raw.py (+21) and docs/evidence/M5/tdd/T4.md (new). docs/design.md, docs/runbook.md and README.md are untouched, so there is no scope creep.
- `uv run pytest tests/unit/test_raw.py -q` gives 9 passed.
- `uv run ruff check .` reports "All checks passed!".
- `git status` is clean.
- The change wraps `gzip.decompress` in `adopt` with `except (OSError, EOFError, zlib.error) as err: raise RawIntegrityError(f"{path}: unreadable") from err`. This matches the T4 spec and the existing `read()` wrap at raw.py:69. `zlib` is already imported.
- The raise happens before `land()`, so nothing is registered. Both new tests assert `store.conn.calls == []`.
- The tests use hand-derived inputs: junk bytes `b"junk, not gzip"` and `gzip.compress(PAYLOAD)[:10]`. The truncated file gets a valid name through `_valid_gzip_name`, so the failure comes from decompression and not from the name check. Neither test copies output from the code.
- Both tests would fail for the real defect. The unchanged code raises `BadGzipFile` (an `OSError`) and `EOFError`, not `RawIntegrityError`.
- T4.md records the RED run (2 failed, 7 passed, with the exception types named), the GREEN run, and a mutation check.
- I did not re-run RED or the mutation. I judged them from the diff logic.
- Integration, spark and dags suites are not relevant to this change and I did not run them.
- I did not touch the warehouse or the DAGs.

# M5 ponytail-review (workflow wf_b0437cb1-7be): code on Fable, tests on Sonnet, separately

## code: FIX (skills loaded: ponytail-review, verification-gate)

- BLOCKING src/replay/jobs.py:173: T1 and R19 do not fit together. The land check for quakes is `parse_quakes`, which only raises when the body is not a FeatureCollection. A body with one unparseable feature passes the check and lands. R19 then fails the day at load (jobs.py:339). `QuakeJob.stage` reads every landed file of the day (jobs.py:332), and raw is append-only, so that file fails the day on every later run. A refetch cannot fix it, because the good body lands beside the bad one and the bad one is still read.
  - Scenario: Checked with a scratch integration test on the scratch database (file removed afterwards, tree clean). Step 1: `fetch_quakes` returns the 66 fixture features plus one feature with no `id`. `land_quakes` lands 1 file and `QuakeJob.run` raises `1 of 67 features failed parsing`, as R19 intends. Step 2: the API is healthy again and `land_quakes(store, DS, refetch=True)` lands the good body, so there are 2 files. Step 3: `QuakeJob.run` raises again, `1 of 133 features failed parsing`, naming both files. The day stays failed, and the revisions and tombstones in the good file never reach core, until someone deletes the raw file and its `raw.landed_file` row by hand. The runbook marks that recovery as 'not yet drilled'. This is the same stuck-day class T1 set out to remove.
  - Fix: Make the quake land check refuse a body with rejects, so nothing lands and the Airflow retry or a later refetch gets a clean body. About 4 lines in jobs.py: `def _no_rejects(payload): if parse_quakes(payload)[1]: raise ValueError('quake body has features that fail parsing')`, and pass `_no_rejects` in `land_quakes` in place of `parse_quakes`. Add one integration test: a body with one bad feature lands nothing, and the next fetch lands and publishes 66. The guard at jobs.py:339 stays for files already on disk. This needs a lead ruling against R19: a fresh bad body would then fail in `land`, with the Airflow `task_failed:land` alert only and no `failed` run_log row, as the bad-raw-file case does today. If the lead prefers to keep landing such bodies, the alternative is to drill the delete-row-and-file recovery and name the parse-reject case in the runbook.
- later: T9 (71d4f5a, scripts/backfill.py:138) reviewed: no finding. `requested = args.reprocess or ('completed' if conf else 'none')` is right, an explicit `--reprocess none` or `failed` still wins, and downstream steps stay `completed`. Six parametrised cases in tests/unit/test_backfill_script.py:126-138 drive `main()` and cover the line. Smoke: `--help` prints the new text, and `--replay --refetch` exits 2 with the parser error.
- later: Baseline: `uv run pytest tests/unit -q` gave 90 passed. `uv run ruff check src dags scripts` is clean. I did not run the full integration suite, the spark tests or the dag tests, and I repeated no drill. The only integration run was my one scratch test.
- later: dags/quake_events.py:37 and dags/weather_hourly.py (same line): `trigger_rule="none_failed"` is a leftover. T3 removed the `AirflowSkipException`, so `land` never skips and the default rule behaves the same. tests/dags/test_dag_integrity.py:47 `test_load_runs_after_a_skipped_land` still pins it. Delete the argument and the test (about 8 lines). Harmless today, so not blocking.
- later: src/replay/jobs.py:151-152: with both `replay` and `refetch` true (possible from the Airflow UI; the CLI refuses it), the error says 'no raw file, replay never fetches' even when a file exists. Wording only.
- later: A replay run with a missing raw file raises a plain RuntimeError in `land`, so Airflow retries it twice, one minute apart, before failing. A retry cannot help. `AirflowFailException` in the DAG would fail at once, as the load task already does for AuditFailed.
- later: R18 limit, now reachable: the plan dropped the adopt-order fix because 'today every day has one weather file'. After D7b the warehouse holds 96 open_meteo files for 91 days (governor gate entry), so some days have two. After a registry wipe, replay picks the weather file by name order, not landing order. README line 48 documents this. No code change asked; the plan's premise is out of date.
- later: src/replay/parse.py:114 (not changed in M5): the row sha skips None parts while `_literal(None)` gives 'NULL', so only null numbers are skipped. This matches the SQL `concat_ws`, and tests/integration/test_parse_sha.py covers it. No finding.
- later: R20 pieces agree with each other: migration 003, valid_row.sql, reconcile.sql and spark_marts.py all treat `deleted` the same way, each with a test, including a day of only deleted events. The volume monitor counts deleted rows in core, so a day holding only tombstones raises no volume alert. Cosmetic.

## tests: FIX (skills loaded: ponytail-review, verification-gate)

- BLOCKING dags/quake_events.py:32: No test covers the DAG wiring of R22. The two land tasks (dags/quake_events.py, dags/weather_hourly.py) must pass replay=params["replay"] into land_quakes and land_weather. The replay tests in tests/integration/test_jobs.py call land_*(replay=True) directly. tests/dags/test_dag_integrity.py only checks the param default (line 33). The old AirflowSkipException guard was removed, so this keyword is now the only thing that stops a replay run from fetching.
  - Scenario: I checked tests/dags and found no test that exercises the land task. Drop or typo the replay= kwarg in either DAG and every test still passes (integration suite: 72 passed, unit: 90 passed). A replay backfill then calls the live API for any missing raw file and lands new bytes, which is the exact R22 violation. Nothing goes red.
  - Fix: Add one DAG-level test per DAG. Import the dag module and monkeypatch land_quakes or land_weather, RawStore and connect. Call the land task's python_callable with params={"replay": True, "refetch": False} and assert the stub got replay=True. Mutation check: delete the kwarg and the test must go red.
- later: Integration (test_dq, test_jobs, test_schema: 72 passed) and unit (90 passed) were run against the live Postgres on :5433. tests/spark/test_spark_marts.py needs the Docker Airflow container and was not run. Its two new tests read correct on inspection (hand count: 2 events, 1 reviewed, max 5.123; deleted-only day writes 0 rows).
- later: Hand-derivable and would fail for the real defect: the 3 R19 parse tests, the R20 DQ and reconcile tests, the schema CheckViolation tests, the R22 replay tests, the 200-body tests and the adopt-integrity tests. Counts like 66, 68, 67 and 65 are derivable from the fixture. No timestamp-order flake: db is autocommit, so logged_at differs between runs. No network use: fetch is monkeypatched and offline() raises on any call.
- later: tests/integration/test_dq.py reconcile test: in test_quake_daily_reconcile_leaves_deleted_events_out_of_every_measure the reviewed_events measure cannot catch a missing deleted filter. The existing filter (status = 'reviewed') already excludes deleted rows. The test's name says 'every measure' but only events and max_magnitude are exercised. Rename it, or accept it.
- later: tests/integration/test_jobs.py test_weather_refetch_... and test_quake_refetch_...: they pin the R17 digest formula (the quake digest is sha256 of the sha, the weather digest is the raw sha). That is implementation detail copied from the code. The behaviour that matters is that the partition hash stays the same. The digest asserts will break on a harmless digest change. Keep only the hash assertions and the count of 2 landed files.
- later: tests/unit/test_parse.py: the two caplog tests (test_quake_reject_logs_the_feature_id and ..._without_id_logs_none) parse the log text with split(' rejected'). They are coupled to message wording. They are also the same behaviour and could be one parametrized test. Low risk, because R19 requires the id to be logged.
- later: tests/integration/test_jobs.py test_a_200_html_body_...: pytest.raises(ValueError) has no match. Any ValueError passes, even one from a different bug. The two assertions store.files(...) == [] and the glob on disk check different things (registry vs disk), so keep both. Add match= to the raises.
- later: tests/unit/test_raw.py adopt tests: pytest.raises(RawIntegrityError) has no match. The junk file reaches only the 'unreadable' branch, so it is fine today. The helper _valid_gzip_name is used by one test only; inline it.
- later: test_an_event_at_next_midnight_... asserts the dropped midnight row is counted in rows_collapsed (the 1 in 67, 66, 0, 1). That bakes in a counting quirk, not the R-rule. Fine, but the next change to the counters will touch it.

## recheck: FIX (skills loaded: ponytail-review, verification-gate)

- BLOCKING src/replay/jobs.py:173: Finding 1 is still open. No code changed for it: `land_quakes` still passes `parse_quakes` as the land check, and that check only raises when the body is not a FeatureCollection. A body with one unparseable feature still lands, and `QuakeJob.stage` (jobs.py:332-342) still reads every landed file of the day and raises on any reject. The fixer confirmed the bug and held the fix because it changes R19 for fresh bodies. That hold is correct, but the stuck-day path is still in the code and the runbook (docs/runbook.md:101) still marks the recovery as 'not yet drilled'.
  - Scenario: Confirmed by reading the current code at HEAD (66a990b); I did not re-run the scratch reproduction, which the first reviewer and the fixer each ran. USGS returns a body with one feature that fails parsing. `_land` calls `check(payload)`, which passes, and the file lands. `QuakeJob.run` raises `1 of 67 features failed parsing`. A later `land_quakes(refetch=True)` lands a good body beside the bad one. `stage` reads both files and raises again. The day stays failed, and the revisions and tombstones in the good file never reach core, until someone deletes the raw file and its `raw.landed_file` row by hand.
  - Fix: This needs a lead ruling first, because either option touches R19. Option (a): in jobs.py add `def _no_rejects(payload): if parse_quakes(payload)[1]: raise ValueError('quake body has features that fail parsing')` and pass it in `land_quakes` in place of `parse_quakes`. Add one integration test: a body with one bad feature lands nothing, and the next fetch lands and publishes 66. Keep the guard at jobs.py:339 for files already on disk. Record in governance.md that a fresh bad body then fails in `land` with only the Airflow `task_failed:land` alert and no `failed` run_log row. Option (b): keep R19 as it is, drill the delete-row-and-file recovery once, and name the parse-reject case in docs/runbook.md with the drill output as evidence.
- later: Finding 2 is closed. The test `tests/dags/test_dag_integrity.py::test_land_passes_the_replay_param_to_the_lander` (commit 4b3b6bd) calls the real land callable of both DAGs with replay True and False and asserts the lander got that value. I re-ran `make test-dags` in the Airflow container: 15 passed. The saved mutation run (docs/evidence/M5/tdd/review-fixes.mut.txt) shows 4 failed, 11 passed with the kwarg deleted; I did not repeat the mutation because this review may not edit files.
- later: The fix commits touch only tests/dags and docs/evidence, so I did not re-run the unit or integration suites. The fixer reports 90 and 99 passed.
- later: The fixer did not explain why the integration suite now has 99 tests when the first review quoted 72. Worth one line in review-fixes.md so the count is traceable.
- later: The F2 test patches names through `callable_.__globals__`, which depends on Airflow keeping the plain function as `python_callable`. It works on the current Airflow version; an upgrade could break the test, not the DAG.
- later: The F2 test asserts only `replay`. The positional `params["refetch"]` argument in the same call is still not checked at DAG level.

Outcome: tests F2 fixed in 4b3b6bd (mutation red 4 tests). Code F1 ruled R23 by the lead, built as T10 (308bf2f, 19adb95, 4439b03).

## T10 review (code-reviewer on Fable, Agent a8ac67a0d7ef97c47): PASS

- R23 correct and minimal (jobs.py:172-179); R19 stage guard untouched (jobs.py:345).
- New test RED `DID NOT RAISE ValueError` at test_jobs.py:227; expectations hand-derived.
- trigger_rule removal safe: land never skips; default all_success leaves load upstream_failed after a failed land.
- Later: README:71 and :98 still describe skipped land (demo predates R22); R23 text says "rejected id in the task log" but the id is in parse.py:140's warning (None for a feature with no id), the ValueError carries the count.
- Commands (exit 0): unit 90, test_jobs 28, test-dags 15, ruff check, ruff format --check.

## T10 re-review for governor C3 (code-reviewer on Fable, Agent a6528fdb1b948a8cf): PASS
Skills: `verification-gate` by Skill call; `agent-contract` and `ponytail-review` were already loaded as command blocks
in the brief, and the Skill tool refuses a second load of a loaded skill.
- jobs.py:172-179 raises before store.land on any rejected feature; R19 guard kept (jobs.py:340); `_refuse_rejects` is the only new code.
- dags/*:37 dropping none_failed is safe; nothing raises a skip.
- Later: governance R23 says "rejected id" in the task log, design says count (the error carries the count; the id is in parse.py's warning, None without an id). No test for refetch-returns-bad-body over a good file (same check line, low risk). test_dag_integrity.py:52 asserts the Airflow default.
- Checks (exit 0): unit 90; test_jobs 28; test-dags 15; ruff check. Mutation on a scratch copy (_refuse_rejects -> parse_quakes): 1 failed (the T10 test), 27 passed.
