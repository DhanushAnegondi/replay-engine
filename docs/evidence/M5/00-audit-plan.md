# M5 API hardening: smallest fix plan

Trace: M5-api-hardening. Tier: Standard, because it changes the land path and the quake publish gate. One decision needs the user or the data-architect before T2 starts (see T2).

The fixes come down to four code changes and one docs pass:
1. Check the body before landing it.
2. Make a rejected quake feature fail the day.
3. Make replay land from disk only, so it never fetches.
4. Turn adopt errors into the store's own integrity error.

Nothing canonicalises raw bytes. The raw store keeps the exact bytes the API sent, and determinism is proven on core rows and partition hashes instead.

## Merged and dropped

| Findings | Outcome |
|---|---|
| validate-before-land + bad-body-landed-before-validation | **T1** |
| quake-parse-reject-silent + all-features-rejected-publishes-empty-day + stage-not-inspectable | **T2**. One guard covers all three. A log line with the event id stands in for the "return the rejected ids" proposal. |
| replay-no-adopt + empty-core-replay-not-evidenced | **T3** plus drill D1 |
| raw-file-missing-or-corrupt-has-no-recovery-path | **T4**. Only the adopt wrap and the recovery text. The rewrite-on-sha-mismatch logic in land() is dropped as more than this needs. |
| endtime-inclusive-boundary + quake-endtime-is-inclusive | **T5**, a filter in our code. Sending `T23:59:59.999` is **rejected**: a reviewer's live call says USGS cuts endtime to whole seconds, which would drop events in the last second of the day. I did not re-run that call; D6 re-checks it. |
| om-generationtime-bytes + usgs-generated-bytes | **T6**: a test that proves the result is deterministic, plus a fix to the R18 wording. Canonicalising is **dropped** because the store would stop holding raw bytes, every existing file's sha and name would change, adopt's name check and the R17 digests would break, and each source would need its own list of volatile fields. |
| usgs-deletions-never-applied | Docs only (T7). Applying deletions needs a second call, a delete path or new column, and a rule that replay must not re-insert. The Q1 2024 core-vs-live difference is 0. |
| no-lookback (quake revisions) + weather-null-days-stuck | Docs and runbook only (T7). The project replays a fixed Q1 2024 window with the DAGs paused, and design.md lists automatic restatement as not built on purpose. The smallest code change, if live daily runs are ever wanted, goes in the "not built" list: one `land(ds-7, refetch=True)` plus load per run. |
| adopt-rebuild-reorders-weather-latest + adopt-loses-order-r18 | Dropped. R18 already documents the limit, and today every day has one weather file. The mtime idea fails because copies lose mtimes, and a landing sequence is too much machinery. |
| raw-not-enforced-immutable | Dropped as code: `raw.landed_file` already serves as the manifest. A read-only sweep becomes drill D4, and a backup line goes in T7. |
| decoding-error-not-retried | Dropped. The exception fires before anything lands, so the Airflow task retry already refetches. Nothing gets stuck. |
| failure-handler-masks-on-dead-connection | Dropped. A guard cannot write rows to a dead connection, and Airflow's `task_failure_alert` already reports the failure. |
| city-added-after-load | Dropped. `completeness.sql` already computes `24 * count(core.city)`. One sentence in T7. |
| backfill-default-calls-api | One runbook line in T7. |
| usgs-20000-cap-is-loud-not-silent | No change. |

## Tasks, in order of value

### T1: Check the body before landing (a stuck quake day)
- **Files:** `src/replay/jobs.py` (`_land`, `land_weather`, `land_quakes`), `tests/integration/test_jobs.py`
- **Failing tests first:**
  - `test_a_200_html_body_lands_nothing_and_the_retry_lands_the_real_body`
    - Monkeypatch `sources.fetch_quakes` to return `b"<html>maintenance</html>"`. Expect `land_quakes(store, DS)` to raise `ValueError` (JSONDecodeError is a subclass). Expect `store.files("usgs", DS) == []` and no `*.json.gz` under `tmp_path/usgs`.
    - Re-patch it to return the `QUAKES` fixture. Expect `land_quakes` to land exactly 1 file and `QuakeJob.run` to publish `("r1","published",66,66,0,0)`. The fixture has 66 features (counted by hand).
  - Weather twin: return `b'{"error":false}'`. Expect a `ValueError` and nothing landed.
  - Mutation check: delete the `check(payload)` line. The test must go red, because a file lands.
