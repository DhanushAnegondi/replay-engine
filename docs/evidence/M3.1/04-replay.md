# M3.1 step 4: replay from landed raw files

## Expected (written before running)
- `--replay --reprocess completed` for weather_hourly (+ daily_marts): exit 0, 91 success each.
- Zero API calls: every weather `land` task instance ends `skipped` with
  "replay: load reads the landed raw files only"; raw.landed_file stays 92 rows per source, max(landed_at) unchanged.
- Hashes unchanged: the four snapshot hashes equal step 2/3; `rerun_hash_mismatch` = 0; one hash per table x ds;
  weather and weather/quake marts now 5 passes per day (6 on 2024-01-15).

## Run: `uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --replay --reprocess completed --max-active-runs 2`
Start 2026-12-12T00:31:17Z, exit 0, wall 1185s. Snapshot and checks after, raw.landed_file before and after.
```
 files |          last_landed          
-------+-------------------------------
   186 | 2026-12-12 00:00:00.979274+00
(1 row)

### 2026-12-12T00:31:17Z start
weather_hourly 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []
### exit=0 wall=1185s
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

 rerun_hash_mismatch 
---------------------
                   0
(1 row)

     table_name      | days | min_passes | max_passes | days_one_hash 
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          2 |          3 |            91
 core.weather_hourly |   91 |          5 |          6 |            91
 mart.quake_daily    |   91 |          5 |          6 |            91
 mart.weather_daily  |   91 |          5 |          6 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          456 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          183 |   91 |               0
 weather_hourly | published |          456 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

 files |          last_landed          
-------+-------------------------------
   186 | 2026-12-12 00:00:00.979274+00
(1 row)


```
raw.landed_file: 186 files before and after; max(landed_at) unchanged at 2026-12-12 00:00:00.979274+00 (the live run).

## Zero API calls: land skipped on all 91 runs
Airflow metadata, `docker compose exec -T postgres psql -U airflow -d airflow`, exit 0:
```
select task_id, state, count(*) from task_instance
where dag_id = 'weather_hourly' and run_id like 'backfill__2024-%' group by task_id, state;
 task_id |  state  | count
 land    | skipped |    91      -- the replay pass
 land    | success |   364      -- backfill + 3 reruns (land found the file, no new landing)
 load    | success |   455
```
Task logs, latest attempt of each of the 91 `land` task dirs, grep for the skip reason, exit 0:
```
land dirs=91 latest_attempt_skipped=91
{"event":"Skipping task.","reason":"replay: load reads the landed raw files only","dag_id":"weather_hourly","try_number":5,"task_id":"land","run_id":"backfill__2024-02-05T00:00:00+00:00"}
```

## Result
Snapshot hashes identical to steps 2 and 3; `rerun_hash_mismatch` = 0; weather and both marts now 5 passes per day
(6 on 2024-01-15), one distinct hash on 91 of 91 days.
