# M3.1 step 3: idempotent reruns

## Expected (written before running)
- Three passes of `--reprocess completed` for weather_hourly (each with daily_marts), then one for quake_events
  with `--no-downstream` (marts already rerun three times over the same quake rows). Each pass exits 0, 91 success.
- After all passes: `rerun_hash_mismatch` = 0; per table x ds one distinct hash on 91 of 91 days.
  Passes per day: core.weather_hourly and mart.weather_daily / mart.quake_daily 1 + 3 = 4 (5 on 2024-01-15),
  core.quake_event 1 + 1 = 2 (3 on 2024-01-15).
- Snapshot after equals the step 2 snapshot byte for byte (the four snapshot_hash values unchanged):
  core.quake_event 94d94d91..., core.weather_hourly d747c0ff..., mart.quake_daily d2b232d5..., mart.weather_daily 806f8bfd....
- Reruns land nothing new: raw.landed_file stays at 92 per source (the land task finds the existing file).

## Run log (one background shell, passes strictly sequential), exit 0 for each pass
Commands: 3 x `uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --reprocess completed --max-active-runs 2`,
then `uv run python scripts/backfill.py --dag quake_events --from 2024-01-01 --to 2024-03-31 --reprocess completed --no-downstream`.
`psql < snapshot.sql` after each weather pass, then `snapshot.sql` and `checks.sql` at the end.
```
### 2026-12-11T23:31:17Z $ uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --reprocess completed --max-active-runs 2
weather_hourly 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []
### exit=0 wall=1139s
### snapshot after weather pass 1
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

### 2026-12-11T23:50:16Z $ uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --reprocess completed --max-active-runs 2
weather_hourly 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []
### exit=0 wall=1119s
### snapshot after weather pass 2
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

### 2026-12-12T00:08:56Z $ uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-01 --to 2024-03-31 --reprocess completed --max-active-runs 2
weather_hourly 2024-01-01..2024-03-31: 91 success, 0 failed []
daily_marts 2024-01-01..2024-03-31: 91 success, 0 failed []
### exit=0 wall=1207s
### snapshot after weather pass 3
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

### 2026-12-12T00:29:04Z $ uv run python scripts/backfill.py --dag quake_events --from 2024-01-01 --to 2024-03-31 --reprocess completed --no-downstream
quake_events 2024-01-01..2024-03-31: 91 success, 0 failed []
### exit=0 wall=99s
### final snapshot
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

### final checks
 rerun_hash_mismatch 
---------------------
                   0
(1 row)

     table_name      | days | min_passes | max_passes | days_one_hash 
---------------------+------+------------+------------+---------------
 core.quake_event    |   91 |          2 |          3 |            91
 core.weather_hourly |   91 |          4 |          5 |            91
 mart.quake_daily    |   91 |          4 |          5 |            91
 mart.weather_daily  |   91 |          4 |          5 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          365 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          183 |   91 |               0
 weather_hourly | published |          365 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

   source   | count 
------------+-------
 open_meteo |    93
 usgs       |    93
(2 rows)


```

## Before / after
| table | step 2 snapshot (before) | after 3 weather + 1 quake rerun |
|---|---|---|
| core.quake_event (6,328 rows) | 94d94d91152f05bb... | 94d94d91152f05bb... |
| core.weather_hourly (21,840) | d747c0ff284fdc75... | d747c0ff284fdc75... |
| mart.quake_daily (91) | d2b232d554f604d2... | d2b232d554f604d2... |
| mart.weather_daily (910) | 806f8bfd086422a0... | 806f8bfd086422a0... |

Full hashes are in the log above; all four are identical after every pass. Passes per day match the expectation:
weather and marts 4 (5 on 2024-01-15), quake 2 (3 on 2024-01-15), one distinct hash on 91 of 91 days for each table.

## Zero new landings for Q1, exit 0
```
 q1_files |        q1_last_landed
      182 | 2026-12-11 23:14:10.758187+00      -- set during the step 2 backfill; no rerun landed a Q1 file
 open_meteo | 2026-12-11 | 2026-12-12 00:00:00.979274+00   -- the 93rd file per source: live run at midnight (L-008)
 usgs       | 2026-12-11 | 2026-12-12 00:00:00.97326+00
```

## The quake input digest moves; the hash does not
```
     table_name      | max_input_digests_per_day
 core.quake_event    |                         3
 core.weather_hourly |                         1
 mart.quake_daily    |                         1
 mart.weather_daily  |                         1
```
The quake digest is sha256 over every applied usgs file (R17), so the live days' files change it between passes.
`ops.rerun_hash_mismatch` groups by input digest, so for quakes it compares only passes with the same digest;
the per-day `count(distinct hash) = 1` check above is the one that covers all three digests, and it holds.

## Gate seen failing (mutation), rolled back
`begin; update core.weather_hourly set temperature_2m = temperature_2m + 0.1 where ds = '2024-02-05' and city_id = 1 and ts_utc = '2024-02-05 12:00';`
then the snapshot query, then `rollback;`, exit 0:
```
UPDATE 1
 core.weather_hourly | 21840 | 6b974b05c20d3f7f4639c69d490bb9eef100fc4f69efc6c4818feea2a6824728   (was d747c0ff...)
ROLLBACK
```
One value off by 0.1 changes the snapshot hash, so an unchanged hash rules out a changed row.
