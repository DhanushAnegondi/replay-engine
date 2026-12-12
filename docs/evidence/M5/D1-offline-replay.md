# D1: wipe-and-replay with the network cut

## Objective
Show that a core and mart rebuilt from nothing but landed raw files, in replay mode, with no route to the internet, reproduces the warehouse's partition hashes for 2024-01-15..2024-01-17, and that a missing raw file fails closed (R22: replay never fetches).

## Expected result (written before the first run)
1. Cut proven: `httpx.get("https://earthquake.usgs.gov")` from inside the one-off container raises a connect or name-resolution error, not an HTTP status.
2. Per day (15, 16, 17), `land_weather` and `land_quakes` with `replay=True` adopt the one file per source per day from the raw copy (6 `raw.landed_file` rows, no fetch). `WeatherJob`, `QuakeJob`, `MartJob` each end `published`.
3. Scratch `ops.partition_hash`, latest row per (table, ds) for core.weather_hourly, core.quake_event, mart.weather_daily, mart.quake_daily (12 pairs): `hash` equals the warehouse's latest row for the same pair, all 12. `row_count` in `ops.*_hash(ds)` equal too.
4. Fail closed: with the usgs file of 2024-01-17 deleted from the copy and no ledger row for it, `land_quakes(replay=True)` raises `RuntimeError: usgs 2024-01-17: no raw file, replay never fetches`, and no HTTP request is attempted (network is cut anyway).
5. Cleanup leaves no `replay_offline` database, no `replay_offline_net` network, postgres back on its original network only.

Revision: main at commit 77df2f3 (code unchanged; nothing under src/, dags/, tests/ edited). Scratch root `$S` = `/tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/m5`; scripts and raw outputs in `$S/d1/`. Passwords come from `.env` at run time inside `run.sh` and are never printed; `$WAREHOUSE_DSN` stands for the scratch DSN (host `postgres`, database `replay_offline`).

## Commands
1. Raw copy: the six files for 2024-01-15..17 (usgs and open_meteo) copied with `cp -p` from `data/raw/<source>/` to `$S/raw_offline/<source>/`.
2. Read-only city snapshot: `docker compose exec -T postgres psql -U warehouse -d warehouse -Atc "set default_transaction_read_only = on; select city_id, name, country_code, latitude, longitude from core.city order by city_id" > $S/d1/city.txt`
3. Scratch database and the real network cut:
```
docker compose exec -T postgres psql -U postgres -c "drop database if exists replay_offline with (force)" -c "create database replay_offline"
docker network create --internal replay_offline_net
docker network connect --alias postgres replay_offline_net replay-engine-postgres-1
```
4. Every in-container step goes through `$S/d1/run.sh <script>`: `docker run --rm --network replay_offline_net --user 50000:0 --entrypoint python replay-engine/airflow:3.4.1 /d1/<script>`, env `WAREHOUSE_DSN` (scratch), `RAW_DATA_PATH`, `DQ_CHECKS_PATH`, `PYTHONPATH=/opt/airflow/src`; mounts `src`, `dq`, `sql` read-only at the paths docker-compose.yml uses, `$S/raw_offline` at `/opt/airflow/data/raw`, `$S/d1` at `/d1`. The container is attached only to the internal network, so it has no route out; postgres is reachable there under the alias `postgres`.
5. Steps in order: `cut.py` (httpx probe), `migrate.py` (runs `python -m replay.migrate`), `seed.py` (compare `core.city` with the warehouse snapshot), `d1_replay.py` (per day: `land_weather(replay=True)`, `land_quakes(replay=True)`, `WeatherJob`, `QuakeJob`, `MartJob`; Spark `local[2]` in the container), hash capture and diff, `failclosed_a.py` and `failclosed.py`, cleanup.
6. Hash capture, same query both sides, latest row per table and day by `logged_at`: `psql -U postgres -d replay_offline < hashes.sql` (scratch) and the same file behind `set default_transaction_read_only = on` through `psql -U warehouse -d warehouse`; then `diff hash_scratch.txt hash_warehouse.txt`.
```sql
select distinct on (table_name, ds) table_name, ds, row_count, hash
from ops.partition_hash
where ds between '2024-01-15' and '2024-01-17'
order by table_name, ds, logged_at desc, run_id desc, try_number desc;
```

