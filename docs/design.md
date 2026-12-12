# DE-04 design: idempotent backfill and replay

Status: proposed, revised once after review (rulings R1-R15 in `docs/review-m0.2.md`). DDL: `sql/ddl.sql`.
Goal (PLAN.md): any day can be backfilled, replayed or rerun any number of times with byte-identical tables,
and no row reaches readers before its audit passes. Everything below is the smallest design that proves that.

Flow per `ds`: task `land` (API -> `data/raw/<source>/<ds>.<sha8>.json.gz`) then task `load` (lock -> stage ->
audit -> publish -> hash -> unlock). Every `load` writes `ops.run_log`, `ops.partition_hash` and, on failure,
`ops.alert`. Replay runs both tasks, but `land` only adopts files from disk and never fetches (R22).

## Grain and keys

| Table | Grain (one row per) | Key | History | Owner DAG |
|---|---|---|---|---|
| `raw.landed_file` | landed file (content-addressed) | `(source, ds, sha256)` | append-only | weather_hourly, quake_events |
| `core.city` | city | `city_id` (seeded, 10 rows) | none, pinned in DDL | - |
| `core.weather_hourly` | city x UTC hour | `(city_id, ts_utc)`; `ds = ts_utc::date` | restate whole day | weather_hourly |
| `core.quake_event` | USGS event, latest revision | `event_id`; version `(updated_ms, row_sha256)` | SCD1; revisions live in raw | quake_events |
| `mart.weather_daily` | city x UTC day | `(ds, city_id)` | restate whole day | daily_marts |
| `mart.quake_daily` | UTC day with >= 1 event | `ds` | restate whole day | daily_marts |
| `ops.run_log`, `ops.partition_hash` | DAG or table x ds x run x try | `(.., ds, run_id, try_number)` | append-only | all |

- Instants are UTC in `timestamp` columns, so `ds` is an immutable generated column `ts::date`. The business
  day is the UTC day for every table; no consumer asked for a local day.
- Every measure is `numeric` at a fixed scale (R4): weather at the API's 1 decimal, quake magnitude
  `numeric(5,3)`, coordinates `numeric(10,7)`, depth `numeric(8,3)`. Python parses JSON with
  `parse_float=Decimal`, and the stage insert casts to these types, so rounding happens once, in Postgres.
- Weather source grain: 24 hourly rows per city per day (probed). Open-Meteo is called once per day for all 10
  cities with `models=era5`; the response array is mapped to cities by request order, which is
  `order by city_id` (R13). Quake source grain: one feature per `id`.
- `row_sha256` (R9) is defined once: `sha256(convert_to(ops.quake_row_text(<10 persisted fields>), 'UTF8'))`,
  computed in the stage insert. `updated_ms` and `row_sha256` are NOT NULL; a feature without `id` or
  `properties.updated` is rejected before dedup.
- `core.quake_event.ds` is the origin date. USGS deletions are applied as tombstones (R20, migration 003): the
  query sends `includedeleted=true` and a deleted event is stored with status `deleted`. Core and mart tables hold no load metadata: lineage is in `ops`. No personal data in any source.

## Write paths

**`land`** (no lock, idempotent): first `adopt` registers every file on disk for `(source, ds)` (an unreadable or
misnamed file raises `RawIntegrityError` here). If the ledger then has a file and this is not a refetch (weather and
quakes, R18), do nothing. If it is a replay and there is no file, or a refetch under replay, fail: replay never
fetches (R22). Otherwise fetch, check the body with the same parser as `stage` (T1; a bad body lands nothing, and for quakes any feature that fails parsing makes it bad, R23), take `sha256` of the uncompressed bytes, gzip with `mtime=0`, write
`<ds>.<sha8>.json.gz.tmp`, `os.replace` to `<ds>.<sha8>.json.gz`, then
`insert into raw.landed_file .. on conflict do nothing`. Files are never renamed or overwritten (R6). Before
fetching, `land` registers any file on disk that is missing from `raw.landed_file` (a crash between rename and
insert), so a stale `.tmp` or an unregistered file is recognized and repaired by the next run.

