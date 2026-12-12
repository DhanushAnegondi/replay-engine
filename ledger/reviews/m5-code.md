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
