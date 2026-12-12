
Revision: main at 44ae1fa (nothing under src/, dags/, tests/, docs/ other than this file, README.md edited). Scratch root `$S` = `/tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/m5/d7b`. `psql` below = `docker compose exec -T postgres psql -U warehouse -d warehouse`. `scripts/backfill.py` runs on the host with `WAREHOUSE_DSN` unset, so its upstream gate reads through `docker compose exec postgres psql` (no secret is used or printed). Raw outputs are copied from `$S/`.

**Containment and readers.** The warehouse is a local dev database; the only readers of `core.quake_event` and `mart.quake_daily` are the DAGs themselves and these queries (`docker-compose.yml` has no BI, reverse-ETL or partner push service). Severity: low, because the least reversible sink is raw, which is append-only (R21) and keeps every old file. No publish pin exists; the DAGs were paused before the drill (`airflow dags list`: `is_paused True` x3) and `backfill.py` unpauses each one only for its own step. Evidence copy before the first rewrite: `pg_dump -Fc -n core -n mart -n ops -n raw` to `$S/evidence_copy_before.dump` (921859 bytes), plus `core_quake_before.csv` (6418 rows), `mart_quake_before.csv`, `landed_before.csv` (186 rows) and `d7b_before.csv`. Window pinned as dates: 2024-01-01..2024-03-31 for quake, 2024-01-15..2024-01-17 for weather.

**Drill commands, one heavy job at a time, in this order:** before captures, quake refetch, weather refetch, after captures, replay 2024-01-01..07, post-replay captures, pause.

**Command form (unexpected, needs `--reprocess completed`).** The literal command from the brief uses the default `--reprocess none`, and every Q1 day already has a completed backfill run, so Airflow would attempt nothing (same finding as D7a). Dry run of exactly what `backfill.py` issues:
```
airflow backfill create --dag-id quake_events --from-date 2024-01-01 --to-date 2024-03-31 --reprocess-behavior none      --max-active-runs 2 --dag-run-conf '{"refetch": true}' --dry-run   -> 0 run rows listed
airflow backfill create --dag-id quake_events --from-date 2024-01-01 --to-date 2024-03-31 --reprocess-behavior completed --max-active-runs 2 --dag-run-conf '{"refetch": true}' --dry-run   -> 91 run rows listed
```
(`grep -c "^| 2024"` on the saved dry-run output: `dry_none.txt:0`, `dry_completed.txt:91`.) So both refetch drills ran with `--reprocess completed`, which applies to the root DAG only (downstream is always `completed`). `--max-active-runs` stayed at the default (2).

## 1. Before (read-only)
```
psql < docs/evidence/M3.1/snapshot.sql > before_snapshot.txt
psql < docs/evidence/M3.1/checks.sql   > before_checks.txt
psql < $S/counts.sql                   > before_counts.txt
psql -c "\copy (<$S/capture.sql>) to stdout csv header" > d7b_before.csv   (924 data rows)
find data/raw -type f | sort | xargs sha256sum | sha256sum
```
`$S/capture.sql` returns, per day of Q1: `core.quake_event` count by status, `mart.quake_daily` events / reviewed_events / max_magnitude, the four per-day partition hashes (`ops.*_hash`), and the row counts behind the core hashes.

Snapshot (Q1):
```
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

```
Checks:
```
 rerun_hash_mismatch 
---------------------
                   0
(1 row)

     table_name      | days | min_passes | max_passes | days_one_hash 
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          2 |          4 |            91
 core.weather_hourly |   91 |          5 |         11 |            91
 mart.quake_daily    |   91 |          5 |         11 |            91
 mart.weather_daily  |   91 |          5 |         11 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          495 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          190 |   91 |               0
 weather_hourly | published |          488 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

```
Counts (core.quake_event "all ds" also holds 90 rows of 2026-12-10/11 outside Q1 (ds 2026-12-10: 41, 2026-12-11: 49); the raw tree has 186 files):
```
           what            |  n   
---------------------------+------
 raw.landed_file           |  186
 raw usgs                  |   93
 raw open_meteo            |   93
 core.quake_event (all ds) | 6418
 core.quake_event deleted  |    0
 ops.run_log               | 1186
 ops.partition_hash        | 1670
(7 rows)

4da7f17140c641184431cfd2c283f54627a04c27334169b43ef5b93851c23406  -
```