**`load`** (R1): one task, one connection, holding a session advisory lock from first read to last write.
A killed worker drops the connection and the lock with it.

| DAG | Lock(s), taken in this order | Input digest `input_sha256` |
|---|---|---|
| weather_hourly | `(1, yyyymmdd)` | sha of the newest landed file (`landed_at` desc, `sha256` desc, limit 1); a refetch can land a second file and the newest wins (R18) |
| quake_events | `(2, 0)`: one global lock for all quake writers (R8) | sha256 over the sorted shas of every file in `ops.applied_file` for source `usgs` (R17, which replaced the per-`ds` digest of R5) |
| daily_marts | `(3, yyyymmdd)`, then `(1, yyyymmdd)`, then `(2, 0)` (R10) | sha256 of the weather and quake partition hashes of `ds` |

Steps inside the lock:
1. **Stage**: `delete from stage.X where ds = :ds`, then insert parsed rows from every input file. Any quake
   feature that fails parsing fails the day (R19); nothing is silently nulled.
2. **Audit**: each `dq/` check is SQL returning violating rows of `stage.X where ds = :ds`. Any row fails the
   audit: commit `ops.alert` (check, count) and `ops.run_log` status `audit_failed`, fail the task. Core stays
   on its last published version; stage keeps the rejected candidate for diagnosis.
3. **Publish**, in one transaction with `ops.partition_hash` and `ops.run_log`:

weather_hourly and both marts, delete + insert of one day (an empty day publishes zero rows and clears stale ones):
```sql
begin;
delete from core.weather_hourly where ds = :ds;
insert into core.weather_hourly (city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m)
select city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m
from stage.weather_hourly where ds = :ds;
insert into ops.partition_hash (..) select .., row_count, hash from ops.weather_hourly_hash(:ds);
commit;
```
quake_events, revision-aware MERGE. Newer wins; older or equal is a no-op; a tie on `updated_ms` breaks on
`row_sha256`, so applying the files in any order gives the same table:
```sql
merge into core.quake_event t
using (select distinct on (event_id) * from stage.quake_event where ds = :ds
       order by event_id, updated_ms desc, row_sha256 desc) s
on t.event_id = s.event_id
when matched and (s.updated_ms, s.row_sha256) > (t.updated_ms, t.row_sha256) then update set ..
when not matched then insert (..) values (..);
```
In the same transaction, before the MERGE, `load` collects the old `ds` of every core row the MERGE will
replace; after it, it writes a `partition_hash` row for `:ds` and for each of those days (R8).

**daily_marts**: under its three locks, Spark (local mode) reads `core.* where ds = :ds` over JDBC with
`.option("driver", "org.postgresql.Driver")` (lesson L-002), aggregates in `DecimalType`, rounds once, and
appends to `stage.weather_daily` / `stage.quake_daily` (Python cleared that `ds` first). No `orderBy` (R14):
row order is irrelevant to the delete + insert and to the hash. Python then audits stage against the locked core
rows and publishes.

Alternatives costed (estimates, 1x = 240 rows/day, 10x = 100 cities):

| Arm | Per publish | 3-year objects | Reader impact | Verdict |
|---|---|---|---|---|
| A. delete + insert in one tx | 240 deletes + 240 inserts (2,400 at 10x), 1 commit | 1 table, 1 index on `ds` | none (MVCC) | **pick** |
| B. table partition per day, build + attach | 1 `CREATE`, 240 inserts, `DETACH`/`ATTACH`, `DROP` | 1,095 partitions | DDL locks on the parent | reject: DDL per run for 21.8k rows |

Reverse trigger: one day exceeds ~1M rows or the publish transaction exceeds 5 s; then move to arm B.

## Interval mapping (planner)

All three DAGs use `CronDataIntervalTimetable("0 0 * * *", timezone="UTC")` (R2: in Airflow 3.4.1 `@daily` is
point-in-time by default) and `ds = data_interval_start` as a UTC date.

