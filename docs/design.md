# DE-04 design: idempotent backfill and replay

Status: proposed (M0.2, data-architect, 2026-12-11). Reviewers: `data-reviewer`, Neon. DDL: `sql/ddl.sql`.
Goal (PLAN.md): any day can be backfilled, replayed or rerun any number of times with byte-identical tables,
and no row reaches readers before its audit passes. Everything below is the smallest design that proves that.

Flow per run: `API -> data/raw/<source>/<ds>.json.gz (+sha256) -> stage.* -> audits -> core.* | mart.*`, with
`ops.run_log`, `ops.partition_hash` and `ops.alert` written on every run. Replay skips the API step.

## Grain and keys

| Table | Grain (one row per) | Key | History | Owner DAG |
|---|---|---|---|---|
| `raw.landed_file` | landed file version | `(source, ds, sha256)` | append-only | weather_hourly, quake_events |
| `core.city` | city | `city_id` (fixed seed, 10 rows) | none, pinned in DDL | - |
| `core.weather_hourly` | city x UTC hour | `(city_id, ts_utc)`; `ds = ts_utc::date` | restate whole day | weather_hourly |
| `core.quake_event` | USGS event, latest revision | `event_id`; version `(updated_ms, row_sha256)` | SCD1; old revisions live in raw | quake_events |
| `mart.weather_daily` | city x UTC day | `(ds, city_id)` | restate whole day | daily_marts |
| `mart.quake_daily` | UTC day with >= 1 event | `ds` | restate whole day | daily_marts |
| `ops.run_log` | DAG x ds x run x try | `(dag_id, ds, run_id, try_number)` | append-only | all |
| `ops.partition_hash` | table x ds x run x try | `(table_name, ds, run_id, try_number)` | append-only | all |

- All instants are UTC, stored as `timestamp` (no zone) so `ds` is an immutable generated column `ts::date`.
  The business day is the UTC day for every table; no consumer asked for a local day.
- Measures are `numeric`, never float: weather at the API's 1-decimal scale, quake values unscaled (exact source text).
  Python parses JSON with `parse_float=Decimal`, so no binary rounding enters the hash.
- Weather source grain: Open-Meteo returns 24 hourly rows per city per day (probed). Quake source grain: one
  feature per `id`; a duplicate `id` inside one file is kept by the highest `(updated, row_sha256)`.
- `core.quake_event.ds` is the origin date. USGS deletions are not applied (no delete signal in our query); the
  contract says so. Core and mart tables hold no load metadata (no run id, no `loaded_at`): lineage is in `ops`.
- No personal data in any source. One app role owns all schemas (local only).

## Write paths

All three DAGs run the same four steps per `ds`; the publish step differs.

1. **Land** (skipped on replay and when `raw.landed_file` already has the file): fetch, gzip with `mtime=0`,
   write `<ds>.json.gz.tmp`, `os.replace` to `<ds>.json.gz`, insert `raw.landed_file`. `sha256` is over the
   uncompressed bytes. Raw is write-once: a USGS refetch first renames the old file to `<ds>.<sha8>.json.gz`.
2. **Stage** (one transaction): `delete from stage.X where ds = :ds`, insert parsed rows. Rows that fail to
   parse or cast are counted as rejected, never silently nulled.
3. **Audit**: each `dq/` check is a SQL query returning violating rows of `stage.X where ds = :ds`. Any row
   fails the audit: write `ops.alert` (check name, count), `ops.run_log` status `audit_failed`, fail the task.
   Core stays on its last published version; stage keeps the rejected candidate for diagnosis.
4. **Publish** (one transaction, below), then `ops.partition_hash` and `ops.run_log` in the same transaction.

Every task first takes `pg_advisory_lock(<table_no>, <yyyymmdd>)` on its own connection, so a backfill and a
scheduled run never interleave on one partition. A killed worker drops the connection and the lock with it.

**weather_hourly** (delete + insert of one day):
```sql
begin;
delete from core.weather_hourly where ds = :ds;
insert into core.weather_hourly (city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m)
select city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m
from stage.weather_hourly where ds = :ds;
-- insert ops.partition_hash, ops.run_log
commit;
```
**quake_events** (revision-aware MERGE; newer wins, older or equal is a no-op, a tie on `updated` breaks on the
row hash so any order of applying files gives the same table):
```sql
merge into core.quake_event t
using (select distinct on (event_id) * from stage.quake_event where ds = :ds
       order by event_id, updated_ms desc, row_sha256 desc) s
on t.event_id = s.event_id
when matched and (s.updated_ms, s.row_sha256) > (t.updated_ms, t.row_sha256) then update set ...
when not matched then insert (...) values (...);
```
**daily_marts**: Spark reads `core.* where ds = :ds` over JDBC, computes in `DecimalType`, rounds once, and
appends to `stage.weather_daily` / `stage.quake_daily` (Python cleared that `ds` first). Python then audits and
publishes with the same delete + insert as weather. An empty day publishes zero rows, which clears stale ones.

