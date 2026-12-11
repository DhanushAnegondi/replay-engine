# M3.1 step 2: backfill 2024-01-01..2024-03-31

## Expected (written before running)
- `quake_events` 91 runs success; core.quake_event > 0 rows on each of 91 days (design probe ~100/day, so ~9,100).
- `weather_hourly` 91 runs success; core.weather_hourly 91 days x 240 = 21,840 rows.
- `daily_marts` 91 runs success; mart.weather_daily 91 x 10 = 910 rows, mart.quake_daily 91 rows (one per day).
- ops.run_log: 0 rows break `rows_read = written + rejected + collapsed` (a table check, so 0 by construction);
  every dag has a `published` row on all 91 days. Marts per day: read = 240 + quake events of the day,
  written = 11.
- `rerun_hash_mismatch` = 0. 2024-01-15 now has 2 partition_hash rows per table (dags test + backfill), same hash.
- Raw files: 91 open_meteo + 91 usgs landed (one API call per day per source).

## Run 1: `uv run python scripts/backfill.py --dag quake_events --from 2024-01-01 --to 2024-03-31 --no-downstream`
Start 2026-12-11T23:10:12Z, exit 0, wall 1m28s.
```
quake_events 2024-01-01..2024-03-31: 91 success, 0 failed []
```

## Run 2: `uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --max-active-runs 2`
Start 2026-12-11T23:11:46Z, exit 0, wall 18m42s (weather + Spark marts; design SLO < 30 min for the weather backfill).
```
weather_hourly 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []
```

## Snapshot after backfill: `psql < docs/evidence/M3.1/snapshot.sql`, exit 0
```
     table_name      | days_with_rows | rows  |                          snapshot_hash
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
```

## Checks: `psql < docs/evidence/M3.1/checks.sql`, exit 0
```
 rerun_hash_mismatch
---------------------
                   0

     table_name      | days | min_passes | max_passes | days_one_hash
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          1 |          2 |            91
 core.weather_hourly |   91 |          1 |          2 |            91
 mart.quake_daily    |   91 |          1 |          2 |            91
 mart.weather_daily  |   91 |          1 |          2 |            91

     dag_id     |  status   | run_log_rows | days | equation_broken
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |           92 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |           92 |   91 |               0
 weather_hourly | published |           92 |   91 |               0

     dag_id     | days_published
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
```
92 published rows over 91 days = 91 backfill runs + the baseline dags-test row on 2024-01-15, whose hash matches
the backfill's (max_passes 2, one hash).

## Completeness and reconciliation, exit 0
```
 days_240 | days | rows                 -- core.weather_hourly
       91 |   91 | 21840
 min_quakes_per_day | max_quakes_per_day | days | events   -- core.quake_event
                 40 |                176 |   91 |   6328
 quake_mart_days | mart_events          -- mart.quake_daily: sum(events) equals core.quake_event rows
              91 |        6328
 marts_rows_bad                          -- marts run_log rows with written <> 11 or read <> 240 + quakes(ds)
              0
```
Quake volume came in below the design probe (~100/day): 6,328 over 91 days, about 70/day.

## Live schedule side effect (L-008), kept as evidence
`unpause` started the live run `scheduled__2026-12-11T00:00:00+00:00` for ds 2026-12-10:
```
 quake_events   | 2026-12-10 | try 1 | published    | read 41  | written 41
 weather_hourly | 2026-12-10 | try 1 | audit_failed | read 240 | written 0    alert stage.weather_hourly:not_null = 240
 daily_marts    | 2026-12-10 | try 1..3 | failed    | read 0   | written 0    RuntimeError: weather or quake partition not published yet
```
ERA5 has no values yet for that day; the not_null audit blocked the publish and marts refused to build. The
41 quake events and the 92nd raw file per source (`raw.landed_file` open_meteo 92, usgs 92; ds range 2024-01-01..2026-12-10)
are this live day, not Q1 data.
