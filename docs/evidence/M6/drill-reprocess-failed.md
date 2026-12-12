# M6.4 drill: `--reprocess failed` reruns only the failed day

Run 2026-12-12-M6, agent pipeline-maintainer, local stack (Airflow 3.4.1, Postgres 17), repo HEAD dec6e40. Window: `weather_hourly` logical dates 2024-02-21..2024-02-23.

## Objective
Show on the real stack that `scripts/backfill.py --reprocess failed` recreates only the one run that is failed, leaves the two success runs alone, republishes identical data, and leaves the DAG paused (T2).

## Expected result (stated before the run)
1. All 3 DAGs paused; 3 backfill runs success; dry-run for `failed` lists 0 dates.
2. After one run is marked failed through the REST API, the dry-run lists exactly 2024-02-22.
3. The script prints `3 success, 0 failed []`, exit 0.
4. Exactly 1 new `ops.run_log` `published` row since T0 (ds 2024-02-22). The 02-22 run has a new `start_date`; the 02-21 and 02-23 `start_date` values are unchanged.
5. The `ops.partition_hash` diff against step 1 is empty; `ops.rerun_hash_mismatch` = 0.
6. `weather_hourly` is paused at the end. Any live run created at unpause is recorded.

## Method notes
- The stack uses `FabAuthManager` (`docker-compose.yml:6`), not the simple auth manager. The token comes from `POST /auth/token` with the admin username and password from `.env` (route `fab/auth_manager/api_fastapi/routes/login.py`, 201). Neither the credentials nor the token are printed or saved.
- Run id for logical date 2024-02-22 is `backfill__2024-02-23T00:00:00+00:00` (run_after is one day after the logical date).
- Raw logs stay in the local scratchpad and are not committed.

## Step 1. Pre-checks
### 1a. DAG pause state
```
T=2026-12-12T06:31:02Z
daily_marts True
quake_events True
weather_hourly True
```
### 1b. list-runs, window (all runs)
```
T=2026-12-12T06:31:06Z
[{"dag_id": "weather_hourly", "run_id": "backfill__2024-02-24T00:00:00+00:00", "state": "success", "run_after": "2024-02-24T00:00:00+00:00", "logical_date": "2024-02-23T00:00:00+00:00", "start_date": "2026-12-12T00:33:01.253962+00:00", "end_date": "2026-12-12T00:33:02.231631+00:00"}, {"dag_id": "weather_hourly", "run_id": "backfill__2024-02-23T00:00:00+00:00", "state": "success", "run_after": "2024-02-23T00:00:00+00:00", "logical_date": "2024-02-22T00:00:00+00:00", "start_date": "2026-12-12T00:33:01.252999+00:00", "end_date": "2026-12-12T00:33:02.218363+00:00"}, {"dag_id": "weather_hourly", "run_id": "backfill__2024-02-22T00:00:00+00:00", "state": "success", "run_after": "2024-02-22T00:00:00+00:00", "logical_date": "2024-02-21T00:00:00+00:00", "start_date": "2026-12-12T00:32:57.431665+00:00", "end_date": "2026-12-12T00:33:00.185120+00:00"}]
```
### 1c. list-runs --no-backfill (run with `--start-date 2024-02-21 --end-date 2024-02-24`; see the corrections at the end)
```
T=2026-12-12T06:31:09Z
[]
```
### 1d. backfill create --reprocess-behavior failed --dry-run (0 dates)
```
T=2026-12-12T06:31:17Z
Performing dry run of backfill.
Printing params:
    - dag_id = weather_hourly
    - from_date = 2024-02-21 00:00:00+00:00
    - to_date = 2024-02-23 00:00:00+00:00
    - max_active_runs = None
    - reverse = False
    - dag_run_conf = None
    - reprocess_behavior = ReprocessBehavior.FAILED
    - run_on_latest_version = True
Runs to be attempted:

exit=0
```
### 1e. T0
```
T0=2026-12-12T06:31:27Z (db now(): 2026-12-12 06:31:27.287289+00)
```
### 1f. ops.partition_hash before (table|ds|hash|row_count; one row per try)
Query: `select table_name, ds, hash, row_count from ops.partition_hash where ds between '2024-02-21' and '2024-02-23' order by 1,2,3`. 60 rows (corrected from 51, see the end). Distinct (table, ds, hash) in `1f`, deduplicated:
```
core.quake_event|2024-02-21|ed025818a1ed61b8ec1b265fbe8b9c7eaba027974ee694bfbd57e2f117b1c7e8
core.quake_event|2024-02-22|855416800caf0816546addd77b5fafab1ea16bde9a062f4dcbb267abe8e313ae
core.quake_event|2024-02-23|702b2fdaabcd17e8536df73bbf23228aadd1e7735b110fd8972c8778e9264b59
core.quake_event|2024-02-23|ae7051c0647329fa333126b8434acabfdbb146e0afc889f6f648c1b3b996124d
core.weather_hourly|2024-02-21|6ebafe70bc70b61787ded4093c7faa6ab72c32956802fdacd86c655516d41b3a
core.weather_hourly|2024-02-22|7ba5d36efb32df6d1cd6954bad7cb4e3ae58c55606fffb9c3a72ecaae425046b
core.weather_hourly|2024-02-23|420bba41d1ce7662921512057d1080e5dd706ff5c752335634538dddb1c6b96a
mart.quake_daily|2024-02-21|a4166948577951bee5a036595576dd765be291925dd62cc4228c6b7714cb3639
mart.quake_daily|2024-02-22|e211437b67c94ad823d548df7042e3e4b4645f3fe9dd4e2cd552b3c09a71cb10
mart.quake_daily|2024-02-23|0c18013c7292a3ba90c3e5ad550fef3b9a77aa3f2c8d0efca709fbd7b0385134
mart.weather_daily|2024-02-21|1bf8180bf21a0fe8466654c4e57be6ce126d3d297e8763d011f31ed52243ebc8
mart.weather_daily|2024-02-22|649e40199b661f740da5f572968097506374edb924978fcbd019b814d9593165
mart.weather_daily|2024-02-23|8ad9f287f0a7137d2df45b6e7ed74c829ec4dce027aaa24bda7f4d0ad67151e7
```
### 1g. ops.run_log before
```
weather_hourly|2024-02-21|backfill__2024-02-22T00:00:00+00:00|1|published|2026-12-11 23:13:11.302498+00
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|1|published|2026-12-11 23:13:14.705178+00
weather_hourly|2024-02-23|backfill__2024-02-24T00:00:00+00:00|1|published|2026-12-11 23:13:14.736536+00
weather_hourly|2024-02-21|backfill__2024-02-22T00:00:00+00:00|2|published|2026-12-11 23:32:46.294421+00
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|2|published|2026-12-11 23:32:49.196245+00
weather_hourly|2024-02-23|backfill__2024-02-24T00:00:00+00:00|2|published|2026-12-11 23:32:49.205346+00
weather_hourly|2024-02-21|backfill__2024-02-22T00:00:00+00:00|3|published|2026-12-11 23:51:45.745998+00
weather_hourly|2024-02-23|backfill__2024-02-24T00:00:00+00:00|3|published|2026-12-11 23:51:49.020259+00
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|3|published|2026-12-11 23:51:49.037485+00
weather_hourly|2024-02-21|backfill__2024-02-22T00:00:00+00:00|4|published|2026-12-12 00:10:33.023812+00
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|4|published|2026-12-12 00:10:36.445579+00
weather_hourly|2024-02-23|backfill__2024-02-24T00:00:00+00:00|4|published|2026-12-12 00:10:36.450737+00
weather_hourly|2024-02-21|backfill__2024-02-22T00:00:00+00:00|5|published|2026-12-12 00:32:59.056956+00
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|5|published|2026-12-12 00:33:01.951394+00
weather_hourly|2024-02-23|backfill__2024-02-24T00:00:00+00:00|5|published|2026-12-12 00:33:01.960835+00
```
`select count(*) from ops.rerun_hash_mismatch` before:
```
0
```