## 2. Quake refetch, whole Q1, downstream marts included
```
time uv run python scripts/backfill.py --dag quake_events --from 2024-01-01 --to 2024-03-31 --refetch --reprocess completed
```
```
quake_events 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []

real	18m9.347s
user	0m10.865s
sys	0m5.922s
exit=0
```

## 3. Weather refetch, 2024-01-15..2024-01-17
```
time uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-15 --to 2024-01-17 --refetch --reprocess completed
```
```
weather_hourly 2024-01-15..2024-01-17: 3 success, 0 failed []
daily_marts 2024-01-15..2024-01-17: 3 success, 0 failed []

real	1m35.710s
user	0m2.043s
sys	0m1.108s
exit=0
```

## 4. After (same captures)
Snapshot (Q1):
```
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6366 | 301480e818761cea761beb5b2c1c16ef7016c9bf67ac6e26280043f483d02cfb
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

```
Checks:
```
 rerun_hash_mismatch 
---------------------
                   0
(1 row)

     table_name      | days | min_passes | max_passes | days_one_hash 
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          3 |          5 |            63
 core.weather_hourly |   91 |          5 |         11 |            91
 mart.quake_daily    |   91 |          6 |         12 |            91
 mart.weather_daily  |   91 |          6 |         12 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          589 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          281 |   91 |               0
 weather_hourly | published |          491 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

```
Counts:
```
           what            |  n   
---------------------------+------
 raw.landed_file           |  280
 raw usgs                  |  184
 raw open_meteo            |   96
 core.quake_event (all ds) | 6456
 core.quake_event deleted  |   38
 ops.run_log               | 1374
 ops.partition_hash        | 1952
(7 rows)

```

