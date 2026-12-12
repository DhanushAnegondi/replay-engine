# D7a: real Airflow replay backfill with the internet cut, on the warehouse

## Objective
Show that the real Airflow stack (scheduler, api-server, dag-processor, postgres) replays 2024-01-15..2024-01-21 from landed raw files only, with no route to the internet, through `scripts/backfill.py --replay`, and that the warehouse comes out unchanged: same snapshot hashes, `rerun_hash_mismatch` 0, run_log equation 0 violations, `raw.landed_file` count and `data/raw` tree unchanged (R22: replay never fetches). This is the live-warehouse counterpart of D1 (scratch database).

## Expected result (written before the first run)
1. Before: `snapshot.sql` and `checks.sql` captured (Q1 range, as the files are written) plus a per-day hash list for 2024-01-15..21 (28 rows) and counts; `raw.landed_file` = 186 and 186 files under `data/raw`.
2. Cut: from the scheduler, `https://archive-api.open-meteo.com` fails with a connect or name-resolution error (not an HTTP status); postgres (psycopg, `WAREHOUSE_DSN`) and the api-server health URL still answer. Before the cut the same probe gets HTTP 200 from open-meteo.
3. Literal command from the brief (`--reprocess` defaults to `none`): all 7 days already have completed backfill runs, so I expect an empty "Runs to be attempted" list, i.e. a no-op. The replay therefore needs `--reprocess completed` (runbook, "Replay"). I will say so and run that form.
4. Four `backfill.py` invocations, one at a time, the roots in this order: `weather_hourly` (then `daily_marts`), `quake_events` (then `daily_marts`). Each prints `7 success, 0 failed []` per step and exits 0. Land tasks show state `skipped` (replay), no fetch attempted. (expectation; observed: success, see Unexpected 3)
5. After: the four snapshot hashes equal the before values, per-day hashes (28 rows) identical, `rerun_hash_mismatch` 0, `equation_broken` 0 on every row, `raw.landed_file` 186, `data/raw` file list and sha256 tree identical, no new files. New `ops.partition_hash` and `ops.run_log` rows are expected (one pass per table x day replayed); their hashes must equal the earlier ones.
6. Restore: stack back on `replay-engine_default` only, `replay_offline_net` gone, all 3 DAGs paused. Unpausing starts the live schedule (L-008): non-backfill runs for today may be created and are expected to fail offline; they are listed with state.

Revision: main at 2f11246; nothing under src/, dags/, tests/, docs/ (other than this file), README.md edited. Scratch root `$S` = `/tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/m5/d7a` (raw outputs and helper SQL). `psql` below = `docker compose exec -T postgres psql -U warehouse -d warehouse`; the script runs on the host and drives the scheduler through `docker compose exec` (as the runbook does, `scripts/` is not inside the container). Secrets stay in `.env` and are never printed.

## Commands and output
All raw outputs are copied verbatim from `$S/`; long ones are trimmed where marked.

### 1. Before (read-only queries on the warehouse)
```
psql < docs/evidence/M3.1/snapshot.sql        > before_snapshot.txt
psql < docs/evidence/M3.1/checks.sql          > before_checks.txt
psql < $S/perday.sql                          > before_perday.txt   (same four ops.*_hash functions, 2024-01-15..21, 28 rows)
psql < $S/counts.sql                          > before_counts.txt
find data/raw -type f | sort | xargs sha256sum | sha256sum
```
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
 core.quake_event    |   91 |          2 |          3 |            91
 core.weather_hourly |   91 |          5 |         11 |            91
 mart.quake_daily    |   91 |          5 |         11 |            91
 mart.weather_daily  |   91 |          5 |         11 |            91
(4 rows)

     dag_id     |  status   | run_log_rows | days | equation_broken 
----------------+-----------+--------------+------+-----------------
 daily_marts    | published |          481 |   91 |               0
 quake_events   | failed    |            3 |    1 |               0
 quake_events   | published |          183 |   91 |               0
 weather_hourly | published |          481 |   91 |               0