| DAG | Reads | Writes |
|---|---|---|
| `weather_hourly` | `data/raw/open_meteo/<ds>.*.json.gz` (one file, 10 cities) | `core.weather_hourly` rows of `ds` |
| `quake_events` | `data/raw/usgs/<ds>.*.json.gz` (all versions), origin window `[ds, ds+1)` | `core.quake_event`, origin `ds` (+ days events left) |
| `daily_marts` | `core.weather_hourly`, `core.quake_event` rows of `ds` | `mart.*` rows of `ds` |

- Every edge is identity (day `d` to day `d`); there is no rollup or rolling window, so no other mapper.
  `plan(dag, start, end)` returns the root range, then each downstream DAG over the same range, from a static
  edge map `{weather_hourly: [daily_marts], quake_events: [daily_marts]}`.
- Each plan step is one `airflow backfill create --dag-id .. --from-date .. --to-date .. --max-active-runs N`;
  the planner waits for it to finish before starting the next (R3). Rerun: `--reprocess-behavior completed`.
  Resume after a kill: `--reprocess-behavior failed`, so finished days are not run again.
- `daily_marts` checks under its locks that both inputs of `ds` have a published `partition_hash`; if not, the
  task fails and retries. A mart is stale when its recorded `input_sha256` differs from the current upstream
  hashes, so restating any input day always enqueues `daily_marts` for that day.
- `max_active_runs`: 4 for weather_hourly, 1 effective for quake_events (global lock), 2 for daily_marts.

## Determinism rules

1. The only clock is `data_interval_start`. No `now()`, `current_date` or `datetime.now()` in partition logic;
   `now()` defaults exist only in `ops` and `raw.landed_file` audit columns, which are never hashed.
2. A `load` reads only the landed files for its `ds` (all of them for quakes, R5) plus `core.city`. The API is
   called only in `land`.
3. Parse to `Decimal`, cast to fixed-scale `numeric`, timestamps as UTC. Dedup uses a total order.
4. Reference data is pinned: `core.city` is seeded by the DDL and changes only by a reviewed migration.
5. Spark: `DecimalType` arithmetic, no `rand()`, no `monotonically_increasing_id`, no `orderBy`.
6. One hash function per table (R4): `ops.weather_hourly_hash(ds)`, `ops.quake_event_hash(ds)`,
   `ops.weather_daily_hash(ds)`, `ops.quake_daily_hash(ds)`, each returning `(row_count, hash)`. Rows are
   formatted explicitly (`to_char` ISO for timestamps, fixed-scale numerics as-is, `quote_nullable` for text,
   `|` separator), joined in `order by <key> collate "C"`, then sha256. No `t::text`, so DateStyle, bytea_output
   and collation cannot change a hash. Proven on pg 17: identical hashes under `SQL, DMY` and `ISO, YMD`.
7. `rerun_hash_mismatch` = rows in view `ops.rerun_hash_mismatch` (same table, `ds` and input digest, more than
   one hash). An empty view is not enough (R11): acceptance also requires a hash row for every expected day in
   every pass:
   ```sql
   select count(*) from (
     select ds from ops.partition_hash
     where table_name = 'core.weather_hourly' and ds between '2024-01-01' and '2024-03-31'
     group by ds having count(*) >= 5 and count(distinct hash) = 1) d;   -- expect 91
   ```
   (5 = 1 backfill + 3 reruns + 1 raw replay; retries only add rows.)

## WAP audits

Audits run on stage inside the lock, before publish; each returns violating rows (M1.3 builds them in `dq/`).

| Table | Check | Fails when |
|---|---|---|
| weather | `completeness` | row count of `ds` != 240, or any city without 24 distinct hours of `ds` |
| weather | `key_unique` | a `(city_id, ts_utc)` appears twice |
| weather | `not_null` | any measure is null (archive not ready yet, or schema drift) |
| weather | `range` | temp outside [-90, 60], precip < 0, wind < 0, humidity outside [0, 100] |
| quake | `in_window` | origin outside `[ds, ds+1)` |
| quake | `valid_row` | null field the core table requires, magnitude outside [-2, 10], status not in (automatic, reviewed) |
| marts | `reconcile` | weather mart rows != cities in locked core for `ds`; `sum(precip_sum)` != core sum; quake `events` != core count |