## 5. Diff before -> after
Commands (all read the saved files, nothing retyped):
```
diff $S/d7b_before.csv $S/d7b_after.csv > d7b.diff
diff $S/mart_quake_before.csv $S/mart_quake_after.csv          # whole mart.quake_daily table
python3 -I $S/diff.py $S                                         # event-level diff of core_quake_before.csv vs core_quake_after.csv
python3 -I $S/rawdiff.py $S data/raw                             # old vs new raw file, per day, from the files themselves
python3 -I $S/perday.py $S                                       # per-day table below
```
Line-level result of `d7b.diff` (`<` removed from before, `>` added in after), grouped by csv kind and key:
```
lines only in before: 56, only in after: 84
     28 > hash,core.quake_event
     28 > hash_rows,core.quake_event
     28 > status_count,deleted

mart.quake_daily full-table diff:
(no output: identical, 91 rows)

weather + mart.quake_daily lines of d7b_before.csv vs d7b_after.csv (hash, hash_rows, mart_quake_daily):
(no output: identical)
```
Event-level diff of `core.quake_event` (`diff.py`, first lines; the 28-day list is the table below):
```
before 6418 after 6456
disappeared []
new event_ids 38 Counter({'deleted': 38})
existing rows changed 0
fields {}
updated_ms decreased []
days touched 28
2024-01-02 {'new_deleted': 1}
```
Per-day diff of the 28 changed days (rows, before, after, delta; hashes truncated to 12 hex, full values are in the two csv files):
```
ds         | core rows before | after | delta | deleted after | core hash before | core hash after | mart events | mart hash same
2024-01-02 | 66 | 67 | +1 | 1 | a7e4abd710f3 | c94343690e33 | 66 | True
2024-01-04 | 77 | 78 | +1 | 1 | 762df53ebb87 | 11e2ea70992c | 77 | True
2024-01-09 | 57 | 59 | +2 | 2 | 14e8d340b98a | cf4a89bfff7e | 57 | True
2024-01-10 | 40 | 41 | +1 | 1 | 9906361d17eb | af32bc4310c8 | 40 | True
2024-01-13 | 60 | 61 | +1 | 1 | 9723a6f70953 | 59fc83b082ad | 60 | True
2024-01-14 | 55 | 56 | +1 | 1 | 02eae1ed75a3 | 603992ddc9f2 | 55 | True
2024-01-17 | 57 | 58 | +1 | 1 | 474d3bdfe242 | 13082cf3dc8a | 57 | True
2024-01-20 | 73 | 77 | +4 | 4 | 60eca0ea45eb | f8c712a4ed0c | 73 | True
2024-01-22 | 105 | 106 | +1 | 1 | f70e8211b68d | 0a11939d28f4 | 105 | True
2024-01-24 | 105 | 107 | +2 | 2 | bb5f19877279 | 82cc9dfd822e | 105 | True
2024-01-28 | 73 | 75 | +2 | 2 | 6baff0bc7fbe | baf4f9dd735a | 73 | True
2024-01-29 | 98 | 101 | +3 | 3 | 939e7993ac4f | 213d4008af71 | 98 | True
2024-01-30 | 83 | 84 | +1 | 1 | fe282671b64e | 68095de9a28c | 83 | True
2024-02-01 | 176 | 177 | +1 | 1 | 04729c400086 | b91c58624bd1 | 176 | True
2024-02-04 | 65 | 66 | +1 | 1 | fdce55ca3f0a | d5235ce329b5 | 65 | True
2024-02-09 | 94 | 95 | +1 | 1 | ebcdcb6cd8e1 | 66209452a8d4 | 94 | True
2024-02-11 | 66 | 67 | +1 | 1 | aa0fe0781932 | ad310662149e | 66 | True
2024-02-12 | 117 | 118 | +1 | 1 | 85e4ed286479 | 19ba0f80db66 | 117 | True
2024-02-15 | 62 | 63 | +1 | 1 | 47ef4b617f28 | 0578e1badac5 | 62 | True
2024-02-19 | 74 | 76 | +2 | 2 | 95b0decadca6 | 547bcd67d2a0 | 74 | True
2024-02-23 | 71 | 73 | +2 | 2 | ae7051c06473 | 702b2fdaabcd | 71 | True
2024-03-05 | 62 | 63 | +1 | 1 | ee9e4c64c04a | 80490927f7d8 | 62 | True
2024-03-07 | 64 | 65 | +1 | 1 | 534e5c21fbab | 9b4243b51af7 | 64 | True
2024-03-10 | 54 | 55 | +1 | 1 | 3960c33aca02 | c5d9afd0607c | 54 | True
2024-03-17 | 65 | 66 | +1 | 1 | ac9fabb16ee4 | 112ac1e12662 | 65 | True
2024-03-18 | 48 | 49 | +1 | 1 | efc860e3e96e | 921a098d0eee | 48 | True
2024-03-25 | 55 | 56 | +1 | 1 | 911363107d5b | d4fd302bf413 | 55 | True
2024-03-30 | 95 | 96 | +1 | 1 | 80df4357a2f5 | 625d110c2e51 | 95 | True
28 changed days: 2117 -> 2155 rows (+38)
days with unchanged core hash: 63
```
Raw files, old vs new, from the files (`rawdiff.py`: the last landed old file of each day against the new one):
```
{'days': 91, 'old_feats': 6328, 'new_feats': 6366, 'deleted_in_new_file': 38, 'added_ids': 38, 'gone_ids': 0, 'props_changed_ids': 0, 'added_not_deleted': 0, 'deleted_in_core_before': 0, 'deleted_not_in_old_file': 38}
```
New raw files (`diff landed_before.csv landed_after.csv`, `<` lines: 0; `>` lines by source):
```
      3 > open_meteo
     91 > usgs
> open_meteo,2024-01-15,94c2e8299fada7fa086c9f16708d7c6f1dddb306c8ce3a4a29174a68b09b276b,2026-12-12 04:37:12.17098+00
> open_meteo,2024-01-16,7e822ba1a6cac8007577c93638b7dd28f2e80ceace8af9a249331013fd5e57b1,2026-12-12 04:37:12.167685+00
> open_meteo,2024-01-17,d773ddc80dd1b857ef93de71d94ee895a8f1fc648997f07ac4a5650ec2b71f4b,2026-12-12 04:37:15.182741+00
```