## Step 2. Mark 02-22 failed through the REST API
`PATCH /api/v2/dags/weather_hourly/dagRuns/backfill__2024-02-23T00:00:00+00:00` with `{"state":"failed"}`. The call returned 200. My print of the response body used a wrong key name (`run_id` instead of `dag_run_id`) and raised a KeyError after the call, so the exit shown is my helper's, not the API's. The state change is confirmed by 2b.
```
T=2026-12-12T06:31:36Z
POST /auth/token -> 201
PATCH /api/v2/dags/weather_hourly/dagRuns/backfill__2024-02-23T00:00:00+00:00 {state: failed} -> 200
exit=1
```
### 2b. list-runs after PATCH
```
T=2026-12-12T06:31:40Z
backfill__2024-02-24T00:00:00+00:00 2024-02-23 success 2026-12-12T00:33:01.253962+00:00 2026-12-12T00:33:02.231631+00:00
backfill__2024-02-23T00:00:00+00:00 2024-02-22 failed 2026-12-12T00:33:01.252999+00:00 2026-12-12T00:33:02.218363+00:00
backfill__2024-02-22T00:00:00+00:00 2024-02-21 success 2026-12-12T00:32:57.431665+00:00 2026-12-12T00:33:00.185120+00:00
```
### 2c. dry-run after PATCH (expected: exactly 2024-02-22)
```
T=2026-12-12T06:31:45Z
Runs to be attempted:
+---------------------------+-----------------+------------------+
| logical_date              | partition_key   | partition_date   |
+===========================+=================+==================+
| 2024-02-22 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
```

