# M3.1 step 5: chaos drill, scheduler killed mid-rerun

## Expected (written before running)
- Slice 2024-02-01..2024-02-10, weather_hourly + daily_marts, `--reprocess completed --max-active-runs 2`.
- Kill trigger: `docker compose kill airflow-scheduler` once 3 new weather `published` rows exist for the slice.
  LocalExecutor tasks run inside the scheduler container, so in-flight loads die with it.
- `backfill.py` exits non-zero (its `docker compose exec` into the dead scheduler fails: exit 3).
- At the kill: no partial day. Every ds in the slice has 240 weather rows and 10 mart rows, and its current
  hash equals the step 3 hash (publish is one transaction: merge, hash log and run_log commit together).
- After `docker compose up -d --wait` and `--reprocess failed`: every day `success`, mismatch 0, one hash per
  table x ds, snapshot hashes unchanged. Interrupted runs may show `failed` run_log rows or none (killed before
  the except handler ran); neither publishes.
- Unknown before running: whether Airflow accepts a new backfill while the killed one is still active
  (Airflow 3 allows one active backfill per DAG).

## Drill A: weather_hourly slice (one background script; log verbatim, `docker compose up` lines trimmed)
Trigger: 3 new weather `published` rows in the slice since T0; slice hashes compared with `diff` against a copy
saved before the start. Exit codes inline.
```
### 2026-12-12T00:51:39Z T0=2026-12-12 00:51:39.574679+00 slice hashes saved (10 days)
### 2026-12-12T00:51:39Z $ uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-01 --to 2024-02-10 --reprocess completed --max-active-runs 2 &
### 2026-12-12T00:51:53Z trigger: 4 new weather published rows in slice
### 2026-12-12T00:51:53Z $ docker compose kill airflow-scheduler
### 2026-12-12T00:51:54Z kill exit=0
----------------+------------+------------+-----------+-----------+--------------+--------------
 weather_hourly | 2024-02-02 |          6 | published |       240 |          240 | 00:51:49.134
 weather_hourly | 2024-02-01 |          6 | published |       240 |          240 | 00:51:49.140
 weather_hourly | 2024-02-03 |          6 | published |       240 |          240 | 00:51:52.643
 weather_hourly | 2024-02-04 |          6 | published |       240 |          240 | 00:51:52.653
(4 rows)

### 2026-12-12T00:51:54Z slice state right after the kill (ds|weather_rows|weather_hash|mart_rows|mart_hash), diff vs before:
### 2026-12-12T00:51:55Z identical to before: no partial day
2024-02-01|240|10
2024-02-02|240|10
2024-02-03|240|10
2024-02-04|240|10
2024-02-05|240|10
2024-02-06|240|10
2024-02-07|240|10
2024-02-08|240|10
2024-02-09|240|10
2024-02-10|240|10
### 2026-12-12T00:52:07Z backfill.py (killed scheduler) exit=3
airflow dags list-runs weather_hourly -o json -s 2024-02-01 -e 2024-02-10 exited 1:
service "airflow-scheduler" is not running

### 2026-12-12T00:52:07Z $ docker compose up -d --wait
### 2026-12-12T00:52:50Z up exit=0
dag_id run_id state logical_date
weather_hourly backfill__2024-02-11T00:00:00+00:00 success 2024-02-10T00:00:00+00:00
weather_hourly backfill__2024-02-10T00:00:00+00:00 success 2024-02-09T00:00:00+00:00
weather_hourly backfill__2024-02-09T00:00:00+00:00 success 2024-02-08T00:00:00+00:00
weather_hourly backfill__2024-02-08T00:00:00+00:00 success 2024-02-07T00:00:00+00:00
weather_hourly backfill__2024-02-07T00:00:00+00:00 success 2024-02-06T00:00:00+00:00
weather_hourly backfill__2024-02-06T00:00:00+00:00 success 2024-02-05T00:00:00+00:00
weather_hourly backfill__2024-02-05T00:00:00+00:00 success 2024-02-04T00:00:00+00:00
weather_hourly backfill__2024-02-04T00:00:00+00:00 success 2024-02-03T00:00:00+00:00
weather_hourly backfill__2024-02-03T00:00:00+00:00 success 2024-02-02T00:00:00+00:00
weather_hourly backfill__2024-02-02T00:00:00+00:00 success 2024-02-01T00:00:00+00:00
dag_id run_id state logical_date
daily_marts backfill__2024-02-11T00:00:00+00:00 success 2024-02-10T00:00:00+00:00
daily_marts backfill__2024-02-10T00:00:00+00:00 success 2024-02-09T00:00:00+00:00
daily_marts backfill__2024-02-09T00:00:00+00:00 success 2024-02-08T00:00:00+00:00
daily_marts backfill__2024-02-08T00:00:00+00:00 success 2024-02-07T00:00:00+00:00
daily_marts backfill__2024-02-07T00:00:00+00:00 success 2024-02-06T00:00:00+00:00
daily_marts backfill__2024-02-06T00:00:00+00:00 success 2024-02-05T00:00:00+00:00
daily_marts backfill__2024-02-05T00:00:00+00:00 success 2024-02-04T00:00:00+00:00
daily_marts backfill__2024-02-04T00:00:00+00:00 success 2024-02-03T00:00:00+00:00
daily_marts backfill__2024-02-03T00:00:00+00:00 success 2024-02-02T00:00:00+00:00
daily_marts backfill__2024-02-02T00:00:00+00:00 success 2024-02-01T00:00:00+00:00
### 2026-12-12T00:52:59Z $ uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-01 --to 2024-02-10 --reprocess failed --max-active-runs 2
airflow backfill create --dag-id weather_hourly --from-date 2024-02-01 --to-date 2024-02-10 --reprocess-behavior failed --max-active-runs 2 exited 1:
airflow.models.backfill.AlreadyRunningBackfill: Another backfill is running for Dag weather_hourly. There can be only one running backfill per Dag.

### 2026-12-12T00:53:08Z resume exit=3
### 2026-12-12T00:53:08Z slice after resume identical to before

```
What it shows: the kill and the restart leave every ds at 240 rows with its prior hash. But no `load` was in
flight at the kill (all loads are try 6, the last one before the kill ended at 00:51:52.65, kill 00:51:53), so
drill A does not prove the in-flight case. Drill B does.