(4 rows)

     dag_id     | days_published 
----------------+----------------
 daily_marts    |             91
 quake_events   |             91
 weather_hourly |             91
(3 rows)

```
Counts and raw tree (file count 186, tree sha256 below):
```
           what            |  n   
---------------------------+------
 raw.landed_file           |  186
 ops.run_log window        |   90
 ops.partition_hash window |  123
 ops.run_log total         | 1158
 ops.partition_hash total  | 1628
(5 rows)

4da7f17140c641184431cfd2c283f54627a04c27334169b43ef5b93851c23406  -
```
Per-day hashes 2024-01-15..21 (28 rows, kept in full; the after file is byte-identical, see section 5):
```
     table_name      |     ds     | row_count |                               hash                               
---------------------+------------+-----------+------------------------------------------------------------------
 core.quake_event    | 2024-01-15 |        66 | 3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06
 core.quake_event    | 2024-01-16 |        61 | ad1d3e5b160a13ea4a4bbeee823878520a123b28a7b1b140913dd7d2dbbaf3d0
 core.quake_event    | 2024-01-17 |        57 | 474d3bdfe2425cad5449624a0d0f7b5827158b8864f463c12b5a15537f0e57e6
 core.quake_event    | 2024-01-18 |        66 | c029d54d31dabfec358cd3b238523e660a805b83867fe4faacd38e5a0b5702e6
 core.quake_event    | 2024-01-19 |        69 | 32fa7f99436c635c2c0eaa8a8e337f8ee1bc48f998f878f65ba16fd40e46c5a7
 core.quake_event    | 2024-01-20 |        73 | 60eca0ea45ebeca27ab09d3d3c6d178b7c8f5ee06f19401537edc746b38d248c
 core.quake_event    | 2024-01-21 |        56 | f7aa73abf4cb6ea0828f06947554c9a5da8ff5b2785392cc1e334cf7d846a8a8
 core.weather_hourly | 2024-01-15 |       240 | bd2ece5bc87b79a0e3e71c13d31234ad56b6970380f4272d1c5753fb0e7e6c9f
 core.weather_hourly | 2024-01-16 |       240 | ff71271fb4e0845af2f844dbedc53ef75058f7ebca5a48494c3254afc849be74
 core.weather_hourly | 2024-01-17 |       240 | 5023adab23ae9eb53d43a141ac3d3b32d78846ef0928b89f5d663a8b07106cea
 core.weather_hourly | 2024-01-18 |       240 | 06ba44874274f84eea8b26e3ec8b158315ed54628db504530a80d26d25a5f9c1
 core.weather_hourly | 2024-01-19 |       240 | a7cc9c75cb38270a12c2383fcb913c2ef985838f34d881959971394a976e10fd
 core.weather_hourly | 2024-01-20 |       240 | 03013d4b4a09946c3a5116304f09394e5524a7bb63d84840e2e144acb73d440a
 core.weather_hourly | 2024-01-21 |       240 | 727d10a4896416250552e5093d97ae345a37799ba384f40c7be4370dd495ae8d
 mart.quake_daily    | 2024-01-15 |         1 | a6039037cc5bc8f15014dd20a2fc7ccce66ee414d72d33448044444212bc8eb4
 mart.quake_daily    | 2024-01-16 |         1 | c8d69c82551eb3278e4e3db7afc5090ff6a9861c2e8ae05bbceb0737d93b7341
 mart.quake_daily    | 2024-01-17 |         1 | 9198a23bcb0f983cd70e7f1472a9dda2b095a200a71bb44556eae27c3cf7e093
 mart.quake_daily    | 2024-01-18 |         1 | eb98c5db3b11d8ebc3900fc7532fc0f6baf852295c5a64c83b294ad8228b0f60
 mart.quake_daily    | 2024-01-19 |         1 | d4776a487e4edb680b5d48c60b9ce7c234c606a029b88b843f9d2a101b280fc1
 mart.quake_daily    | 2024-01-20 |         1 | fe66173e0112cc531ec6a5bdfc9a3e0156ff79f7d99e524e4e1303202d8940ea
 mart.quake_daily    | 2024-01-21 |         1 | 6da4745e1dc2568d4f0a8c6f016bfdb88c8c486e364c0dca21fe5900e34125c4
 mart.weather_daily  | 2024-01-15 |        10 | a57768622b93bbc30810dc2a4c1d0a39f1aa969cd5aaeba397f7cebb47e2bfb2
 mart.weather_daily  | 2024-01-16 |        10 | 5684239925bfbdb95832f7c37a855e7daa931c83ff562e8d1cfb76172fdf4761
 mart.weather_daily  | 2024-01-17 |        10 | 65f52df85dc69998c48dfdd8f6c41142f7d7794d0018a19ba6af560710c0b952
 mart.weather_daily  | 2024-01-18 |        10 | c4be4823322bf539ae0cd755c78723253d1de55dbcf7c7d73571ee73c1262495
 mart.weather_daily  | 2024-01-19 |        10 | b9d2f2d669deb6e471c688d03ff3a046050e7e58e864bbc390181568ed37b48c
 mart.weather_daily  | 2024-01-20 |        10 | 08cdd64f4902b271897dfc9f4e8640542ad648d084ba053e244b6cfafcd21492
 mart.weather_daily  | 2024-01-21 |        10 | 776a61c3b7826e4f95a3850bfc22071680506c91d69929dad73fd8f8558939ee