## Output
### The cut (`cut_out.txt`; `cut.py` is `httpx.get("https://earthquake.usgs.gov", timeout=10)` in a try/except)
```
$ run.sh cut.py
cut proven: ConnectError [Errno -3] Temporary failure in name resolution
exit=0
```
### Setup (`setup_out.txt`, verbatim, including two failed first attempts of mine: `/d1/replay.py` shadowed the `replay` package for the migrate run, then `seed.py` tried to insert cities the migration had already seeded. Both were script errors, fixed in the scratch scripts; the last block is the accepted run)
```
$ run.sh migrate.py   (runs: python -m replay.migrate)
applied 001_init.sql
applied 002_applied_file.sql
applied 003_quake_deleted.sql
exit=0
$ run.sh seed.py
Traceback (most recent call last):
  File "/d1/seed.py", line 11, in <module>
    cur.executemany(
  File "/home/airflow/.local/lib/python3.12/site-packages/psycopg/cursor.py", line 148, in executemany
core.city before: 10
    raise ex.with_traceback(None)
psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "city_pkey"
DETAIL:  Key (city_id)=(1) already exists.
exit=1
$ run.sh seed.py
core.city rows after migrate: 10 warehouse rows: 10 equal: True
migrations: ['001_init.sql', '002_applied_file.sql', '003_quake_deleted.sql']
exit=0
```
### Replay (`replay_out.txt`; exit 0, wall 14.7 s by `time`; Spark and pandas warnings went to stderr, `replay_err.txt`)
```
2024-01-15 landed weather ['open_meteo/2024-01-15.d90fb536.json.gz'] quakes ['usgs/2024-01-15.c89f120a.json.gz']
2024-01-15 WeatherJob published read 240 written 240
2024-01-15 QuakeJob published read 66 written 66
2024-01-15 MartJob published read 306 written 11
2024-01-16 landed weather ['open_meteo/2024-01-16.7200c844.json.gz'] quakes ['usgs/2024-01-16.deff0ab9.json.gz']
2024-01-16 WeatherJob published read 240 written 240
2024-01-16 QuakeJob published read 61 written 61
2024-01-16 MartJob published read 301 written 11
2024-01-17 landed weather ['open_meteo/2024-01-17.0f4a1ee1.json.gz'] quakes ['usgs/2024-01-17.1437117f.json.gz']
2024-01-17 WeatherJob published read 240 written 240
2024-01-17 QuakeJob published read 57 written 57
2024-01-17 MartJob published read 297 written 11
raw.landed_file rows: 6
run_log:
  ('weather_hourly', datetime.date(2024, 1, 15), 'published', 240, 240)
  ('quake_events', datetime.date(2024, 1, 15), 'published', 66, 66)
  ('daily_marts', datetime.date(2024, 1, 15), 'published', 306, 11)
  ('weather_hourly', datetime.date(2024, 1, 16), 'published', 240, 240)
  ('quake_events', datetime.date(2024, 1, 16), 'published', 61, 61)
  ('daily_marts', datetime.date(2024, 1, 16), 'published', 301, 11)
  ('weather_hourly', datetime.date(2024, 1, 17), 'published', 240, 240)
  ('quake_events', datetime.date(2024, 1, 17), 'published', 57, 57)
  ('daily_marts', datetime.date(2024, 1, 17), 'published', 297, 11)
exit=0
```
### Hashes
```
-- scratch replay_offline (hash_scratch.txt)
core.quake_event 2024-01-15 66 3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06
core.quake_event 2024-01-16 61 ad1d3e5b160a13ea4a4bbeee823878520a123b28a7b1b140913dd7d2dbbaf3d0
core.quake_event 2024-01-17 57 474d3bdfe2425cad5449624a0d0f7b5827158b8864f463c12b5a15537f0e57e6
core.weather_hourly 2024-01-15 240 bd2ece5bc87b79a0e3e71c13d31234ad56b6970380f4272d1c5753fb0e7e6c9f
core.weather_hourly 2024-01-16 240 ff71271fb4e0845af2f844dbedc53ef75058f7ebca5a48494c3254afc849be74
core.weather_hourly 2024-01-17 240 5023adab23ae9eb53d43a141ac3d3b32d78846ef0928b89f5d663a8b07106cea
mart.quake_daily 2024-01-15 1 a6039037cc5bc8f15014dd20a2fc7ccce66ee414d72d33448044444212bc8eb4
mart.quake_daily 2024-01-16 1 c8d69c82551eb3278e4e3db7afc5090ff6a9861c2e8ae05bbceb0737d93b7341
mart.quake_daily 2024-01-17 1 9198a23bcb0f983cd70e7f1472a9dda2b095a200a71bb44556eae27c3cf7e093
mart.weather_daily 2024-01-15 10 a57768622b93bbc30810dc2a4c1d0a39f1aa969cd5aaeba397f7cebb47e2bfb2
mart.weather_daily 2024-01-16 10 5684239925bfbdb95832f7c37a855e7daa931c83ff562e8d1cfb76172fdf4761
mart.weather_daily 2024-01-17 10 65f52df85dc69998c48dfdd8f6c41142f7d7794d0018a19ba6af560710c0b952
-- warehouse, read-only (hash_warehouse.txt)
core.quake_event 2024-01-15 66 3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06
core.quake_event 2024-01-16 61 ad1d3e5b160a13ea4a4bbeee823878520a123b28a7b1b140913dd7d2dbbaf3d0
core.quake_event 2024-01-17 57 474d3bdfe2425cad5449624a0d0f7b5827158b8864f463c12b5a15537f0e57e6
core.weather_hourly 2024-01-15 240 bd2ece5bc87b79a0e3e71c13d31234ad56b6970380f4272d1c5753fb0e7e6c9f
core.weather_hourly 2024-01-16 240 ff71271fb4e0845af2f844dbedc53ef75058f7ebca5a48494c3254afc849be74
core.weather_hourly 2024-01-17 240 5023adab23ae9eb53d43a141ac3d3b32d78846ef0928b89f5d663a8b07106cea
mart.quake_daily 2024-01-15 1 a6039037cc5bc8f15014dd20a2fc7ccce66ee414d72d33448044444212bc8eb4
mart.quake_daily 2024-01-16 1 c8d69c82551eb3278e4e3db7afc5090ff6a9861c2e8ae05bbceb0737d93b7341
mart.quake_daily 2024-01-17 1 9198a23bcb0f983cd70e7f1472a9dda2b095a200a71bb44556eae27c3cf7e093
mart.weather_daily 2024-01-15 10 a57768622b93bbc30810dc2a4c1d0a39f1aa969cd5aaeba397f7cebb47e2bfb2
mart.weather_daily 2024-01-16 10 5684239925bfbdb95832f7c37a855e7daa931c83ff562e8d1cfb76172fdf4761
mart.weather_daily 2024-01-17 10 65f52df85dc69998c48dfdd8f6c41142f7d7794d0018a19ba6af560710c0b952
-- diff hash_scratch.txt hash_warehouse.txt
no differences (diff exit 0)
```
Warehouse passes per pair (read-only; table, ds, passes, distinct hashes), to show that "latest" is unambiguous:
```
core.quake_event|2024-01-15|3|1
core.quake_event|2024-01-16|2|1
core.quake_event|2024-01-17|2|1
core.weather_hourly|2024-01-15|6|1
core.weather_hourly|2024-01-16|5|1
core.weather_hourly|2024-01-17|5|1
mart.quake_daily|2024-01-15|6|1
mart.quake_daily|2024-01-16|5|1
mart.quake_daily|2024-01-17|5|1
mart.weather_daily|2024-01-15|6|1
mart.weather_daily|2024-01-16|5|1
mart.weather_daily|2024-01-17|5|1
```
### Fail closed (`failclosed_out.txt`; usgs file `2024-01-17.1437117f.json.gz` removed from the copy first)
```
case A: file deleted, ledger row still present
alert {'source': 'quake_events', 'ds': datetime.date(2024, 1, 17), 'run_id': 'd1-missing-file', 'check': 'run_failed', 'violations': 1, 'detail': 'RawIntegrityError: usgs/2024-01-17.1437117f.json.gz: unreadable'}
files on disk: ['2024-01-15.c89f120a.json.gz', '2024-01-16.deff0ab9.json.gz']
ledger rows for usgs 2024-01-17: 1
land_quakes(replay=True) returned ['usgs/2024-01-17.1437117f.json.gz']
raised: RawIntegrityError usgs/2024-01-17.1437117f.json.gz: unreadable
exit=0
case B: file deleted and ledger row removed (as in a wipe: fresh ledger)
DELETE 1
files on disk: ['2024-01-15.c89f120a.json.gz', '2024-01-16.deff0ab9.json.gz']
ledger rows for usgs 2024-01-17: 0
raised: RuntimeError usgs 2024-01-17: no raw file, replay never fetches
exit=0
```
### Cleanup (`cleanup_out.txt`; the verify lines print: count of networks named replay_offline_net, networks postgres is attached to, databases named replay_offline, containers outside the compose project, then compose status)
```
disconnect exit=0
replay_offline_net
rm exit=0
DROP DATABASE
--- verify
0
replay-engine_default 
0
0
airflow-apiserver Up 5 hours (healthy)
airflow-dag-processor Up 5 hours (healthy)
airflow-scheduler Up 3 hours (healthy)
postgres Up 5 hours (healthy)
```