Volume is monitor-only (R12): `obskit` alerts when a quake day's row count is below 1 or above 5000 (fixed bounds, `QUAKE_VOLUME_BOUNDS`; no trailing median), but never
blocks publish; a zero-event quake day publishes (and the quake mart has no row for it).

`ops.run_log` invariant (R7): `rows_read = rows_written + rows_rejected + rows_collapsed` (check constraint).
`rows_read` = rows in the input files (core rows for marts); `rows_rejected` = every row on
`audit_failed` (a parse failure fails the day before any count is recorded, R19); `rows_collapsed` = rows merged away by dedup or aggregation (quake duplicates, 240 -> 10 for the
weather mart); `rows_written` = rows submitted to publish (for MERGE this includes revisions that turn into no-ops).

## Failure table

| Failure | Detection | Blast radius | Recovery |
|---|---|---|---|
| Duplicate run of one `ds` | same input digest in `ops.partition_hash` | none: delete + insert / newer-wins | nothing; hash identical |
| Crash in `land` before or after rename | no registered file / file without row | none | next `land` registers or refetches |
| Crash in `load` (any step) | task failed | none: publish is one transaction; lock dies with the connection | retry; stage is rebuilt for `ds` |
| Crash after publish commit, before task success | Airflow retry | none | retry republishes; same hash |
| API error, 429 or timeout | HTTP status | that `ds` only | `land` retries with backoff; nothing written |
| Empty or partial weather day | `completeness` audit | that `ds` stays on last published version | alert; refetch after the source fills in |
| Bad raw file: corrupt, unreadable or misnamed | `RawIntegrityError` in the `land` task (`adopt`, before load): the task fails, only the Airflow `task_failed:land` alert fires, no `ops.run_log` row | that `ds`, on every rerun, because raw is append-only and `adopt` re-reads every file of the day (T4) | delete its `raw.landed_file` row and the file, then `--refetch` (recovery not drilled) |
| File missing while its ledger row stays (D1 case A) | `RawIntegrityError` on read in `load`: failed `ops.run_log` row, `run_failed` alert | that `ds`, on every rerun (quakes read every file of the day, weather only the newest) (D1) | as above: delete its `raw.landed_file` row, then `--refetch` (recovery not drilled). The failed row has zero counts and no digest |
| Audit failure | `ops.alert` names table and check | that `ds` held; marts wait | fix, rerun the `ds`; planner enqueues marts |
| Revised quake event | newer `updated_ms` | event's old and new origin day, their mart days | MERGE updates; touched days rehashed; marts rerun |
| Older revision replayed | `(updated_ms, row_sha256)` not greater | none | MERGE no-op |
| Two quake loads around midnight | global quake lock | none | second waits, then MERGEs |
| Backfill killed mid-range | dag runs left failed or queued | unfinished days only | `backfill create --reprocess-behavior failed` |
| Backfill and scheduled run on one `ds` | advisory lock | none | second writer waits, then rewrites identically |
| Mart before its inputs, or inputs restated during mart | readiness check; mart holds input locks | none | task fails and retries |

RPO 0 for any landed day (replay rebuilds every layer from raw). RTO for the whole range: one replay backfill.

## SLOs

| Metric | Target | Evidence |
|---|---|---|
| Rerun determinism, 1 backfill + 3 reruns + 1 replay of 2024-01-01..03-31 | 91 of 91 days hashed in every pass, one hash per day; `rerun_hash_mismatch = 0` | M3.1 |
| Completeness of `core.weather_hourly` | 91 of 91 days at 240 rows (21,840 rows) | M3.1 query |
| Oracle agreement (Neon, straight from the API) | 0 differing values | M3.2 |
| Partitions published without passing audit | 0 | drill test M2.3 |
| Full 91-day weather backfill wall time (laptop) | < 30 min | inferred, measured in M3.1 |
| Weather freshness | not an SLO: archive lag about 5 days (unverified); a not-ready day fails `not_null` and retries | - |