- **Change** (about 4 lines):
  ```python
  def _land(store, source, ds, fetch, refetch, check):
      store.adopt(source, ds)
      if refetch or not store.files(source, ds):
          payload = fetch()
          check(payload)  # a bad 200 body raises here, nothing lands, the Airflow retry fetches again
          store.land(source, ds, payload)
      return store.files(source, ds)
  ```
  - `land_weather` passes `lambda p: parse_weather(p, range(len(cities)))`.
  - `land_quakes` passes `parse_quakes`.
  - Using the existing parsers means no new shape rules. A body full of ERA5 nulls still lands, because nulls are the audit's job.
- **Agent:** etl-developer. Skills: pipeline-design-patterns, python-standards, pipeline-testing, ponytail.

### T2: Any quake parse reject fails the day (silent undercount, and an empty day that publishes)
- **Gate:** this reverses design.md line ~57 ("cast failures counted as rejected"), which existing test `test_quake_run_log_counts_rejects_and_collapsed_duplicates` relies on. The user or the data-architect must approve it as **R19** before any code. The live evidence makes the risk low: 0 parse rejects over 185 published quake runs, so no past day would have been held.
- **Files:** `src/replay/jobs.py` (`QuakeJob.stage`), `src/replay/parse.py` (`parse_quakes` except branch), `tests/integration/test_jobs.py`, `tests/unit/test_parse.py`
- **Failing tests first:**
  - `test_one_malformed_quake_feature_fails_the_day_and_keeps_the_published_day`
    - Publish `QUAKES` for DS. Then land a second file holding `features[0]` plus one feature with no `id`.
    - Expect the run to raise `ValueError`.
    - Expect a run_log row `("r2","failed",0,0,0,0)`, one `ops.alert` row named `run_failed` whose detail contains `1 of 2`, and `core.quake_event` for DS still at 66 rows with an unchanged partition hash.
  - `test_schema_drift_rejecting_every_feature_does_not_publish_an_empty_day`
    - 5 features with `updated` renamed to `updatedAt`. Expect a raise and 0 rows for DS in core.
  - Split the existing collapsed-count test: without the no-id feature, expect `("r1","published",68,66,0,2)`. That is 66+2 read, 66 written, 2 collapsed.
  - Unit test: `caplog` shows the rejected feature's id.
  - Mutation check: weaken the guard to `if rejected and not written`. The one-bad-feature test must go red.
- **Change:**
  - After the loop in `QuakeJob.stage`, add `if rejected: raise ValueError(f"quakes {ds}: {rejected} of {read} features failed parsing: {[f.path for f in files]}")`. That goes through the existing failure handler: run_failed alert, a `failed` run_log row, the stage transaction rolled back, core held. Weather gets the same effect from its completeness check.
  - `parse.py` adds a module logger and one `log.warning("quake feature %s rejected: %r", feature.get("id") if isinstance(feature, dict) else None, err)`. Return types stay the same.
- **Agent:** data-quality-checker. Skills: data-quality, pipeline-testing, python-standards, ponytail.

### T3: Replay lands from disk only and never fetches (the wipe-and-replay case)
- **Files:** `src/replay/jobs.py` (`_land`, `land_*`), `dags/weather_hourly.py`, `dags/quake_events.py`, `tests/integration/test_jobs.py`
- **Failing tests first:**
  - `test_replay_into_wiped_core_ops_and_registry_rebuilds_the_same_hashes`
    1. Land `WEATHER` and `QUAKES` for DS and run both jobs. Read `ops.weather_hourly_hash(DS)` and `ops.quake_event_hash(DS)`.
    2. Truncate `core.weather_hourly`, `core.quake_event`, `stage.*`, `ops.partition_hash`, `ops.applied_file`, `ops.run_log` and `raw.landed_file`.
    3. Call `offline(monkeypatch)`, then `land_weather(store, DS, replay=True)` and `land_quakes(store, DS, replay=True)`, then run both jobs.
    4. Expect both hashes equal to the values from step 1, and `count(*) from raw.landed_file == 2`. The bytes on disk are the same, so the hashes must be the same.
  - `test_replay_with_a_missing_raw_file_fails_without_fetching`
    - Delete the usgs file from disk after the truncate. Expect a `RuntimeError` matching "replay never fetches". The `offline` stub's AssertionError must not fire.
  - Mutation check: drop the `replay` branch. The second test must hit the network stub and go red.
