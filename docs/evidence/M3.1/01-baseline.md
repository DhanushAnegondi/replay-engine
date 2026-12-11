# M3.1 step 1: baseline before the backfill

Run 2026-12-11, run_id 2026-12-11-M3.1. Engine: PostgreSQL 17.12 (compose `postgres`), Airflow 3.4.1.
Query helper: `docker compose exec -T postgres psql -U warehouse -d warehouse -v ON_ERROR_STOP=1`.

## Expected (written before running)
- Only ds 2024-01-15 loaded (M2.1 `dags test` with D+1, L-006): core.weather_hourly 240, mart.weather_daily 10,
  mart.quake_daily 1, core.quake_event 66 (M1.1b equation 69 = 66 + 1 + 2 was a fixture, not this day).
- All three DAGs paused; one success run each at logical_date 2024-01-16 (manual).

## Snapshot: `psql < docs/evidence/M3.1/snapshot.sql` exit 0
```
     table_name      | days_with_rows | rows |                          snapshot_hash
---------------------+----------------+------+------------------------------------------------------------------
 core.quake_event    |              1 |   66 | 9ba28a77a0620da5dcfaaa41f96dbaf60bf98b55b0fce66b046ac888b085b132
 core.weather_hourly |              1 |  240 | 449b321f7ebc135a76bfcfd6b0b902f75d24626e8bd23a69f077ee298e436862
 mart.quake_daily    |              1 |    1 | 7b856c07282a85c11159446204bcf0b6f9e9dee1b6c10227713d97db4769ae00
 mart.weather_daily  |              1 |   10 | a5d826e2264bb2f773ec7f78c02750d72f11e89487846e39f0fd8a2555f47945
```

## ops.run_log, exit 0
```
     dag_id     |     ds     |                  run_id                  | try | status    | read | written | rejected | collapsed
----------------+------------+------------------------------------------+-----+-----------+------+---------+----------+----------
 weather_hourly | 2024-01-15 | manual__2026-12-11T22:58:53.545554+00:00 |   1 | published |  240 |     240 |        0 |         0
 quake_events   | 2024-01-15 | manual__2026-12-11T22:59:06.303454+00:00 |   1 | failed    |   66 |      66 |        0 |         0
 quake_events   | 2024-01-15 | manual__2026-12-11T22:59:06.303454+00:00 |   2 | failed    |   66 |      66 |        0 |         0
 quake_events   | 2024-01-15 | manual__2026-12-11T22:59:06.303454+00:00 |   3 | failed    |   66 |      66 |        0 |         0
 quake_events   | 2024-01-15 | manual__2026-12-11T23:01:42.477425+00:00 |   1 | published |   66 |      66 |        0 |         0
 daily_marts    | 2024-01-15 | manual__2026-12-11T23:01:59.894675+00:00 |   1 | published |  306 |      11 |        0 |       295
```
The three failed quake tries are M2.1's run on the unmigrated warehouse (L-007); ops.alert holds 3 `run_failed`
and 1 `task_failed:load`. ops.applied_file: usgs 1. raw.landed_file: usgs 1, open_meteo 1.
`ops.rerun_hash_mismatch` = 0; each table has 1 partition_hash row for 2024-01-15.

## Airflow: `airflow dags list` and `airflow dags list-runs <dag>`, exit 0
```
daily_marts    | is_paused True      quake_events | True      weather_hourly | True
weather_hourly | manual__2026-12-11T22:58:53.545554+00:00 | success | logical_date 2024-01-16T00:00:00+00:00
quake_events   | manual__2026-12-11T23:01:42.477425+00:00 | success | logical_date 2024-01-16T00:00:00+00:00
daily_marts    | manual__2026-12-11T23:01:59.894675+00:00 | success | logical_date 2024-01-16T00:00:00+00:00
```

## Finding: the `dags test` runs block ds 2024-01-16 in any backfill
The manual runs sit at logical_date 2024-01-16 but cover ds 2024-01-15 (L-006). A backfill run for ds D has
logical_date D, so the backfill wants logical_date 2024-01-16 for ds 2024-01-16.

`airflow backfill create --dag-id weather_hourly --from-date 2024-01-14 --to-date 2024-01-17 --reprocess-behavior none --dry-run`, exit 0:
```
| 2024-01-14 00:00:00+00:00 |
| 2024-01-15 00:00:00+00:00 |
| 2024-01-17 00:00:00+00:00 |
```
2024-01-16 is skipped. With `--reprocess-behavior completed` the date is listed, but Airflow would clear the old manual
run, which keeps its stored interval 01-15..01-16: ds 01-15 loads twice and ds 01-16 never does.
`scripts/backfill.py` would still count that manual run as a success for "2024-01-16".

Containment: deleted the three `dags test` runs from Airflow metadata only (REST `DELETE /api/v2/dags/{dag}/dagRuns/{run_id}`,
HTTP 204 x3). Their warehouse rows above stay; the backfill republishes ds 2024-01-15 over them. After the delete,
`airflow dags list-runs <dag>` prints `No data found` for all three DAGs.

## Plan for step 2 (lineage order)
`daily_marts` reads both cores. Running `weather_hourly` with its downstream first would build marts before any
quake rows exist. So: `quake_events --no-downstream` first, then `weather_hourly` with `daily_marts` at
`--max-active-runs 2` (Spark).