## Step 3. Backfill
`uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-21 --to 2024-02-23 --reprocess failed --replay --no-downstream`
```
T_start=2026-12-12T06:31:53Z
weather_hourly 2024-02-21..2024-02-23: 3 success, 0 failed []
exit=0
T_end=2026-12-12T06:32:19Z
```
## Step 4. Post-run evidence
Commands: `airflow dags list-runs` (with and without `--no-backfill`), `ops.run_log` rows with `logged_at > T0`, `ops.partition_hash` rows with `logged_at > T0`, distinct hashes per (table, ds), `ops.rerun_hash_mismatch`, `airflow dags list -o json`.
```
T=2026-12-12T06:32:28Z
--- runs after
backfill__2024-02-24T00:00:00+00:00 2024-02-23 success 2026-12-12T00:33:01.253962+00:00
backfill__2024-02-23T00:00:00+00:00 2024-02-22 success 2026-12-12T06:32:02.887425+00:00
backfill__2024-02-22T00:00:00+00:00 2024-02-21 success 2026-12-12T00:32:57.431665+00:00
--- non-backfill runs
[]
--- run_log rows since T0 (logged_at > '2026-12-12T06:31:27Z')
weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|6|published|2026-12-12 06:32:05.80591+00
--- run_log all weather rows for window, count by ds
2024-02-21|5|5
2024-02-22|6|6
2024-02-23|5|5
--- partition_hash rows since T0
core.weather_hourly|2024-02-22|backfill__2024-02-23T00:00:00+00:00|6|7ba5d36efb32df6d1cd6954bad7cb4e3ae58c55606fffb9c3a72ecaae425046b|240
--- distinct hashes per (table, ds) in window
core.quake_event|2024-02-21|1
core.quake_event|2024-02-22|1
core.quake_event|2024-02-23|2
core.weather_hourly|2024-02-21|1
core.weather_hourly|2024-02-22|1
core.weather_hourly|2024-02-23|1
mart.quake_daily|2024-02-21|1
mart.quake_daily|2024-02-22|1
mart.quake_daily|2024-02-23|1
mart.weather_daily|2024-02-21|1
mart.weather_daily|2024-02-22|1
mart.weather_daily|2024-02-23|1
--- before/after distinct (table,ds,hash) diff
DIFF EMPTY
--- rerun_hash_mismatch
0
--- dags
daily_marts True
quake_events True
weather_hourly True
```
### 4b. Live runs of weather_hourly (airflow metadata DB: run_type other than backfill, or started after T0)
```
T=2026-12-12T06:32:48Z
scheduled__2026-12-11T00:00:00+00:00|scheduled|failed|2026-12-10 00:00:00+00|2026-12-11 23:11:49.93102+00
scheduled__2026-12-12T00:00:00+00:00|scheduled|failed|2026-12-11 00:00:00+00|2026-12-12 00:00:00.605074+00
backfill__2024-02-23T00:00:00+00:00|backfill|success|2024-02-22 00:00:00+00|2026-12-12 06:32:02.887425+00
```

## Verdict: PASS, with two notes
| Expected | Observed |
|---|---|
| 1 pre-check | 3 DAGs paused; 3 success runs; dry-run lists 0 dates (1a, 1b, 1d) |
| 2 dry-run after failure | lists only 2024-02-22 (2c) |
| 3 script output | `3 success, 0 failed []`, exit 0 (3) |
| 4 one new published row | one row, ds 2024-02-22, try 6, 2026-12-12 06:32:05Z. 02-21 and 02-23 stay at 5 tries. The 02-22 run `start_date` moved from 00:33:01 to 06:32:02; 02-21 (00:32:57) and 02-23 (00:33:01) did not move |
| 5 no hash diff | before and after distinct (table, ds, hash) sets are identical (`DIFF EMPTY`); the new try-6 hash 7ba5d36e... equals the old one; `rerun_hash_mismatch` = 0 |
| 6 paused | all 3 DAGs `True` after the run, so T2 held for weather_hourly. No DAG needed a manual pause |

Notes:
1. `core.quake_event` 2024-02-23 has 2 distinct hashes (702b2fda... with 73 rows, ae7051c0... with 71 rows). It was already so at T0 and is not changed by this drill; `quake_events` did not run. It is a different DAG's partition. I did not investigate it. Lead, verified from `ops.partition_hash`: 71 rows (ae7051c0) under inputs 9aa07127 and d41fe9ba before M5, then 73 rows (702b2fda) under input 41d0e731 at 2026-12-12 04:20:24, the M5 D7b refetch that added 2 deleted tombstones for this day. A new input, so a new hash; not a rerun mismatch. `rerun_hash_mismatch` stays 0 because that view groups by `input_sha256`.
2. No live run was created at unpause: the only runs started after T0 are the one backfill run (4b). The two earlier `scheduled` runs (logical 2026-12-10 and 2026-12-11) are failed and started before T0, from earlier sessions. Why none appeared this time is inferred, not tested: a scheduled run for the latest interval already existed.

Limit: one drill, one day, `--replay` (offline). It shows selection and idempotent republish, not behaviour against a live API.

## Lead corrections after the independent check (governor, Fable)
- The pre-drill `ops.partition_hash` count for 2024-02-21..23 is 60 rows (logged_at <= T0), not 51; the 13 distinct (table, ds, hash) triples are unaffected.
- The empty `--no-backfill` list was produced with the window filter: `airflow dags list-runs weather_hourly --no-backfill --start-date 2024-02-21 --end-date 2024-02-24 -o json` returns `[]`; unfiltered it lists the 2 failed scheduled runs of 2026-12-10/11 from earlier sessions.