- **Change:**
  - Add `replay=False` to `_land`. Inside the fetch branch: `if replay: raise RuntimeError(f"{source} {ds}: no raw file, replay never fetches")`. A refetch combined with replay is therefore refused too.
  - Both DAGs: drop the `AirflowSkipException`. `land` calls `land_*(store, ds, params["refetch"], replay=params["replay"])`.
  - The DAGs stay paused. This is a code change only.
- **Serialize after T1:** both change the `_land` signature.
- **Agent:** etl-developer. Skills: de-design-principles, orchestration, pipeline-testing, ponytail.

### T4: adopt() raises the store's own integrity error
- **Files:** `src/replay/raw.py` (`adopt`), `tests/unit/test_raw.py`
- **Failing tests first:**
  - Write junk bytes to `usgs/2024-01-15.deadbeef.json.gz` and call `adopt`. Expect `RawIntegrityError`. Today it raises `BadGzipFile`, which is an OSError, not the ValueError subclass, so the test fails now.
  - Write a truncated gzip (first 10 bytes of a valid one). Expect `RawIntegrityError`. Today it raises `EOFError`.
  - `FakeConn.calls == []`, so nothing gets registered.
  - Mutation check: remove the try block. Both tests go red.
- **Change:** wrap the `gzip.decompress` in `adopt` with the same `except (OSError, EOFError, zlib.error) as err: raise RawIntegrityError(f"{path}: unreadable") from err` that `read()` already uses. Three lines.
- **Agent:** python-agent. Skills: python-standards, pipeline-testing, ponytail.
- **Can run in parallel with T1–T3:** it shares no files with them.

### T5: Quake midnight boundary (USGS endtime is inclusive per the official FDSN page)
- **Files:** `src/replay/jobs.py` (`QuakeJob.stage`), `tests/integration/test_jobs.py`
- **Failing test first:** `test_an_event_at_next_midnight_is_left_to_the_next_day`
  - Land `QUAKES` plus one feature with `time = epoch_ms(2024,1,16)`.
  - Expect DS to publish `("r1","published",67,66,0,1)` with no AuditFailed.
  - Land the same feature for NEXT_DS. Expect it published under NEXT_DS.
  - Today `in_window` raises AuditFailed.
  - Mutation check: remove the filter. AuditFailed comes back.
- **Change:** one list comprehension in stage, `rows = [r for r in rows if not (r.origin and r.origin >= end)]` with `end = datetime.combine(ds + timedelta(days=1), time())` (naive UTC, the same as `parse.EPOCH`). The dropped row is counted as `rows_collapsed`, and the next day's fetch (starttime is inclusive) picks it up. `sources.py` is not changed.
- **Serialize after T2:** same function.
- **Agent:** etl-developer. Skills: official-docs-only, python-standards, pipeline-testing.

### T6: Prove determinism when the bytes differ only in the envelope
- **Files:** `tests/integration/test_jobs.py`. No source change.
- **Tests:**
  - `test_weather_refetch_differing_only_in_generationtime_keeps_the_partition_hash`
    - Publish `WEATHER` and record the hash. Refetch a copy with `generationtime_ms` changed in every element.
    - Expect 2 landed files, a different `input_sha256`, and an identical `ops.weather_hourly_hash(DS)`.
  - Quake twin with `metadata.generated + 1`: 2 files, a different input digest, the same `quake_event_hash`.
  - These describe current behaviour, so they pass as soon as they are written. The sensitivity check instead changes one hourly value in the copy, and the hash assertion must then go red.
- **Agent:** pipeline-tester. Skills: pipeline-testing, official-docs-only.
- **Shares a test file with T1–T5:** append it last.

### T7: Docs pass (one agent, after T1–T6)
- **Files:** `docs/design.md`, `docs/runbook.md`, `README.md`
- **design.md:**
  - R18: "Open-Meteo bytes differ on every call (`generationtime_ms`), so every weather refetch lands a new version. Core and the partition hash stay the same, and `input_sha256` changes." Cite the T6 test.
  - New R19 for the T2 policy.
  - Failure table line ~180, corrupt or deleted raw file: delete the `raw.landed_file` row and the file, then land with `--refetch`.
  - "Not built" list:
    - USGS deletions. The audit's live `includedeleted=only` counts were 38 for Q1 2024 and 18 for Nov to mid-Dec 2026, about 0.6% (unverified by me).
    - Automatic lookback for quake revisions and the ERA5 lag, with the one-line code option.
    - A new city needs a migration plus a full-range `--refetch`.
    - The 20000 cap is an HTTP 400, not a truncation.