## 6. Every changed day explained from the data
```
psql < $S/reconcile.sql
```
```
 mart_days_not_equal_to_core 
-----------------------------
                           0
(1 row)

 mart_days_missing_or_extra 
----------------------------
                          0
(1 row)

 alerts_since_drill_start 
--------------------------
                        0
(1 row)

 q1_run_log_not_published_new 
------------------------------
                            3
(1 row)

```
Reading: the first query recomputes `events`, `reviewed_events` and `max_magnitude` from core with deleted events excluded, for every mart day (all ds in the table, 0 mismatches). `quake_events` still has the same 3 `failed` run_log rows on one day as before the drill (see section 4, unchanged: 3 and 1 day), none new. `ops.alert` has 0 rows raised since the drill began (16 older rows from the live schedule, all before 04:17).

**Newly marked 'deleted'** (an existing core event whose newer revision is `deleted`): 0. `diff.py`: `existing rows changed 0`, `fields {}`.

**Deleted events inserted that were never in core: 38**, on 28 days, every one of them. They are absent from the old raw file of the day (`deleted_not_in_old_file` 38 of 38, `deleted_in_core_before` 0 of 38), present as `status: "deleted"` features in the new raw file, and none was in core before. Cause: the first load fetched without `includedeleted` (migration 003 and R20 came after it), so USGS never returned them; they are tombstones for events that existed in the catalog and were removed later. Profile of the 38 and 3 examples (real rows, `core.quake_event`):
```
 before_2024 | in_q1 | after_q1 |       min_updated       |       max_updated       | mag4plus | null_magtype 
-------------+-------+----------+-------------------------+-------------------------+----------+--------------
           0 |    28 |       10 | 2024-01-14 19:19:47.346 | 2025-02-03 23:45:01.118 |       12 |           38
(1 row)

  event_id   |      origin_ts_utc      |  updated_ms   |       updated_utc       | magnitude | status  
-------------+-------------------------+---------------+-------------------------+-----------+---------
 ak024f8k0nn | 2024-01-09 21:36:28.546 | 1706745689400 | 2024-02-01 00:01:29.4   |     2.600 | deleted
 tx2024aczk  | 2024-01-02 15:04:30.054 | 1709069141249 | 2024-02-27 21:25:41.249 |     2.600 | deleted
 us6000m49l  | 2024-01-09 14:32:43.955 | 1708112939040 | 2024-02-16 19:48:59.04  |     4.100 | deleted
(3 rows)

```
`updated_ms` of the deleted rows runs from 2024-01-14 to 2025-02-03 (28 inside Q1, 10 after it), i.e. they were deleted at USGS after their day was first published; 12 of the 38 have magnitude 4 or more; `mag_type` is null on all 38 (allowed only for `deleted` by migration 003).

**Revisions** (same event_id, larger `updated_ms`, fields changed): 0. `props_changed_ids 0` in the raw comparison and `existing rows changed 0` in core: for all 6328 features in the old files, every property of every event is identical in the new file. No `updated_ms` decreased.

**New events** (not deleted): 0. `added_not_deleted 0`: the only ids that appear in a new file and not in the old one are the 38 deleted ones. No id disappeared (`gone_ids 0`).

**Why the mart did not move.** `mart.quake_daily` counts only non-deleted events, and the 38 rows are all deleted, so its 91 rows are byte-identical (empty diff) and its snapshot hash is the same (`d2b232d5...`). The marts were still rebuilt for all 91 days by the downstream step (`daily_marts 91 success`), which wrote one more `ops.partition_hash` pass per day (mart.quake_daily min_passes 5 -> 6) with the same hash, so `days_one_hash` stays 91 for the marts. `core.quake_event` shows `days_one_hash` 63: the 28 changed days now have a second hash, each under a new `input_sha256` (the digest over applied files grows by the new file, R17), which is why `rerun_hash_mismatch` (grouped by table, ds and input_sha256) stays 0.

**Weather, 3 days.** 3 new `open_meteo` raw files (one per day, the API answered with different bytes), `core.weather_hourly` and `mart.weather_daily` hashes for all 91 days unchanged (snapshot hashes `d747c0ff...` and `806f8bfd...` equal before and after; the per-day lines are in the empty diff above). The new files differ from the stored ones only in `generationtime_ms`; `hourly` is equal for all 10 locations of each day:
```
2024-01-15 2 files; elements 10 10 differing keys: ['generationtime_ms'] hourly equal: True
2024-01-16 2 files; elements 10 10 differing keys: ['generationtime_ms'] hourly equal: True
2024-01-17 2 files; elements 10 10 differing keys: ['generationtime_ms'] hourly equal: True
```