## Verdict: PASS
- Expected 1 (cut): met. The probe raised `ConnectError` with name resolution failure, no HTTP status.
- Expected 2 (replay): met. Per day, one weather and one usgs file adopted from the copy, 6 `raw.landed_file` rows, nine jobs `published`, exit 0.
- Expected 3 (hashes): met. 12 of 12 (table, day) pairs have the same row_count and hash as the warehouse's latest rows; `diff` printed nothing. Row counts per day: quake 66, 61, 57; weather 240; marts 10 weather rows and 1 quake row per day.
- Expected 4 (fail closed): met in case B with the exact message `usgs 2024-01-17: no raw file, replay never fetches`.
- Expected 5 (cleanup): met. Network gone, postgres on `replay-engine_default` only, database dropped, compose services unchanged (still healthy).

## Unexpected
- Migration 001 already seeds `core.city`; the 10 rows equalled the warehouse's, so no copy from the warehouse was needed (`seed.py` compared and printed `equal: True`).
- The task's missing-file case has two outcomes depending on the ledger. Case A (file deleted, `raw.landed_file` row kept): `adopt` and `files()` still answer from the ledger row, so `land_quakes(replay=True)` returns the dead path and the failure comes later, as `RawIntegrityError: ... unreadable` from `QuakeJob` (failed `ops.run_log` row and a `run_failed` alert, core untouched). Case B (no ledger row, as in a wipe-and-replay with a fresh database): the R22 `RuntimeError` fires in `land`. Both fail closed and nothing fetched. The "replay never fetches" message is only reachable when the ledger has no row for the day; I removed that one row by hand in the scratch database (`delete from raw.landed_file where source='usgs' and ds='2024-01-17'`) to reach it. Not a bug, noted so the reader knows which path each message belongs to.
- Case A printed an alert line on the container's output: no webhook is configured in the container (`ALERT_WEBHOOK_URL` unset), so it only went to the log sink.
- Only the usgs file of 2024-01-17 was deleted, and only from the scratch copy; `data/raw` is untouched.
- No bug found.