(28 rows)

```

### 2. The literal command is a no-op (expected result 3)
`airflow backfill create ... --reprocess-behavior none --dry-run` is what `scripts/backfill.py --dag weather_hourly --from 2024-01-15 --to 2024-01-21 --replay` issues (`--reprocess` defaults to `none`). Run in the scheduler before the cut, no side effects:
```
Performing dry run of backfill.
Printing params:
    - dag_id = weather_hourly
    - from_date = 2024-01-15 00:00:00+00:00
    - to_date = 2024-01-21 00:00:00+00:00
    - max_active_runs = None
    - reverse = False
    - dag_run_conf = None
    - reprocess_behavior = ReprocessBehavior.NONE
    - run_on_latest_version = True
Runs to be attempted:

Performing dry run of backfill.
Printing params:
    - dag_id = quake_events
    - from_date = 2024-01-15 00:00:00+00:00
    - to_date = 2024-01-21 00:00:00+00:00
    - max_active_runs = None
    - reverse = False
    - dag_run_conf = None
    - reprocess_behavior = ReprocessBehavior.NONE
    - run_on_latest_version = True
Runs to be attempted:

```
With `--reprocess-behavior completed` (the runbook's replay form) the same dry run lists the days (tail, trimmed):
```
| 2024-01-16 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
| 2024-01-17 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
| 2024-01-18 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
| 2024-01-19 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
| 2024-01-20 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
| 2024-01-21 00:00:00+00:00 |                 |                  |
+---------------------------+-----------------+------------------+
```
So the replay below uses `--reprocess completed`, a deviation from the brief's literal command, and for the right reason: the literal form replays nothing and would have passed vacuously.

### 3. The cut
Probe `$S/probe.py` is run inside the scheduler (`docker compose exec -T airflow-scheduler python - < probe.py`): urllib with User-Agent `replay-engine-drill/0.1` to the Open-Meteo archive URL (one-day, one-point query) and to `http://airflow-apiserver:8080/api/v2/monitor/health`, and a psycopg `select` through `WAREHOUSE_DSN` (value never printed).