## 7. Replay 2024-01-01..2024-01-07 after the change
```
time uv run python scripts/backfill.py --dag quake_events --from 2024-01-01 --to 2024-01-07 --replay --reprocess completed
```
(`--reprocess completed` for the same reason as in D7a: with the default, all 7 days are completed runs and nothing would be attempted.)
```
quake_events 2024-01-01..2024-01-07: 7 success, 0 failed []
daily_marts 2024-01-01..2024-01-07: 7 success, 0 failed []

real	1m57.550s
user	0m2.216s
sys	0m1.199s
exit=0
```
Compare with the post-refetch state, the whole of Q1 and not only the 7 replayed days (the replay touches 2024-01-02 and 2024-01-04, which carry deleted events):
```
diff $S/d7b_after.csv $S/d7b_replay.csv && echo "ALL Q1 CAPTURE IDENTICAL post-refetch vs post-replay"
diff $S/after_snapshot.txt $S/replay_snapshot.txt && echo SNAPSHOT_IDENTICAL
ALL Q1 CAPTURE IDENTICAL post-refetch vs post-replay
SNAPSHOT_IDENTICAL
```
Post-replay counts, checks (`replay_counts.txt`, `replay_checks.txt`):
```
           what            |  n   
---------------------------+------
 raw.landed_file           |  280
 raw usgs                  |  184
 raw open_meteo            |   96
 core.quake_event (all ds) | 6456
 core.quake_event deleted  |   38
 ops.run_log               | 1388
 ops.partition_hash        | 1973
(7 rows)

 rerun_hash_mismatch 
---------------------
                   0
(1 row)

     table_name      | days | min_passes | max_passes | days_one_hash 
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          3 |          5 |            63
 core.weather_hourly |   91 |          5 |         11 |            91
 mart.quake_daily    |   91 |          6 |         12 |            91
 mart.weather_daily  |   91 |          6 |         12 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          596 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          288 |   91 |               0
 weather_hourly | published |          491 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

```
Raw tree after the replay: `find data/raw -type f | wc -l` = 280; `raw.landed_file` = 280 before and after the replay (no fetch, R22). The `land` task of the replayed run (`airflow tasks states-for-dag-run quake_events backfill__2024-01-03T00:00:00+00:00`) is `success` in 0.2 s (adopts the file on disk), not `skipped` as the D7a expectation wrote; no new raw row came of it:
```
quake_events | 2024-01-02T00:00:00+00:00 | land    | success | 2026-12-12T04:39:51.954014+00:00 | 2026-12-12T04:39:52.157960+00:00
quake_events | 2024-01-02T00:00:00+00:00 | load    | success | 2026-12-12T04:39:53.162319+00:00 | 2026-12-12T04:39:53.451094+00:00
                                                                                                                                  
```
The replay added `ops.run_log` and `ops.partition_hash` rows only (1374 -> 1388 and 1952 -> 1973, from the two counts files), each with a hash equal to the earlier one for the same input.

## 8. Pause and live runs
```
airflow dags pause quake_events / weather_hourly / daily_marts
airflow dags list                                    -> is_paused True x3
airflow dags list-runs <dag> --no-backfill           (non-backfill runs, all three DAGs)
```
```
== quake_events non-backfill runs
dag_id       | run_id                               | state   | run_after                 | logical_date              | start_date                       | end_date                        
=============+======================================+=========+===========================+===========================+==================================+=================================
quake_events | scheduled__2026-12-12T00:00:00+00:00 | success | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.601042+00:00 | 2026-12-12T00:00:19.346578+00:00
quake_events | scheduled__2026-12-11T00:00:00+00:00 | success | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:10:16.522516+00:00 | 2026-12-11T23:10:24.626628+00:00
                                                                                                                                                                                           
== weather_hourly non-backfill runs
dag_id         | run_id                               | state  | run_after                 | logical_date              | start_date                       | end_date                        
===============+======================================+========+===========================+===========================+==================================+=================================
weather_hourly | scheduled__2026-12-12T00:00:00+00:00 | failed | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.605074+00:00 | 2026-12-12T00:00:19.360946+00:00
weather_hourly | scheduled__2026-12-11T00:00:00+00:00 | failed | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:11:49.931020+00:00 | 2026-12-11T23:11:52.452629+00:00
                                                                                                                                                                                            
== daily_marts non-backfill runs
dag_id      | run_id                               | state  | run_after                 | logical_date              | start_date                       | end_date                        
============+======================================+========+===========================+===========================+==================================+=================================
daily_marts | scheduled__2026-12-12T00:00:00+00:00 | failed | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.608552+00:00 | 2026-12-12T00:02:49.608962+00:00
daily_marts | scheduled__2026-12-11T00:00:00+00:00 | failed | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:14:31.698958+00:00 | 2026-12-11T23:17:00.999008+00:00
                                                                                                                                                                                         
```
All three DAGs end paused. Live (`scheduled__`) runs that exist: 6, listed above; every one started before this drill (the latest at 2026-12-12T00:00, the drill began at 04:17 UTC), so this drill's unpausing created no new live run (`ops.alert` since 04:17: 0 rows). The 4 failed ones are the known L-008 pattern (live weather/marts on ERA5's 5-day lag).