Alternatives costed (estimates, 1x = 240 rows/day, 10x = 100 cities):

| Arm | Per publish | 3-year objects | Reader impact | Verdict |
|---|---|---|---|---|
| A. delete + insert in one tx | 240 deletes + 240 inserts (2,400 at 10x), 1 commit | 1 table, 1 index on `ds` | none (MVCC) | **pick** |
| B. table partition per day, build + attach | 1 `CREATE`, 240 inserts, `DETACH`/`ATTACH`, `DROP` | 1,095 partitions | DDL locks on the parent | reject: DDL per run for 21.6k rows |

Reverse trigger: one day exceeds ~1M rows or the publish transaction exceeds 5 s; then move to arm B.

## Interval mapping (planner)

| DAG | Schedule | `ds` | Reads | Writes |
|---|---|---|---|---|
| `weather_hourly` | `@daily` | `data_interval_start` as UTC date | `data/raw/open_meteo/<ds>.json.gz` (10 cities, 1 file) | `core.weather_hourly` rows of `ds` |
| `quake_events` | `@daily` | same | `data/raw/usgs/<ds>*.json.gz`, origin window `[ds, ds+1)` | `core.quake_event` rows with origin `ds` |
| `daily_marts` | `@daily` | same | `core.weather_hourly`, `core.quake_event` rows of `ds` | `mart.*` rows of `ds` |

- Every edge is identity (day `d` maps to day `d`). There is no rollup or rolling window, so there is no other
  mapper. The planner is one function: `plan(dag, start, end)` returns the root range followed by each
  downstream DAG with the same range, from a static edge map `{weather_hourly: [daily_marts],
  quake_events: [daily_marts]}`. Each step is one `airflow backfill create --dag-id .. --from-date .. --to-date ..`,
  started after the previous one finishes.
- `daily_marts` first checks that `ops.partition_hash` has a published row for both inputs of `ds`; if not, the
  task fails and retries. It never computes from a missing input.
- Staleness: a mart is stale when the input hash it recorded (`input_sha256` = sha256 of the two upstream
  partition hashes) differs from the latest upstream hashes. A restated weather or quake day therefore always
  enqueues `daily_marts` for the same day.
- Backfill concurrency: `max_active_runs=4` for ingest, `2` for `daily_marts` (one Spark JVM each).
- Resume after a kill: rerun the same `backfill create` with reprocess behavior `failed`, so completed days are
  skipped (Airflow 3.4.1 flag name unverified; M2.1 confirms it from the official docs).

## Determinism rules

1. The only clock is `data_interval_start`. No `now()`, `current_date` or `datetime.now()` in partition logic;
   `now()` defaults appear only in `ops` and `raw.landed_file` audit columns, which are never hashed.
2. A run's only input is the landed raw file(s) for its `ds` plus `core.city`. The API is called only in step 1.
3. Parse to `Decimal`, cast to fixed `numeric` types, timestamps as UTC. Dedup uses a total order (rule above).
4. Reference data is pinned: `core.city` is seeded by the DDL and changes only by a reviewed migration.
5. Spark: `DecimalType` arithmetic, no `rand()`, no `monotonically_increasing_id`, explicit `orderBy` before write.
6. Partition hash, stored in `ops.partition_hash` after every publish:
   ```sql
   select count(*), encode(sha256(convert_to(coalesce(
            string_agg(t::text, E'\n' order by <primary key>), ''), 'UTF8')), 'hex')
   from core.weather_hourly t where t.ds = :ds;
   ```
7. `rerun_hash_mismatch` = rows in view `ops.rerun_hash_mismatch`: same table, `ds` and input sha with more than
   one output hash. It must be 0. Quake hashes may change between runs only when a new raw version lands, which
   changes `input_sha256`, so a revision is never counted as a mismatch.

## WAP audits

Audits run on stage, before publish; each returns violating rows (M1.3 builds them in `dq/`).

| Table | Check | Fails when |
|---|---|---|
| weather | `completeness` | row count of `ds` != 240, or any city without 24 distinct hours of `ds` |
| weather | `key_unique` | a `(city_id, ts_utc)` appears twice |
| weather | `not_null` | any measure is null (archive not ready yet, or schema drift) |
| weather | `range` | temp outside [-90, 60], precip < 0, wind < 0, humidity outside [0, 100] |
| quake | `in_window` | origin outside `[ds, ds+1)` |
| quake | `valid_row` | null id, magnitude outside [-2, 10], status not in (automatic, reviewed) |
| quake | `volume` | 0 events, or more than 3x the trailing landed median (inferred bound; tune on the backfill) |
| marts | `reconcile` | `mart.weather_daily` row count != cities in core for `ds`; `sum(precip_sum)` != core sum; quake `events` != core count |

`ops.run_log` invariant: `rows_read = rows_written + rows_rejected` (a check constraint). `rows_read` = rows in the
raw file; `rows_rejected` = parse failures plus, on `audit_failed`, every row of the day; `rows_written` = rows
submitted to publish (for MERGE this includes older revisions that turn into no-ops).

