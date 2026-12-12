# Demo transcript (real run)

Command: `bash scripts/demo.sh`, stack up, 2026-12-12. Output verbatim below; the first line names the git revision. Expected exit 0. The first run of the script is not kept: it printed an unclear pause line, and the script was changed to list `is_paused` per DAG.

```text
rev 5762063 2026-12-12T01:22:22Z
== 1. before
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

-- rerun_hash_mismatch
0
-- core.weather_hourly passes and distinct hashes, 2024-02-10..2024-02-12
     ds     | passes | distinct_hashes
------------+--------+-----------------
 2024-02-10 |      9 |               1
 2024-02-11 |      8 |               1
 2024-02-12 |      8 |               1
(3 rows)

-- raw.landed_file rows
186
== 2. rerun: uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-10 --to 2024-02-12 --reprocess completed
weather_hourly 2024-02-10..2024-02-12: 3 success, 0 failed []
daily_marts 2024-02-10..2024-02-12: 3 success, 0 failed []
== 3. after rerun
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

-- rerun_hash_mismatch
0
-- core.weather_hourly passes and distinct hashes, 2024-02-10..2024-02-12
     ds     | passes | distinct_hashes
------------+--------+-----------------
 2024-02-10 |     10 |               1
 2024-02-11 |      9 |               1
 2024-02-12 |      9 |               1
(3 rows)

-- raw.landed_file rows
186
== 4. replay: uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-10 --to 2024-02-12 --replay --reprocess completed
weather_hourly 2024-02-10..2024-02-12: 3 success, 0 failed []
daily_marts 2024-02-10..2024-02-12: 3 success, 0 failed []
== 5. after replay
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

-- rerun_hash_mismatch
0
-- core.weather_hourly passes and distinct hashes, 2024-02-10..2024-02-12
     ds     | passes | distinct_hashes
------------+--------+-----------------
 2024-02-10 |     11 |               1
 2024-02-11 |     10 |               1
 2024-02-12 |     10 |               1
(3 rows)

-- raw.landed_file rows
186
-- land task state of the replay runs (airflow metadata): expect skipped
               run_id                | try_number |  state
-------------------------------------+------------+---------
 backfill__2024-02-11T00:00:00+00:00 |         11 | skipped
 backfill__2024-02-12T00:00:00+00:00 |         10 | skipped
 backfill__2024-02-13T00:00:00+00:00 |         10 | skipped
(3 rows)

== 6. pause all DAGs
daily_marts is_paused=True
quake_events is_paused=True
weather_hourly is_paused=True

real	3m37.187s
user	0m5.735s
sys	0m3.020s
demo exit=0
```