## Verdict against the expected result
| # | Expected | Observed | |
|---|---|---|---|
| 1 | weather hashes of the 3 days unchanged, 3 new raw files | 3 new `open_meteo` files, all 91 days' weather core and mart hashes equal, differing key `generationtime_ms` only | PASS |
| 2 | quake core changes only by deletions, revisions, new events | 91 new `usgs` files; core +38 rows, all `deleted`, none previously in core; 0 revisions, 0 existing events newly deleted, 0 new live events, 0 ids gone, 0 `updated_ms` decreases | PASS |
| 3 | `mart.quake_daily` changes only where a counted event changed | no counted event changed, so 0 of 91 days changed (full-table diff empty, snapshot hash equal); recompute from core: 0 mismatches | PASS |
| 4 | `rerun_hash_mismatch` 0, `equation_broken` 0, 91 days published each | 0, 0 on all 4 rows, 91/91/91; `ops.alert` 0 new rows; reconcile 0 | PASS |
| 4b | (my own prediction) `days_one_hash` may drop on changed days | core.quake_event 63 of 91 (28 changed days carry a second hash under a new `input_sha256`); other tables 91 | as predicted |
| 5 | step output `91 success, 0 failed` / `3 success, 0 failed` | exactly that, exit 0 each | PASS |
| 6 | replay of 2024-01-01..07 equals post-refetch hashes | whole-Q1 capture and snapshot identical, no new raw file | PASS |
| 7 | all DAGs paused, live runs recorded | paused x3, 6 pre-existing live runs listed, 0 created by this drill | PASS |

Overall: PASS. No bug found.

## Anything unexpected
1. The literal command (default `--reprocess none`) is a no-op on a fully backfilled range (0 runs); the drill ran with `--reprocess completed`. The runbook's refetch recipe says `--reprocess failed`, which would also be a no-op here. Worth one line in the runbook (not edited, out of scope).
2. The expected "revisions" and "new events" were 0: the only difference between the old and new answer for the whole quarter is 38 tombstones. Raw old vs new: all 91 new usgs files differ in bytes from the stored ones, but the shared 6328 features are property-identical (`props_changed_ids 0`). One comparison cannot separate API drift from the `includedeleted` parameter; it shows that, for this quarter, the live answer today adds 38 deleted events and changes nothing else.
3. The replay `land` task finishes `success` (adopt from disk), not `skipped`; the raw count shows no fetch.
4. `core.quake_event` hashes change on a day that only gained a deleted event, while the mart does not: the core partition hash includes tombstones, the mart counts live events only.

## Scratch files (local, not committed)
`$S/`: `evidence_copy_before.dump`, `d7b_before.csv`, `d7b_after.csv`, `d7b_replay.csv`, `core_quake_{before,after}.csv`, `mart_quake_{before,after}.csv`, `landed_{before,after}.csv`, `capture.sql`, `counts.sql`, `reconcile.sql`, `diff.py`, `rawdiff.py`, `perday.py`, all command outputs (`run_*.txt`, `*_snapshot.txt`, `*_checks.txt`, `*_counts.txt`, `dry_*.txt`, `live_runs.txt`).
