# Demo transcript (real run)

Command: `bash scripts/demo.sh`, stack up, 2026-12-12 (second capture, after M5; revision 19854aa). Output verbatim below; the first line names the git revision. Expected exit 0. It replaces the pre-M5 capture, where the replay's `land` tasks ended `skipped`. Its warehouse start state differs from that capture: `raw.landed_file` 280 instead of 186, and `core.quake_event` 6366 rows with a new hash (the M5 refetches); the weather and mart hashes are unchanged.

```text
rev 19854aa 2026-12-12T05:16:15Z
== 1. before
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6366 | 301480e818761cea761beb5b2c1c16ef7016c9bf67ac6e26280043f483d02cfb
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
280
== 2. rerun: uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-10 --to 2024-02-12 --reprocess completed
weather_hourly 2024-02-10..2024-02-12: 3 success, 0 failed []
daily_marts 2024-02-10..2024-02-12: 3 success, 0 failed []
== 3. after rerun
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6366 | 301480e818761cea761beb5b2c1c16ef7016c9bf67ac6e26280043f483d02cfb
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

-- rerun_hash_mismatch
0
-- core.weather_hourly passes and distinct hashes, 2024-02-10..2024-02-12
     ds     | passes | distinct_hashes 
------------+--------+-----------------
 2024-02-10 |     12 |               1
 2024-02-11 |     11 |               1
 2024-02-12 |     11 |               1
(3 rows)

-- raw.landed_file rows
280
== 4. replay: uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-10 --to 2024-02-12 --replay
weather_hourly 2024-02-10..2024-02-12: 3 success, 0 failed []
daily_marts 2024-02-10..2024-02-12: 3 success, 0 failed []
== 5. after replay
-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6366 | 301480e818761cea761beb5b2c1c16ef7016c9bf67ac6e26280043f483d02cfb
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

-- rerun_hash_mismatch
0
-- core.weather_hourly passes and distinct hashes, 2024-02-10..2024-02-12
     ds     | passes | distinct_hashes 
------------+--------+-----------------
 2024-02-10 |     13 |               1
 2024-02-11 |     12 |               1
 2024-02-12 |     12 |               1
(3 rows)

-- raw.landed_file rows
280
-- land task state of the replay runs (airflow metadata): expect success (adopted from disk, no API call)
               run_id                | try_number |  state  
-------------------------------------+------------+---------
 backfill__2024-02-11T00:00:00+00:00 |         13 | success
 backfill__2024-02-12T00:00:00+00:00 |         12 | success
 backfill__2024-02-13T00:00:00+00:00 |         12 | success
(3 rows)

== 6. pause all DAGs
daily_marts is_paused=True
quake_events is_paused=True
weather_hourly is_paused=True

real	3m37.043s
user	0m5.577s
sys	0m2.930s
demo exit=0
```