Before the cut:
```
open-meteo archive: HTTP 200
api-server health : HTTP 200
postgres          : select 1 ok on warehouse
```
Cut (compose default network left, internal network joined, service names as aliases):
```
++ docker network create --internal replay_offline_net
44ce63fd666e349cefc51f127cd14062e813d152e90d652bbc746d2f96e2dd3a
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network connect --alias postgres replay_offline_net replay-engine-postgres-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network connect --alias airflow-apiserver replay_offline_net replay-engine-airflow-apiserver-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network connect --alias airflow-scheduler replay_offline_net replay-engine-airflow-scheduler-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network connect --alias airflow-dag-processor replay_offline_net replay-engine-airflow-dag-processor-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network disconnect replay-engine_default replay-engine-postgres-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network disconnect replay-engine_default replay-engine-airflow-apiserver-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network disconnect replay-engine_default replay-engine-airflow-scheduler-1
++ for s in postgres airflow-apiserver airflow-scheduler airflow-dag-processor
++ docker network disconnect replay-engine_default replay-engine-airflow-dag-processor-1
++ set +x
/replay-engine-postgres-1 replay_offline_net 
/replay-engine-airflow-apiserver-1 replay_offline_net 
/replay-engine-airflow-scheduler-1 replay_offline_net 
/replay-engine-airflow-dag-processor-1 replay_offline_net 
```
Probe right after the cut (first attempt):
```
open-meteo archive: URLError: <urlopen error [Errno -3] Temporary failure in name resolution>
api-server health : TimeoutError: timed out
postgres          : select 1 ok on warehouse
```
Unexpected, see "Unexpected 1": the api-server health probe timed out, the scheduler and dag-processor heartbeats stopped at the moment of the cut (their pooled Postgres connections still pointed at the old network). Fix: `docker restart` of the scheduler and dag-processor only (no recreate, network attachments kept), then the probe again:
```
replay-engine-airflow-scheduler-1
replay-engine-airflow-dag-processor-1
 Container replay-engine-postgres-1 Healthy 
 Container replay-engine-postgres-1 Error dependency postgres failed to start
 Container replay-engine-warehouse-migrate-1 Error service "warehouse-migrate" didn't complete successfully: exit 1
 Container replay-engine-postgres-1 Error dependency postgres failed to start
service "warehouse-migrate" didn't complete successfully: exit 1
```
```
open-meteo archive: URLError: <urlopen error [Errno -3] Temporary failure in name resolution>
api-server health : HTTP 200
postgres          : select 1 ok on warehouse
```
Cut proven: name resolution fails for the archive host, the api-server answers HTTP 200, postgres answers. The restart ran while no backfill was active.

### 4. The replay, four steps, one heavy job at a time
Run from the host, one after the other, exactly as the runbook drives the scheduler (`docker compose exec airflow-scheduler airflow ...` inside `backfill.py`):
```
uv run python scripts/backfill.py --dag weather_hourly --from 2024-01-15 --to 2024-01-21 --replay --reprocess completed
uv run python scripts/backfill.py --dag quake_events   --from 2024-01-15 --to 2024-01-21 --replay --reprocess completed
```
(each also runs `daily_marts` downstream, so four backfills in all). Output, verbatim:
```
2026-12-12T04:06:11Z
weather_hourly 2024-01-15..2024-01-21: 7 success, 0 failed []
daily_marts 2024-01-15..2024-01-21: 7 success, 0 failed []
exit=0
2026-12-12T04:08:33Z
2026-12-12T04:08:38Z
quake_events 2024-01-15..2024-01-21: 7 success, 0 failed []
daily_marts 2024-01-15..2024-01-21: 7 success, 0 failed []
exit=0
2026-12-12T04:11:03Z
```
Airflow task states of the 28 new backfill task runs (query on the Airflow metadata DB, `task_instance` joined to `dag_run`, run_type backfill, window days, started after the replay began):
```
     dag_id     | task_id |  state  | count 
----------------+---------+---------+-------
 daily_marts    | load    | success |    14
 quake_events   | land    | success |     7
 quake_events   | load    | success |     7
 weather_hourly | land    | success |     7
 weather_hourly | load    | success |     7
(5 rows)

```
Land task log of 2024-01-17 for each source (timestamp and event text only, from the task log files; 0.2 s, no HTTP request):
```
/opt/airflow/logs/dag_id=weather_hourly/run_id=backfill__2024-01-17T00:00:00+00:00/task_id=land/attempt=6.log
2026-12-12T04:06:20.944731Z ::group::Pre Execute
2026-12-12T04:06:21.468562Z DAG bundles loaded: dags-folder
2026-12-12T04:06:21.469990Z Filling up the DagBag from /opt/airflow/dags/weather_hourly.py
2026-12-12T04:06:21.515884Z Worker startup parse complete
2026-12-12T04:06:21.662697Z ::endgroup::
2026-12-12T04:06:21.674900Z Done. Returned value was: None
2026-12-12T04:06:21.675112Z ::group::Post Execute
2026-12-12T04:06:21.751174Z ::endgroup::
```
```
/opt/airflow/logs/dag_id=quake_events/run_id=backfill__2024-01-17T00:00:00+00:00/task_id=land/attempt=3.log
2026-12-12T04:08:47.291643Z ::group::Pre Execute
2026-12-12T04:08:47.335466Z DAG bundles loaded: dags-folder
2026-12-12T04:08:47.337688Z Filling up the DagBag from /opt/airflow/dags/quake_events.py
2026-12-12T04:08:47.393822Z Worker startup parse complete
2026-12-12T04:08:47.431396Z ::endgroup::
2026-12-12T04:08:47.455848Z Done. Returned value was: None
2026-12-12T04:08:47.456230Z ::group::Post Execute
2026-12-12T04:08:47.485591Z ::endgroup::
```
Count of land task logs for the 7 days x 2 DAGs that mention an HTTP request: 0 (grep for "http request|httpx" over `task_id=land` logs). Scheduler log lines mentioning open-meteo, earthquake.usgs, name resolution or ConnectError during the window: 0.