## Scale math

Estimates unless marked; M1.1 replaces them with measured file sizes.

| Item | Arithmetic | 1x (91 days) | 3 years | 10x (100 cities) |
|---|---|---|---|---|
| Weather rows | 10 cities x 24 h = 240/day (probed) | 21,840 | 262,800 | 2.6M (3 yr) |
| Weather table | ~100 B/row incl. tuple header | ~2 MB | ~26 MB | ~260 MB |
| Weather raw | ~15 KB JSON/day for 10 cities, ~4x gzip | ~0.35 MB | ~4 MB | ~40 MB |
| Weather API calls | 1 multi-location call/day (lead verified the array) | 91 | - | 91 |
| Quake rows | ~100 events/day (probed) | ~9,100 | ~110k | same (global feed) |
| Quake raw | ~1.2 KB/feature, ~6x gzip | ~1.8 MB | ~22 MB | same |
| Marts | 10 + 1 rows/day | ~1,000 | ~12k | ~110k |
| Reruns and replay | `land` finds the file: 0 API calls | 0 | - | 0 |

At 1x every table fits in shared buffers; one publish moves 240 rows (well under a second, inferred). Spark JVM
start (~10-20 s, inferred) dominates `daily_marts`: 91 days / 2 parallel x ~20 s is about 15 min. Cost: $0
(local Docker, keyless free APIs; Open-Meteo's non-commercial limit is 10,000 calls/day, cited, unverified here).

## What we did not build

- **All-or-nothing publish of a whole backfill** (Iceberg branch fast-forward in the spec). Agreed scope (R15):
  atomicity is per day, so mid-backfill a reader can see some days restated and others not. PLAN.md precedes the
  spec. Lifts when a consumer reads a range and must not see mixed logic.
- **Persisted plan store with content hash.** Airflow's backfill and dag-run records plus `ops` are the plan
  state; the edge map is 2 lines. Lifts at a third downstream DAG or a non-identity mapping.
- **Interval mappers for rollups and rolling windows.** No such table exists. Lifts with the first monthly mart.
- **Watermarks and automatic restatement of late data.** Weather days are closed when the audit passes; quake
  revisions after the day are picked up only by an explicit refetch backfill.
- **Automatic lookback for quake revisions and the ERA5 lag.** The project replays a fixed Q1 2024 window with the
  DAGs paused (`00-audit-plan.md`). Option if live daily runs are wanted: one `land(ds-7, refetch=True)` plus load
  per run (plan figure, not built or measured).
- **A city added later.** `core.city` changes only by a migration, and weather days already loaded need a
  full-range `--refetch` (`00-audit-plan.md`, T7).
- **A result-cap fallback for USGS.** The 20000 cap is an HTTP 400, not a truncation: a live year-wide query got
  `25076 matching events exceeds search limit of 20000` and the task fails loudly; daily windows hold 40-176
  events (`audit.json`, usgs-20000-cap-is-loud-not-silent).
- **Partition leases table, Airflow pools, priority weights.** Advisory locks and `max_active_runs` cover a
  single-laptop deployment with no production load to protect.
- **Postgres table partitioning, batched 30-day Spark jobs, SCD2 for quakes, roles per
  layer, OpenLineage.** Each costs code for a load this size does not need.

Ruling R16 (lead, after revision): a quake partition depends on every landed quake file (global lock, rehash of
touched days), so `quake_event` rows in `ops.partition_hash` record `input_sha256` = sha256 of the sorted shas of
ALL landed USGS files. A replay of the same file set then never logs a mismatch; a real revision changes the input.


Ruling R17 (lead, superseding the digest part of R16 and the quake digest in the load table, R5): the quake input digest covers the files actually applied to
core, not every landed file. Each quake publish records its merged files in `ops.applied_file` (migration 002) and
the digest is sha256 over the sorted shas there. Newer-wins MERGE is commutative and idempotent, so core depends
only on that set, and loading an older day first no longer logs a hash under a digest that names unapplied files.
A replay from an empty core must truncate `ops.applied_file` too (runbook). Commit `464e3c1`.

Ruling R18 (lead): a weather day landed while ERA5 still had nulls is recovered by an explicit refetch
(`land_weather(..., refetch=True)`, DAG param `refetch`, `backfill.py --refetch`). Raw stays append-only and
content-addressed: every version is kept. Open-Meteo bytes differ on every call, and only in `generationtime_ms` (10 of 10 paths
between two calls 3 s apart, hourly values equal; D3b), so every weather refetch lands a new file: core and the
partition hash are unchanged and `input_sha256` changes (tests
`test_weather_refetch_differing_only_in_generationtime_keeps_the_partition_hash`, commit `90a7fe1`). USGS
`metadata.generated` was identical across two calls 3 s apart (D3a), so a quake refetch of an unchanged day is
byte-identical there. Load reads the most recently landed weather file of the day
(`landed_at desc`, `sha256 collate "C" desc` as tie-break) and its sha256 stays the input digest, so a replay of
the same raw set publishes the same hash, and a refetch that returns identical bytes lands nothing new (weather: only if the envelope matched).
`landed_at` is set once at landing and only orders versions; it never filters data. Limit: if `raw.landed_file`
is lost and rebuilt by `adopt` from disk, `landed_at` follows file-name order, so a day with two weather files
then picks by name, not by landing order. Lifts with a landing sequence kept on disk, not only in the table.

Ruling R19 (lead; reverses "cast failures counted as rejected"; commit `0fb4d04`): any quake feature that fails
parsing fails the day through the existing failure path (run_failed alert, failed run_log row, core held). The
rejected id is logged. Reason: the user's rule "we should not avoid data"; live cost is nil (0 rejects in 185
published quake runs). Drill D5: core unchanged, one `run_failed` alert, failed row (`D2-D5-fault-injection.md`).

