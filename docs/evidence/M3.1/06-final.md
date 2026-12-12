# M3.1 final query block

Run 2026-12-12T00:57:48Z after all passes (backfill, 3 weather reruns, 1 quake rerun, replay, two chaos drills).
Commands: `psql < docs/evidence/M3.1/snapshot.sql` exit 0, `psql < docs/evidence/M3.1/checks.sql` exit 0, the block below exit 0.

```
     table_name      | days_with_rows | rows  |                          snapshot_hash
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce

 rerun_hash_mismatch
                   0

     table_name      | days | min_passes | max_passes | days_one_hash
 core.quake_event    |   91 |          2 |          3 |            91
 core.weather_hourly |   91 |          5 |          6 |            91
 mart.quake_daily    |   91 |          5 |          6 |            91
 mart.weather_daily  |   91 |          5 |          6 |            91

     dag_id     |  status   | run_log_rows | days | equation_broken
 daily_marts    | published |          466 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0     -- M2.1 run on the unmigrated warehouse (L-007)
 quake_events   | published |          183 |   91 |               0
 weather_hourly | published |          466 |   91 |               0

     dag_id     | days_published
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91

select count(*) filter (where n = 240), sum(n) from (select ds, count(*) n from core.weather_hourly where ds between '2024-01-01' and '2024-03-31' group by ds) t;
 weather_days_240 | weather_rows
               91 |        21840
select count(*) from (... group by table_name, ds having count(distinct hash) > 1) t;
 days_with_more_than_one_hash
                            0
design.md acceptance query (core.weather_hourly, >= 5 passes and one hash):
 weather_days_ge5_one_hash
                        91
```
Snapshot hashes are identical to the step 2 snapshot taken right after the first backfill.
466 = 91 x 5 passes + 1 dags-test row + 10 drill rows (weather: drill A; marts: drill B).