### 5. After, same queries
```
diff before_snapshot.txt after_snapshot.txt   -> identical
diff before_perday.txt   after_perday.txt     -> identical (28 rows)
diff <before raw tree sha256> <after>         -> identical
```
```
     table_name      | days_with_rows | rows  |                          snapshot_hash                           
---------------------+----------------+-------+------------------------------------------------------------------
 core.quake_event    |             91 |  6328 | 94d94d91152f05bbab661cbef47682535c6037e4df47732d68a7d14e6a29aece
 core.weather_hourly |             91 | 21840 | d747c0ff284fdc757bc279110f9746c14881e8792542ca73d9121a48cdb63304
 mart.quake_daily    |             91 |    91 | d2b232d554f604d2a172ccda9c772596d81a508ab79e62ff2a42b6f58eb98e03
 mart.weather_daily  |             91 |   910 | 806f8bfd086422a02789402107469d04283a8e5a1008a309b9e1c443159d29ce
(4 rows)

```
Checks after:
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
Diff of checks (before vs after; only pass counts and run_log row counts moved, never hash counts):
```
8c8
<  core.quake_event    |   91 |          2 |          3 |            91
---
>  core.quake_event    |   91 |          2 |          4 |            91
16c16
<  daily_marts    | published |          481 |   91 |               0
---
>  daily_marts    | published |          495 |   91 |               0
18,19c18,19
<  quake_events   | published |          183 |   91 |               0
<  weather_hourly | published |          481 |   91 |               0
---
>  quake_events   | published |          190 |   91 |               0
>  weather_hourly | published |          488 |   91 |               0
```
Counts (before block is in section 1):
```
           what            |  n   
---------------------------+------
 raw.landed_file           |  186
 ops.run_log window        |  118
 ops.partition_hash window |  165
 ops.run_log total         | 1186
 ops.partition_hash total  | 1670
(5 rows)

4da7f17140c641184431cfd2c283f54627a04c27334169b43ef5b93851c23406  -
```
Window passes per table after (every day still has exactly one distinct hash):
```
     table_name      | ds_count | min_passes | max_passes | one_hash 
---------------------+----------+------------+------------+----------
 core.quake_event    |        7 |          3 |          4 |        7
 core.weather_hourly |        7 |          6 |          7 |        7
 mart.quake_daily    |        7 |          7 |          8 |        7
 mart.weather_daily  |        7 |          7 |          8 |        7
(4 rows)

```
New ledger rows written by the replay (`ops.run_log` with logged_at after 04:06):
```
     dag_id     |  status   | count 
----------------+-----------+-------
 daily_marts    | published |    14
 quake_events   | published |     7
 weather_hourly | published |     7
(3 rows)

```
File count under data/raw after: 186; files newer than the before-snapshot file: 0 (`find data/raw -newer before_snapshot.txt -type f | wc -l` printed 0).

