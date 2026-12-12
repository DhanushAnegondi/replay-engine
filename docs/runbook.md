# Runbook: backfill, rerun, replay, resume

Stack: `docker compose up -d --wait` (Airflow 3.4.1, Postgres 17 on 127.0.0.1:5433). Migrations run only through
the compose `warehouse-migrate` service, never by hand (L-007). One backfill at a time; memory is the limit.

Checks after every action (`psql` = `docker compose exec -T postgres psql -U warehouse -d warehouse`):
```
psql < docs/evidence/M3.1/checks.sql     # rerun_hash_mismatch = 0, one hash per table x ds, run_log equation
psql < docs/evidence/M3.1/snapshot.sql   # per-table rows and snapshot hash over 2024-01-01..2024-03-31
```
Save the snapshot before any rewrite; after a rerun or replay the four snapshot hashes must not change.

## Before the first backfill
- `airflow dags test X D` runs leave a run at logical_date D for ds D-1 (L-006). A backfill skips or clears that
  logical date, so ds D never loads. Delete such runs first (REST `DELETE /api/v2/dags/{dag}/dagRuns/{run_id}`),
  or keep `dags test` out of ranges you will backfill. Check with `airflow backfill create ... --dry-run`:
  every date in the range must be listed.
- `scripts/backfill.py` unpauses each DAG, which also starts the live schedule (L-008). With ERA5's lag the live
  weather run fails its not_null audit and marts refuse to build; that is expected, not a backfill failure.

## Backfill
Lineage order: both cores before the marts.
```
uv run python scripts/backfill.py --dag quake_events   --from 2024-01-01 --to 2024-03-31 --no-downstream
uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31
```
The second command also backfills `daily_marts` (Spark; `--max-active-runs` defaults to 2). Measured: quake
1.5 min, weather + marts 19 min for 91 days. Exit 0 prints `91 success, 0 failed []` per DAG.

How `backfill.py` steps:
- `--reprocess` applies to the root DAG only. Downstream steps always use `--reprocess-behavior completed`, so
  marts are rebuilt for every day whose inputs the run may have rebuilt (a `--reprocess failed` resume, a
  `--refetch`). Rebuilding a mart whose inputs did not change writes the same hash.
- Upstream gate: `daily_marts` needs both cores. Before any backfill is created, every core this run does not
  backfill must have an `ops.run_log` row with `status = 'published'` for every ds in the range; right before
  the marts step both cores are checked again. A gap exits 1 and names the DAG and days, e.g.
  `daily_marts 2023-12-30..2024-01-02: quake_events not published on 2023-12-30..2023-12-31`. The check reads
  the warehouse through `WAREHOUSE_DSN` when set, otherwise through `docker compose exec postgres psql`.
- Per-day states count only backfill runs (`list-runs` minus `list-runs --no-backfill`, which filters on
  `run_type`; a scheduled run a backfill took over keeps its `scheduled__` id), the latest per day by
  `run_after`, then `start_date` (not started counts as latest), then `run_id`.
- If `backfill create` is refused with `AlreadyRunningBackfill`, the script retries every 15 s until the active
  backfill ends, then creates its own; past `--timeout-minutes` it exits 2.

## Rerun (same input, same output)
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --reprocess completed
```
Land finds the existing raw file and calls no API. Each pass adds one `ops.partition_hash` row per table x ds;
the hash must equal the earlier ones.

## Replay (rebuild from landed raw files only)
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --replay --reprocess completed
```
`land` is skipped (task state `skipped`); load reads `raw.landed_file`. Replay into an emptied core: also
`truncate ops.applied_file`, or the quake input digest (sha256 over every applied usgs file, R17) names files the
new core has not applied yet, and partition hashes are filed under the wrong input. A replay from raw brings back
anything erased from core but not from raw.

## Refetch (recover a day landed before the source was complete)
A weather day landed while ERA5 still had gaps carries nulls, and every load of it fails audit
(`ops.alert`: `stage.weather_hourly:not_null=240`) while core keeps its prior state. Once the archive has the day:
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --refetch --reprocess failed
```
`land` calls the API again and lands the answer beside the old file; raw is append-only and nothing is deleted.
Load reads the most recently landed weather file of the day (`raw.landed_file.landed_at`, then sha256). Bytes
identical to a landed file land nothing, so the day stays as it was. Before: `select ds, sha256, landed_at from
raw.landed_file where source = 'open_meteo' and ds between '<d1>' and '<d2>'`. After: each day's last
`ops.run_log` row is `published` with `input_sha256` = the newest file's sha256, and a later plain rerun logs
the same hash. For quakes `--refetch` lands the current USGS answer as one more file; load merges all (R16).
`--refetch` with `--replay` is refused (exit 2).

## Resume after a crash
If the scheduler dies mid-backfill, `backfill.py` exits 3. Bring the stack back:
```
docker compose up -d --wait
```
The restarted scheduler resumes the killed backfill by itself and retries tasks that died in flight (drill: try 6
killed, try 7 published). Rerun what is left right away, which also creates the downstream step the killed
script never reached:
```
uv run python scripts/backfill.py --dag <dag> --from <d1> --to <d2> --reprocess failed
```
While the resumed backfill is active, `backfill create` is refused with `AlreadyRunningBackfill` (L-010); the
script waits for it to end, then creates its own (still active after `--timeout-minutes`: exit 2). The marts
step reprocesses completed days, so marts built before the crash from older inputs are rebuilt. Repeat until it
prints `0 failed`. A load publishes a day in one transaction (merge, partition hash and run_log commit
together), so a killed load leaves the day at its prior published state, never half written. A killed try
leaves no ops.run_log or ops.alert row; Airflow's task_instance history is the only record of it.