- **runbook.md:**
  - Replay: land now re-registers files from disk (adopt) and fails when a file is missing; it never fetches. The "land is skipped" line goes.
  - Rerun: "a day with no raw file is fetched; use `--replay` to forbid that."
  - Weekly and lag recovery: `backfill.py --refetch` over the last 30 quake days, and over weather days older than 6 days that failed `not_null`.
  - Raw is not in git: back up `data/raw` together with `pg_dump -t raw.landed_file`.
- **README.md:** replace the empty-core replay caveat with a pointer to D1's evidence.
- **Agent:** pipeline-maintainer. Skills: pipeline-operations, official-docs-only.

## Which tasks must not run at the same time

| File | Tasks (in this order) |
|---|---|
| `src/replay/jobs.py` | T1 → T3 (`_land`), T2 → T5 (`QuakeJob.stage`). Run T1 → T2 → T3 → T5 in that order. |
| `tests/integration/test_jobs.py` | T1, T2, T3, T5, T6, one after another |
| `src/replay/parse.py`, `tests/unit/test_parse.py` | T2 only |
| `dags/*.py` | T3 only |
| `src/replay/raw.py`, `tests/unit/test_raw.py` | T4 only, safe to run in parallel |
| `docs/*`, `README.md` | T7 only, last |

Per the de rules, run only the changed unit's tests, one at a time, and save the RED and GREEN output locally where git ignores it. Commit locally after each green task. Do not push.

## Live drills to run afterwards (real engines)

All drills run against a **scratch database** (`replay_drill`, created on the same Postgres the way `tests/conftest.py` makes its test DB) and a **copy** of `data/raw` in the scratchpad. The warehouse is only read, and the DAGs stay paused.

- **D1, wipe-and-replay:** 3 days, 2024-01-15..17. Migrate, land in replay mode, run the weather, quake and mart jobs (Spark), with the network cut (`docker compose run --network none` or a dead `HTTPS_PROXY`). Capture the four snapshot hashes next to a read-only `select` of the warehouse's latest `ops.partition_hash` for those days. They must match.
- **D2, bad body:** a local `http.server` returns a 200 HTML page, with `QUAKE_URL` monkeypatched to point at it. Capture the `land_quakes` traceback, the `ls` of the raw dir (no file), and `count(*) from raw.landed_file = 0`. Then do one real USGS fetch for 2024-01-15: 1 file, 66 features.
- **D3, envelope:** live calls only. Fetch 2024-01-15 twice from each API. Capture 2 files per source, the differing sha256 values, the `generationtime_ms` and `metadata.generated` diffs, and identical partition hashes. That is 4 calls with the generic User-Agent.
- **D4, raw sweep:** a read-only `RawStore.read` over every `raw.landed_file` row in the warehouse (186 expected). Capture the 0-error count.
- **D5, reject drill:** copy one real usgs raw file, rename `updated` in one feature, land it in the scratch DB, run QuakeJob. Capture the `failed` run_log row, the `run_failed` alert, and the unchanged core hash.
- **D6, boundary fact:** one USGS query that re-checks whether endtime is inclusive and cut to whole seconds, and records the result, because T5's rejection of `T23:59:59.999` depends on it. Until then it is unverified, taken from the reviewer's live call.
- **D7:** the pytest RED and GREEN logs for each of T1–T6, and the stack diagram update the core rules require for the sprint (design pack).

## What I ran
- Read `src/replay/sources.py`, `raw.py`, the `_land`/stage/run parts of `jobs.py`, `parse_quakes`, `dags/quake_events.py`, the test names and fixtures in `tests/integration/test_jobs.py` and `tests/unit/test_raw.py`, `tests/conftest.py`, and the R18 lines in `docs/design.md` and the runbook, using `sed`, `grep` and a local `python3` JSON count.
- No API calls, no warehouse access, no repo edits, no scratch files, DAGs untouched, nothing committed.
- API facts above come from the audit's live calls and official-doc fetches as reported. Anything I did not check myself is marked unverified.