## Failure table

| Failure | Detection | Blast radius | Recovery |
|---|---|---|---|
| Duplicate run of one `ds` | same input sha in `ops.partition_hash` | none: delete + insert / newer-wins | nothing; hash identical |
| Crash after land, before stage | Airflow task failed | none: raw is complete, core unchanged | retry reuses the landed file |
| Crash mid stage or mid publish | task failed | none: the transaction rolls back | retry; stage is rebuilt for `ds` |
| Crash after publish commit, before task success | Airflow retry | none | retry republishes; same hash |
| API error, 429 or timeout | HTTP status | that `ds` only | task retries with backoff; no file, no write |
| Empty or partial source day (weather) | `completeness` audit | that `ds` stays on last published version | alert; refetch after the source fills in |
| Corrupt raw file | sha256 mismatch on replay | that `ds` | alert; refetch is an operator action |
| Audit failure | `ops.alert` row names table and check | that `ds` held; downstream marts wait | fix, rerun the `ds`; planner enqueues marts |
| Revised quake event | newer `updated_ms` | that event's origin day and its mart day | MERGE updates; rerun `daily_marts` for the day |
| Older revision replayed | `(updated_ms, row_sha256)` not greater | none | MERGE no-op |
| Backfill killed mid-range | dag runs left failed or queued | unfinished days only | rerun backfill, reprocess failed only |
| Backfill and scheduled run on one `ds` | advisory lock | none | second writer waits, then rewrites identically |
| Mart computed before its inputs | readiness check on `ops.partition_hash` | none | task fails and retries |

RPO 0 for any landed day (replay rebuilds every layer from raw). RTO for the whole range: one replay backfill.

## SLOs

| Metric | Target | Evidence |
|---|---|---|
| Rerun determinism, 3 reruns + 1 raw replay of 2024-01-01..03-31 | `rerun_hash_mismatch = 0` | M3.1 |
| Completeness of `core.weather_hourly` | 90 of 90 days at 240 rows | M3.1 query |
| Oracle agreement (Neon, straight from the API) | 0 differing values | M3.2 |
| Partitions published without passing audit | 0 | drill test M2.3 |
| Full 90-day weather backfill wall time (laptop) | < 30 min | inferred, measured in M3.1 |
| Weather freshness | not an SLO: archive lag about 5 days (unverified); a not-ready day fails `not_null` and retries | - |

## Scale math

Estimates unless marked; M1.1 replaces them with measured file sizes.

| Item | Arithmetic | 1x (90 days) | 3 years | 10x (100 cities) |
|---|---|---|---|---|
| Weather rows | 10 cities x 24 h = 240/day (probed) | 21,600 | 262,800 | 2.6M |
| Weather table | ~100 B/row incl. tuple header | ~2 MB | ~26 MB | ~260 MB |
| Weather raw | ~1.5 KB JSON/city-day, ~4x gzip | ~0.3 MB | ~4 MB | ~40 MB |
| Weather API calls | 1 call/day (multi-location, unverified; else 10) | 90 (or 900) | - | 90 (or 9,000) |
| Quake rows | ~100 events/day (probed) | ~9,000 | ~110k | same (global feed) |
| Quake raw | ~1.2 KB/feature, ~6x gzip | ~1.8 MB | ~22 MB | same |
| Marts | 10 + 1 rows/day | 990 | ~12k | ~110k |
| Reruns and replay | land step skipped: 0 API calls | 0 | - | 0 |

At 1x every table fits in shared buffers; one publish moves 240 rows (well under a second, inferred). Spark JVM
start (~10-20 s, inferred) dominates `daily_marts`: 90 days / 2 parallel x ~20 s is about 15 min. Cost: $0
(local Docker, keyless free APIs; Open-Meteo's non-commercial limit is 10,000 calls/day, cited, unverified here).

## What we did not build

- **All-or-nothing publish of a whole backfill** (Iceberg branch fast-forward in the spec). We publish per day,
  so a reader can see some days restated and others not mid-backfill. Lifts when a consumer reads a range.
- **Persisted plan store with content hash.** Airflow's backfill and dag-run records plus `ops` are the plan
  state; the edge map is 2 lines. Lifts at a third downstream DAG or a non-identity mapping.
- **Interval mappers for rollups and rolling windows.** No such table exists. Lifts with the first monthly mart.
- **Watermarks and automatic restatement of late data.** Weather days are closed when the audit passes; quake
  revisions after the day are picked up only by an explicit refetch backfill.
- **Partition leases table, Airflow pools, priority weights.** One advisory lock and `max_active_runs` cover a
  single-laptop deployment with no production load to protect.
- **Postgres table partitioning, batched 30-day Spark jobs, SCD2 for quakes, USGS delete handling, roles per
  layer, OpenLineage.** Each costs code for a load this size does not need.
