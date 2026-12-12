# M3.1b smoke: fixed backfill.py (9cb774d) on a real 3-day rerun

Lead run, 2026-12-12. Expected (written before the run): weather_hourly 3 success, daily_marts rebuilt for the same 3 days (downstream always reprocess completed), every snapshot hash unchanged, rerun_hash_mismatch 0.

Command: snapshot.sql; `uv run python scripts/backfill.py --dag weather_hourly --from 2024-02-10 --to 2024-02-12 --reprocess completed`; snapshot.sql; mismatch query; pause all three DAGs.

```
== before
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

== backfill
weather_hourly 2024-02-10..2024-02-12: 3 success, 0 failed []
daily_marts 2024-02-10..2024-02-12: 3 success, 0 failed []

real	1m43.627s
user	0m1.683s
sys	0m0.920s
backfill exit=0
== after
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

mismatch|0
paused
```

Result: as expected. Exit 0, 1m44s, hashes identical, mismatch 0.