Ruling R20 (lead; reverses "USGS deletions not applied"; commit `c723bea`, migration `003_quake_deleted.sql`):
fetch with `includedeleted=true`; a deleted event is expected to arrive as a newer revision with status "deleted" (unverified live: T8 saw no stored event revised that way; tested with a synthetic revision), newer-wins
MERGE applies it, and marts and checks count only non-deleted events. Built after the live check. D7b: a Q1 2024
refetch added 38 tombstones on 28 days (none of them in core before, 12 with magnitude 4 or more), core +38 rows,
`mart.quake_daily` byte-identical (`D7b-airflow-refetch.md`).

Ruling R21 (lead; commit `90a7fe1` for the test): raw keeps the exact API bytes, no canonicalisation. Determinism
is proven on core rows and partition hashes; the APIs differ per call only in `generationtime_ms` (Open-Meteo)
and, per the ruling, `metadata.generated`; D3 showed the latter identical across two calls 3 s apart.

Ruling R22 (lead; commit `d6c3668`): a replay run lands from disk only (adopt) and fails if a raw file is missing;
it never fetches. A missing file fails closed in both ledger states (D1): file gone with its ledger row kept gives
`RawIntegrityError ... unreadable` from the load; no ledger row gives the R22 error from `land`.

Ruling R23 (lead, 2026-12-12, after the M5 ponytail-review, finding F1): a quake body with any feature that fails
parsing is refused at land (nothing lands; the Airflow retry or a later refetch fetches again), because R19 plus
append-only raw otherwise sticks the day forever: a refetched good body lands beside the bad one and stage still
reads both. The R19 guard in `QuakeJob.stage` stays for files already on disk. Cost, accepted: a fresh bad body fails
the `land` task with the Airflow `task_failed` alert and the rejected count in the task log, and leaves no `failed`
`run_log` row.