Finding: after `up`, the scheduler resumes the killed backfill (id 13, completed 00:53:12) by itself, and
`backfill create --reprocess-behavior failed` is refused while it is active:
`AlreadyRunningBackfill: Another backfill is running for Dag weather_hourly. There can be only one running backfill per Dag.`
The killed `backfill.py` never created the downstream `daily_marts` step either. Resume once the old backfill completed
(`select completed_at from backfill` in the airflow DB), exit 0, wall 26 s:
```
$ uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-01 --to 2024-02-10 --reprocess failed --max-active-runs 2
weather_hourly 2024-02-01..2024-02-10: 10 success, 0 failed []
daily_marts 2024-02-01..2024-02-10: 10 success, 0 failed []
resume exit=0 wall=26s
```
ops.run_log since T0: 10 weather rows, all try 6 `published`, 240/240; ops.alert since T0: 0 rows.

## Drill B: kill during an in-flight Spark mart load
Trigger: a `daily_marts` `load` task instance `running` for at least 3 s (airflow DB `task_instance`).
```
### 2026-12-12T00:54:23Z T0=2026-12-12 00:54:23.417318+00 mart slice hashes saved
### 2026-12-12T00:54:23Z $ uv run python scripts/backfill.py --dag daily_marts --from 2024-02-01 --to 2024-02-10 --reprocess completed --max-active-runs 2 &
### 2026-12-12T00:54:36Z trigger: load in flight: backfill__2024-02-02T00:00:00+00:00 running since 00:54:32
### 2026-12-12T00:54:36Z $ docker compose kill airflow-scheduler
### 2026-12-12T00:54:36Z kill exit=0
 dag_id | ds | try_number | status | rows_read | rows_written | at 
--------+----+------------+--------+-----------+--------------+----
(0 rows)

 stage_weather_daily_rows 
--------------------------
                      910
(1 row)

### 2026-12-12T00:54:36Z mart slice identical to before at the kill: no partial day
2024-02-01|10|1 2024-02-02|10|1 2024-02-03|10|1 2024-02-04|10|1 2024-02-05|10|1 2024-02-06|10|1 2024-02-07|10|1 2024-02-08|10|1 2024-02-09|10|1 2024-02-10|10|1 
### 2026-12-12T00:54:36Z backfill.py exit=3
airflow dags list-runs daily_marts -o json -s 2024-02-01 -e 2024-02-10 exited 137:

### 2026-12-12T00:54:36Z $ docker compose up -d --wait
### 2026-12-12T00:55:12Z up exit=0
### 2026-12-12T00:57:04Z killed backfill completed by the restarted scheduler (active daily_marts backfills: 0)
backfill__2024-02-02T00:00:00+00:00|load|success|7
backfill__2024-02-03T00:00:00+00:00|load|success|7
   dag_id    |     ds     | try_number |  status   |    at    
-------------+------------+------------+-----------+----------
 daily_marts | 2024-02-01 |          7 | published | 00:55:15
 daily_marts | 2024-02-02 |          7 | published | 00:55:26
(2 rows)

 check_name | ds | left 
------------+----+------
(0 rows)

### 2026-12-12T00:57:04Z $ uv run python scripts/backfill.py --dag daily_marts --from 2024-02-01 --to 2024-02-10 --reprocess failed --max-active-runs 2
daily_marts 2024-02-01..2024-02-10: 10 success, 0 failed []
### 2026-12-12T00:57:17Z resume exit=0
### 2026-12-12T00:57:17Z mart slice after resume identical to before

```
What it shows: the loads for ds 2024-02-01 and 2024-02-02 (try 6) died mid-Spark. At the kill, ops.run_log had no
row since T0 and both mart tables showed every ds at its prior hash (10 weather_daily rows, 1 quake_daily row).
After the restart the scheduler retried both as try 7 and published them; the backfill finished by itself; the
`--reprocess failed` resume found nothing left and exited 0. Slice identical to before at the kill and after the resume.

Problem noticed: a SIGKILLed try writes nothing to ops.run_log or ops.alert (the except handler never runs), so
run_log shows try 7 with no try 6. Airflow's `task_instance` history is the only record of the lost attempt.
`stage.weather_daily` holds 910 leftover rows at rest; stage is cleared per ds before each write and no reader uses it.
