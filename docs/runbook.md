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
- `scripts/backfill.py` unpauses each DAG, because a queued backfill run moves to running only while the DAG is unpaused (Airflow 3.4.1 `dagrun.py`, `is_paused` check) (L-008).
  When the step ends it pauses the DAG again if it found it paused (commit `b76bbc7`). After a timeout (exit 2) the
  DAG stays unpaused because runs are still active; after an exit 3 (a failed Airflow CLI call) it may too: pause it by hand. The one live run the scheduler may
  create at unpause still fails its not_null audit while the ERA5 lag stands, and marts refuse to build; that is
  expected, not a backfill failure. Drill D saw no live run ([drill-reprocess-failed.md](evidence/M6/drill-reprocess-failed.md)).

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
- `--reprocess` selects per date (test: `tests/dags/test_reprocess_selection.py`). Only the latest run per date
  counts. A running or queued run is never recreated under any value, and the symptom is exit 2 at the timeout.
  `failed` also recreates a failed scheduled or manual run in place and rewrites it to run type backfill.
- If `backfill create` is refused with `AlreadyRunningBackfill`, the script retries every 15 s until the active
  backfill ends, then creates its own; past `--timeout-minutes` it exits 2.

## Rerun (same input, same output)
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --reprocess completed
```
`land` finds the existing raw file and calls no API; a day with no raw file is fetched, so use `--replay` to forbid
that. Each pass adds one `ops.partition_hash` row per table x ds;
the hash must equal the earlier ones.

## Replay (rebuild from landed raw files only)
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --replay
```
`--replay` and `--refetch` imply `--reprocess completed` (T9, commit `71d4f5a`, on main; without it a fully
backfilled range lists 0 runs: D7a, D7b). `land` ends `success` (0.06 to 0.16 s on the one day logged, D7a): it adopts the files on
disk into `raw.landed_file` and never fetches. A missing file fails closed (R22, D1): no ledger row gives the R22
error from `land`; a ledger row whose file is gone gives `RawIntegrityError ... unreadable` from the load, a failed
`ops.run_log` row and a `run_failed` alert, and core is untouched. Replay into an emptied core: also
`truncate ops.applied_file`, or the quake input digest (sha256 over every applied usgs file, R17) names files the
new core has not applied yet, and partition hashes are filed under the wrong input. A replay from raw brings back
anything erased from core but not from raw.

## Refetch (recover a day landed before the source was complete)
A weather day landed while ERA5 still had gaps carries nulls, and every load of it fails audit
(`ops.alert`: `stage.weather_hourly:not_null=240`) while core keeps its prior state. Once the archive has the day:
```
uv run python scripts/backfill.py --dag weather_hourly --from <d1> --to <d2> --refetch
```
`land` calls the API again and lands the answer beside the old file; raw is append-only and nothing is deleted.
Load reads the most recently landed weather file of the day (`raw.landed_file.landed_at`, then sha256). Bytes
identical to a landed file land nothing, so the day stays as it was. Before: `select ds, sha256, landed_at from
raw.landed_file where source = 'open_meteo' and ds between '<d1>' and '<d2>'`. After: each day's last
`ops.run_log` row is `published` with `input_sha256` = the newest file's sha256, and a later plain rerun logs
the same hash. For quakes `--refetch` lands the current USGS answer as one more file; load merges all (R16).
`--refetch` with `--replay` is refused (exit 2). A refetch of a range Airflow already backfilled needs
`--reprocess completed`, which `--refetch` now implies; the old `--reprocess failed` form listed 0 runs (D7b). Every
Open-Meteo refetch lands a new file, because the bytes differ in `generationtime_ms`; core and the partition hash
do not change, `input_sha256` does (D3b, D7b).

### ERA5 lag
A weather day that failed `not_null` is recovered by the refetch above once the archive has it. The plan's rule:
refetch weather days older than 6 days that failed `not_null` (`00-audit-plan.md`, T7; the 6 days is the plan's
figure, the archive lag itself is unverified).

### Weekly quake revision refetch
Quake revisions after the day are not picked up automatically. Per the plan, refetch the last 30 days weekly
(`00-audit-plan.md`, T7):
```
uv run python scripts/backfill.py --dag quake_events --from <today-30> --to <today-1> --refetch
```
Deleted events arrive as `deleted` tombstones (R20; Q1 2024: 38, D7b); marts count live events only. The USGS 20000
cap is an HTTP 400, not a truncation: keep windows daily.

### Bad raw file
A corrupt, unreadable or misnamed raw file fails the `land` task on every rerun: `adopt` raises `RawIntegrityError`
before load runs, so there is no `ops.run_log` row and no `run_failed` alert, only the Airflow `task_failed:land`
alert. Since M6 (`f8b8f59`) a missing raw file (`NoRawFile`) or a bad one (`RawIntegrityError`) fails `land` on the first try with no retry; other errors still retry. A file missing while its ledger row stays fails in `load` instead (D1; quakes read every file of the day,
weather only the newest) and does write the failed row and the alert. A fresh body with a bad feature now lands nothing (R23): `land` fails with the `task_failed:land` alert and the
retry or a later refetch fetches again, so no manual step. The recovery below, not yet drilled, is only for files
landed before R23 or corrupted on disk: delete the `raw.landed_file` row and the file, then run the refetch above for
that day. For the load-side cases, check with `select * from ops.alert order by alert_id desc limit 5`: the failed
`ops.run_log` row has zero counts, so the reject count is only in the alert detail (D2-D5, a parse reject).

### Offline replay (network cut, from D7a)
Cut: `docker network create --internal replay_offline_net`; for each of postgres, airflow-apiserver,
airflow-scheduler, airflow-dag-processor: `docker network connect --alias <service> replay_offline_net
replay-engine-<service>-1`, then `docker network disconnect replay-engine_default replay-engine-<service>-1`.
Switching networks breaks the scheduler's and dag-processor's Postgres connections: restart exactly those two with
`docker restart` after the cut and again after the restore, while no backfill runs, then probe (archive host must
fail name resolution; api-server health 200; postgres `select 1`). Never run `docker compose up` while the services
are off the default network: its one-shot services `warehouse-migrate` and `airflow-init` cannot resolve `postgres`
and `warehouse-migrate` exits 1 (D7a). Run `backfill.py --replay` (all four steps in D7a, one at a time), then
restore in reverse: connect each to `replay-engine_default` with its alias, disconnect `replay_offline_net`, `docker
network rm replay_offline_net`, restart the scheduler and dag-processor. Expected: `7 success, 0 failed []` per
step, snapshot hashes and `raw.landed_file` count unchanged (whatever the before count is; 280 after M5 D7b).

## Raw backup
Raw is not in git. Back up `data/raw` together with `pg_dump -t raw.landed_file` (`00-audit-plan.md`, T7). A restored
`data/raw` without the table is rebuilt by `adopt`; with it, `RawStore.read` re-verifies each sha256 (D4: 186 of 186
files).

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