### 6. Restore
```
docker network connect --alias <service> replay-engine_default <container>      (4 containers)
docker network disconnect replay_offline_net <container>                        (4 containers)
docker network rm replay_offline_net
```
```
++ docker network connect --alias postgres replay-engine_default replay-engine-postgres-1
++ docker network connect --alias airflow-apiserver replay-engine_default replay-engine-airflow-apiserver-1
++ docker network connect --alias airflow-scheduler replay-engine_default replay-engine-airflow-scheduler-1
++ docker network connect --alias airflow-dag-processor replay-engine_default replay-engine-airflow-dag-processor-1
++ docker network disconnect replay_offline_net replay-engine-postgres-1
++ docker network disconnect replay_offline_net replay-engine-airflow-apiserver-1
++ docker network disconnect replay_offline_net replay-engine-airflow-scheduler-1
++ docker network disconnect replay_offline_net replay-engine-airflow-dag-processor-1
++ docker network rm replay_offline_net
replay_offline_net
++ set +x
/replay-engine-postgres-1 replay-engine_default 
/replay-engine-airflow-apiserver-1 replay-engine_default 
/replay-engine-airflow-scheduler-1 replay-engine_default 
/replay-engine-airflow-dag-processor-1 replay-engine_default 
```
The restored attachment again broke the scheduler's and dag-processor's Postgres connections (heartbeat stale 63 s, same cause as the cut); `docker restart` of those two, then probe and host health:
```
open-meteo archive: HTTP 200
api-server health : HTTP 200
postgres          : select 1 ok on warehouse
```
Pause all three DAGs (`airflow dags pause <dag>` in the scheduler) and state afterwards:
```
daily_marts    | /opt/airflow/dags/daily_marts.py    | airflow | True      | dags-folder | None          
quake_events   | /opt/airflow/dags/quake_events.py   | airflow | True      | dags-folder | None          
weather_hourly | /opt/airflow/dags/weather_hourly.py | airflow | True      | dags-folder | None          
```
Non-backfill dag runs, listed with `airflow dags list-runs <dag> --no-backfill` after the replay and before the pause (all DAGs were paused before the drill, so these are the runs the earlier drills' unpause created; none is newer than the drill start):
```
dag_id         | run_id                               | state  | run_after                 | logical_date              | start_date                       | end_date                        
===============+======================================+========+===========================+===========================+==================================+=================================
weather_hourly | scheduled__2026-12-12T00:00:00+00:00 | failed | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.605074+00:00 | 2026-12-12T00:00:19.360946+00:00
weather_hourly | scheduled__2026-12-11T00:00:00+00:00 | failed | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:11:49.931020+00:00 | 2026-12-11T23:11:52.452629+00:00
                                                                                                                                                                                            
dag_id       | run_id                               | state   | run_after                 | logical_date              | start_date                       | end_date                        
=============+======================================+=========+===========================+===========================+==================================+=================================
quake_events | scheduled__2026-12-12T00:00:00+00:00 | success | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.601042+00:00 | 2026-12-12T00:00:19.346578+00:00
quake_events | scheduled__2026-12-11T00:00:00+00:00 | success | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:10:16.522516+00:00 | 2026-12-11T23:10:24.626628+00:00
                                                                                                                                                                                           
dag_id      | run_id                               | state  | run_after                 | logical_date              | start_date                       | end_date                        
============+======================================+========+===========================+===========================+==================================+=================================
daily_marts | scheduled__2026-12-12T00:00:00+00:00 | failed | 2026-12-12T00:00:00+00:00 | 2026-12-11T00:00:00+00:00 | 2026-12-12T00:00:00.608552+00:00 | 2026-12-12T00:02:49.608962+00:00
daily_marts | scheduled__2026-12-11T00:00:00+00:00 | failed | 2026-12-11T00:00:00+00:00 | 2026-12-10T00:00:00+00:00 | 2026-12-11T23:14:31.698958+00:00 | 2026-12-11T23:17:00.999008+00:00
                                                                                                                                                                                         
```
Query for any non-backfill run started or due after 04:00 UTC, or still queued or running, after the pause:
```
 dag_id | run_id | state | run_type | start_date 
--------+--------+-------+----------+------------
(0 rows)

```
Final warehouse snapshot after restore: `diff before_snapshot.txt final_snapshot.txt` printed nothing (identical).

## Verdict: PASS
- Cut proven from the scheduler (archive host does not resolve; api-server and postgres answer) before the replay started.
- Both roots and their marts replayed over 2024-01-15..21: `7 success, 0 failed []` four times, exit 0 each, with the internet cut.
- Snapshot hashes (4 tables, Q1) and the 28 per-day hashes identical before and after; `rerun_hash_mismatch` 0; `equation_broken` 0 on every run_log row; `raw.landed_file` 186 before and after; `data/raw` 186 files, tree sha256 identical, 0 new files.
- Ledger grew as designed: run_log +28 rows (7 weather, 7 quake, 14 marts), partition_hash +42 rows (1628 -> 1670), every day still one distinct hash (`days_one_hash` 91 for each table).
- Restore done: default network only, `replay_offline_net` removed, 3 DAGs paused. No live run was created by the drill's unpause (next scheduled run is due 2026-12-13T00:00Z); the expected offline failures did not occur because the replay finished within minutes and the live schedule fired nothing in between.

## Unexpected
1. Switching networks under running Airflow services breaks their established Postgres connections: scheduler and dag-processor heartbeats stopped at the cut (04:04:08) and at the restore (04:11:26), and the api-server health call hung (`/api/v2/monitor/health` reports the scheduler down; `/execution/health` stayed 200). Both times `docker restart` of scheduler and dag-processor fixed it with the attachments kept. The runbook has no step for this; the cut procedure in the brief needs "restart scheduler and dag-processor after each network switch". Not a code bug in src/ or dags/.
2. The literal command in the brief replays nothing (`--reprocess none`, all 7 days already have completed backfill runs): dry run lists no runs. Needed `--reprocess completed`, as docs/runbook.md "Replay" says. Section 2.
3. docs/runbook.md "Replay" says `land` is skipped; on this stack `land` ends `success` for every replay run (28 task runs above), in about 0.2 s. It adopts the file from disk (R22), so the behaviour matches the rule and the runbook sentence is stale. Not edited (out of scope).
4. My mistake: after the first restart I ran `docker compose up -d --wait --no-recreate` to wait for health. That also started the one-shot services `airflow-init` and `warehouse-migrate` on the default network. Both could not resolve `postgres` (the Postgres container was on the internal network only), so `warehouse-migrate` exited 1 with "failed to resolve host 'postgres'" and `airflow-init` ended with exit 0 after its own connection errors; neither reached a database, so no migration or write happened (final snapshot identical, `ops.run_log` unchanged beyond the replay). Both containers are left exited. Lesson for the cut procedure: use `docker restart` and `docker inspect` health, never `compose up`, while the services are off the default network.
5. Because the earlier drills had already unpaused the DAGs, the brief's expectation that unpausing creates failing "live runs for today" did not materialize. The only non-backfill runs present are older (2026-12-11 23:10 to 2026-12-12 00:02 starts); weather_hourly and daily_marts failed and quake_events succeeded, all before the drill. Listed in section 6 for the record.

## What I ran
Reads: audit plan (live drills), governance R19-R22, lessons, runbook, M3.1 snapshot.sql and checks.sql, `scripts/backfill.py`, `src/replay/plan.py`, D1 evidence for the format. Writes: only this file and scratch files under `$S`. Nothing under src/, dags/, tests/, docs/ (other files) or README.md changed; nothing pushed.
