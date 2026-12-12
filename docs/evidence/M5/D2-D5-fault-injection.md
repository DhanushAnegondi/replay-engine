# D2 + D5: fault injection on a scratch database

Revision: see `git rev-parse --short HEAD` at commit time (code unchanged; no edits to src/, dags/, tests/).
Environment: Postgres 17 on localhost:5433 (the compose service), scratch database `replay_drill`, scratch raw root `$SCRATCH/m5/raw_drill`, local `http.server` on 127.0.0.1. Warehouse database only read (core.city via a read-only `psql` select). DAGs untouched. Secrets and DSNs are not shown; `$ADMIN_DSN`, `$SCRATCH_DSN` stand for them.

## Objective
- D2: show that `land_quakes` and `land_weather` (real code, only `sources.QUAKE_URL` / `sources.WEATHER_URL` pointed at a local server) refuse a 200 response whose body is not the source's document, land nothing, and retry only transient statuses (503, 429).
- D5: show that one quake feature without `updated` fails the whole day through the failure path (R19): failed `ops.run_log` row, `run_failed` alert, core untouched.

## Expected result (written before the first run)
D2, same for quake (ds 2024-01-15) and weather (ds 2024-01-15, 10 cities from scratch `core.city`):

| Case | Server sends | Expected outcome | Server requests | Raw dir files | raw.landed_file |
|---|---|---|---|---|---|
| 1 | 200 text/html maintenance page | `ValueError` from the body check (JSON decode error), no retry | 1 | none | 0 |
| 2 | 200 JSON cut in half | `ValueError` (JSONDecodeError subclass), no retry | 1 | none | 0 |
| 3 | 200 `{"type":"FeatureCollection"}` | quake: `ValueError: not a GeoJSON FeatureCollection`; weather: `ValueError: expected a list of 10 locations in request order`; no retry | 1 | none | 0 |
| 4 | 503, then 200 real body | success after one retry, gap between requests about 1 s (backoff initial 1 s with jitter) | 2 | 1 file, name equal to the original `2024-01-15.<8 hex>.json.gz` (c89f120a quake, d90fb536 weather) | 1 |
| 5 | 429 with `Retry-After: 2`, then 200 real body | success after one retry, gap at least 2 s | 2 | 1 file, same names as case 4 | 1 |

Retry code reads: `retryable` is true only for 429, status >= 500 and transport errors, so a 200 with a bad body is never retried; HEADERS is the project User-Agent `replay-engine/0.1 (open-source data engineering project)`.

D5 (scratch core, ds 2024-01-15):
- Baseline: land the real usgs file, run `QuakeJob`: status `published`, `core.quake_event` count for the day = 66 (the plan says 66 features), hash H0 = `ops.quake_event_hash('2024-01-15')`.
- Fault: land a second file, a copy of the real body with `updated` renamed to `updated_x` in one feature. Run `QuakeJob` again:
  - raises `ValueError: quakes 2024-01-15: 1 of 132 features failed parsing: [...]` (132 = 66 + 66 features read across two files);
  - one new `ops.run_log` row `status = 'failed'` (the baseline row stays `published`);
  - one new `ops.alert` row `check_name = 'run_failed'` with the ValueError text;
  - `core.quake_event` count still 66 and `ops.quake_event_hash` still H0 (row count and hash identical before and after);
  - no new `ops.partition_hash` and no new `ops.applied_file` row for the bad file.
- Also noted as informational: the day stays failed on every rerun until the bad raw file is dealt with; this drill does not try to heal it.

## Commands
Scratch paths: `$S` = `/tmp/claude-1000/-home-user-Downloads-Vertical/e3218ba9-494d-4f99-93ef-aa430f597461/scratchpad/m5/d2d5` (scripts, real-body copies, outputs); raw root `.../scratchpad/m5/raw_drill`.

1. Create the scratch database and migrate it with the project's own entry point (`python -m replay.migrate` with `WAREHOUSE_DSN` pointed at it); compare `core.city` with the warehouse, read through a read-only `psql` select:
```
docker compose exec -T postgres psql -U warehouse -d warehouse -Atc "set default_transaction_read_only = on; select city_id, name, country_code, latitude, longitude from core.city order by city_id" > $S/wh_city.txt
uv run python $S/setup.py        # drop/create replay_drill on $ADMIN_DSN, then: WAREHOUSE_DSN=$SCRATCH_DSN uv run python -m replay.migrate
```
2. Copy the real 2024-01-15 bodies (gunzip of `data/raw/usgs/2024-01-15.c89f120a.json.gz` and `data/raw/open_meteo/2024-01-15.d90fb536.json.gz`) to `$S/quake_real.json`, `$S/weather_real.json`; the truncated variants are the first half of each.
3. Start the fault server, then the D2 driver (real `land_quakes` / `land_weather`; only `sources.QUAKE_URL` / `sources.WEATHER_URL` are reassigned):
```
python3 -I $S/server.py 8765 $S/server_log.jsonl &
DQ_CHECKS_PATH=$PWD/dq/checks uv run python $S/d2_driver.py 8765 $S/server_log.jsonl
```
4. D5, then a hash-sensitivity control on the scratch core:
```
DQ_CHECKS_PATH=$PWD/dq/checks uv run python $S/d5_driver.py
uv run python $S/d5_control.py
```
5. Teardown: kill the server, drop the scratch database, list the raw root (`uv run python $S/teardown.py`).

Each case resets the raw root and `truncate raw.landed_file` first, so counts are per case. `ALERT_WEBHOOK_URL` is removed from the driver environment, so no alert leaves the machine; `NO_PROXY=127.0.0.1` is set for the D2 driver.

Setup output (`$S/setup_out.txt`; the first attempt to read the warehouse over the host connection was refused with a password failure for the warehouse role, so the city comparison used the compose `psql` as the runbook does):
```
created replay_drill
applied 001_init.sql
applied 002_applied_file.sql
applied 003_quake_deleted.sql
  exit 0
scratch core.city rows 10 warehouse rows 10 equal True
migrations [('001_init.sql',), ('002_applied_file.sql',), ('003_quake_deleted.sql',)]
```

## Output: D2
Driver output, verbatim (`$S/d2_out.txt`):
```
=== quake case 1
outcome: json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
  frame: File "src/replay/jobs.py", line 173, in land_quakes
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/parse.py", line 131, in parse_quakes
server requests: 1 [(200, 88)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.06
=== quake case 2
outcome: json.decoder.JSONDecodeError: Unterminated string starting at: line 33 column 480 (char 23798)
  frame: File "src/replay/jobs.py", line 173, in land_quakes
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/parse.py", line 131, in parse_quakes
server requests: 1 [(200, 23810)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.02
=== quake case 3
outcome: ValueError: not a GeoJSON FeatureCollection
  frame: File "src/replay/jobs.py", line 173, in land_quakes
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/parse.py", line 133, in parse_quakes
server requests: 1 [(200, 28)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.02
=== quake case 4
outcome: success, landed ['usgs/2024-01-15.c89f120a.json.gz']
server requests: 2 [(503, 19), (200, 47620)]
gap between requests s: 1.46
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: ['usgs/2024-01-15.c89f120a.json.gz']
raw.landed_file count: 1
wall s: 1.49
=== quake case 5
outcome: success, landed ['usgs/2024-01-15.c89f120a.json.gz']
server requests: 2 [(429, 9), (200, 47620)]
gap between requests s: 2.0
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: ['usgs/2024-01-15.c89f120a.json.gz']
raw.landed_file count: 1
wall s: 2.04
=== weather case 1
outcome: json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
  frame: File "src/replay/jobs.py", line 161, in land_weather
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/jobs.py", line 167, in <lambda>
  frame: File "src/replay/parse.py", line 51, in parse_weather
server requests: 1 [(200, 88)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.02
=== weather case 2
outcome: json.decoder.JSONDecodeError: Expecting property name enclosed in double quotes: line 1 column 6380 (char 6379)
  frame: File "src/replay/jobs.py", line 161, in land_weather
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/jobs.py", line 167, in <lambda>
  frame: File "src/replay/parse.py", line 51, in parse_weather
server requests: 1 [(200, 6384)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.02
=== weather case 3
outcome: ValueError: expected a list of 10 locations in request order
  frame: File "src/replay/jobs.py", line 161, in land_weather
  frame: File "src/replay/jobs.py", line 154, in _land
  frame: File "src/replay/jobs.py", line 167, in <lambda>
  frame: File "src/replay/parse.py", line 53, in parse_weather
server requests: 1 [(200, 28)]
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: []
raw.landed_file count: 0
wall s: 0.02
=== weather case 4
outcome: success, landed ['open_meteo/2024-01-15.d90fb536.json.gz']
server requests: 2 [(503, 19), (200, 12768)]
gap between requests s: 1.75
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: ['open_meteo/2024-01-15.d90fb536.json.gz']
raw.landed_file count: 1
wall s: 1.78
=== weather case 5
outcome: success, landed ['open_meteo/2024-01-15.d90fb536.json.gz']
server requests: 2 [(429, 9), (200, 12768)]
gap between requests s: 2.0
user agent seen: ['replay-engine/0.1 (open-source data engineering project)']
raw dir files: ['open_meteo/2024-01-15.d90fb536.json.gz']
raw.landed_file count: 1
wall s: 2.08
=== reset at end: raw dir files []
```

Server log, one line per request the server actually saw (`$S/server_log_compact.txt`, query cut to 60 characters):
```
/quake/1 n=1 200 88 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/2 n=1 200 23810 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/3 n=1 200 28 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/4 n=1 503 19 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/4 n=2 200 47620 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/5 n=1 429 9 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/quake/5 n=2 200 47620 format=geojson&starttime=2024-01-15&endtime=2024-01-16&minma
/weather/1 n=1 200 88 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/2 n=1 200 6384 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/3 n=1 200 28 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/4 n=1 503 19 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/4 n=2 200 12768 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/5 n=1 429 9 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
/weather/5 n=2 200 12768 latitude=35.6895%2C28.6139%2C-23.5505%2C6.5244%2C51.5074%2C4
```

## Output: D5
Driver output, verbatim (`$S/d5_out.txt`). The first two lines are the project's own stderr (log warning and the alert sink line) and appear first only because stderr is unbuffered:
```
quake feature us7000lxxq rejected: KeyError('updated')
alert {'source': 'quake_events', 'ds': datetime.date(2024, 1, 15), 'run_id': 'd5-fault', 'check': 'run_failed', 'violations': 1, 'detail': "ValueError: quakes 2024-01-15: 1 of 132 features failed parsing: ['usgs/2024-01-15.c89f120a.json.gz', 'usgs/2024-01-15.e5559c82.json.gz']"}
real file features: 66 sha256 c89f120a
--- before baseline run (real file landed)
ops.run_log: []
ops.alert: []
core.quake_event count for ds: [(0,)]
ops.quake_event_hash(ds): [(0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')]
ops.partition_hash rows: [(0,)]
ops.applied_file rows: [(0,)]
raw.landed_file: [(datetime.date(2024, 1, 15), 'c89f120a', 'usgs/2024-01-15.c89f120a.json.gz')]
raw dir: ['usgs/2024-01-15.c89f120a.json.gz']
baseline run ok: Staged(rows_read=66, rows_written=66, rows_rejected=0, input_sha256='9656dcd4e752f0d0a88955b042289c240c577bc09e3d830e819f59cbd593a3b0', files=('c89f120af1e990fe68fe320c1a8d9ecaf5d421b456ea128a7b229748a3de15b8',))
--- after baseline run
ops.run_log: [('quake_events', datetime.date(2024, 1, 15), 'd5-baseline', 1, 'published', 66, 66, 0, 0, '9656dcd4e752')]
ops.alert: []
core.quake_event count for ds: [(66,)]
ops.quake_event_hash(ds): [(66, '3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06')]
ops.partition_hash rows: [(1,)]
ops.applied_file rows: [(1,)]
raw.landed_file: [(datetime.date(2024, 1, 15), 'c89f120a', 'usgs/2024-01-15.c89f120a.json.gz')]
raw dir: ['usgs/2024-01-15.c89f120a.json.gz']
bad copy features: 66 features without 'updated': 1 differing bytes vs real: 43560 sha256 e5559c82
--- BEFORE fault run (both files landed, bad file not yet applied)
ops.run_log: [('quake_events', datetime.date(2024, 1, 15), 'd5-baseline', 1, 'published', 66, 66, 0, 0, '9656dcd4e752')]
ops.alert: []
core.quake_event count for ds: [(66,)]
ops.quake_event_hash(ds): [(66, '3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06')]
ops.partition_hash rows: [(1,)]
ops.applied_file rows: [(1,)]
raw.landed_file: [(datetime.date(2024, 1, 15), 'c89f120a', 'usgs/2024-01-15.c89f120a.json.gz'), (datetime.date(2024, 1, 15), 'e5559c82', 'usgs/2024-01-15.e5559c82.json.gz')]
raw dir: ['usgs/2024-01-15.c89f120a.json.gz', 'usgs/2024-01-15.e5559c82.json.gz']
fault run raised: ValueError quakes 2024-01-15: 1 of 132 features failed parsing: ['usgs/2024-01-15.c89f120a.json.gz', 'usgs/2024-01-15.e5559c82.json.gz']
  frame: File "src/replay/jobs.py", line 361, in run
  frame: File "src/replay/jobs.py", line 226, in run
  frame: File "src/replay/jobs.py", line 340, in stage
--- AFTER fault run
ops.run_log: [('quake_events', datetime.date(2024, 1, 15), 'd5-baseline', 1, 'published', 66, 66, 0, 0, '9656dcd4e752'), ('quake_events', datetime.date(2024, 1, 15), 'd5-fault', 1, 'failed', 0, 0, 0, 0, None)]
ops.alert: [('quake_events', datetime.date(2024, 1, 15), 'd5-fault', 'run_failed', 1, "ValueError: quakes 2024-01-15: 1 of 132 features failed parsing: ['usgs/2024-01-15.c89f120a.json.gz', 'usgs/2024-01-15.e5559c82.json.gz']")]
core.quake_event count for ds: [(66,)]
ops.quake_event_hash(ds): [(66, '3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06')]
ops.partition_hash rows: [(1,)]
ops.applied_file rows: [(1,)]
raw.landed_file: [(datetime.date(2024, 1, 15), 'c89f120a', 'usgs/2024-01-15.c89f120a.json.gz'), (datetime.date(2024, 1, 15), 'e5559c82', 'usgs/2024-01-15.e5559c82.json.gz')]
raw dir: ['usgs/2024-01-15.c89f120a.json.gz', 'usgs/2024-01-15.e5559c82.json.gz']
```

Control, the hash query reacts to a change (`$S/d5_control_out.txt`, scratch only, rolled back):
```
stage.quake_event rows for ds after the failed run: (66,)
hash now: (66, '3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06')
hash after nudging one magnitude by 0.1 (control, scratch only): (66, '839a90050d5c98ff7454b365a11154979f075d397ff5f0f686d649755a560965')
hash after rollback: (66, '3a3b8ac44c56b2e8ff45fd1885ed0e4c4c2a829f0708f911df6e30de314bfb06')
```

Byte difference of the faulted copy: `len(real) = 47620`, `len(bad) = 47622` (the 2 extra bytes are `_x`). The driver line "differing bytes vs real: 43560" is a byte-by-byte comparison of two strings shifted by 2 and carries no meaning.

## Teardown output (`$S/teardown_out.txt`)
```
replay_drill still listed: 0
raw_drill contents: ['usgs']
```
Server killed (a request to 127.0.0.1:8765 afterwards: `connection refused`). Warehouse `select count(*) from raw.landed_file` read after the drills: 186, equal to the D4 sweep.

## Verdict

| Check | Expected | Observed | Result |
|---|---|---|---|
| quake 1 HTML | ValueError, 1 request, 0 files, 0 rows | `JSONDecodeError` (a ValueError), 1 request (200, 88 bytes), `[]`, 0 | PASS |
| quake 2 truncated | ValueError, 1 request, 0 files, 0 rows | `JSONDecodeError: Unterminated string`, 1 request, `[]`, 0 | PASS |
| quake 3 no features | `not a GeoJSON FeatureCollection`, 1 request | same text, 1 request, `[]`, 0 | PASS |
| quake 4 503 then 200 | success, 2 requests, file `c89f120a`, 1 row | success, 2 requests (503, 200), `usgs/2024-01-15.c89f120a.json.gz`, 1 | PASS |
| quake 5 429 Retry-After 2 | success, 2 requests, gap at least 2 s | success, 2 requests (429, 200), gap 2.0 s, same file, 1 | PASS |
| weather 1 HTML | ValueError, 1 request, 0 files, 0 rows | `JSONDecodeError`, 1 request, `[]`, 0 | PASS |
| weather 2 truncated | ValueError, 1 request, 0 files, 0 rows | `JSONDecodeError`, 1 request, `[]`, 0 | PASS |
| weather 3 no hourly | `expected a list of 10 locations` | same text, 1 request, `[]`, 0 | PASS |
| weather 4 503 then 200 | success, 2 requests, file `d90fb536` | success, 2 requests, `open_meteo/2024-01-15.d90fb536.json.gz`, 1 | PASS |
| weather 5 429 Retry-After 2 | success, 2 requests, gap at least 2 s | success, 2 requests, gap 2.0 s, same file, 1 | PASS |
| D5 failed run_log row | one new row `failed` | `d5-fault ... failed`, baseline row still `published` | PASS |
| D5 run_failed alert | one `run_failed` alert with the ValueError | one row, `1 of 132 features failed parsing` naming both files | PASS |
| D5 core unchanged | count 66 and hash H0 before and after | 66 and `3a3b8ac4...0bfb06` before and after; control shows the hash moves when one magnitude changes (`839a9005...`) | PASS |
| D5 no new side rows | partition_hash 1, applied_file 1 | 1 and 1 before and after | PASS |

Overall: D2 PASS, D5 PASS. No source defect found; nothing reported as found_bug.

## Unexpected or worth the owner's attention
1. Backoff gap: expected "about 1 s", saw 1.46 s (quake) and 1.75 s (weather) after a 503. The configured wait is `wait_exponential_jitter(initial=1, max=30)`, so the first retry waits 1 s plus up to 1 s of jitter; my expected figure was too narrow, the behaviour is as configured. The 429 gaps were 2.0 s: `Retry-After` is honoured, not shortened.
2. The failed `ops.run_log` row records `rows_read = 0, rows_written = 0, rows_rejected = 0, rows_collapsed = 0, input_sha256 = null`. `PartitionJob.run` keeps the initial `Staged(0, 0, 0, None)` when `stage` raises, so the count of rejected features (1 of 132) and the input digest live only in the alert detail and the stderr warning (`quake feature us7000lxxq rejected: KeyError('updated')`). R19 asks only for a failed run_log row, so this meets it; an operator reading run_log alone cannot tell this failure from any other. Owner decision, not changed here.
3. Rerunning the faulted day is not self-healing by design: `QuakeJob.stage` reads every `usgs` file registered for the day, and raw is append-only, so the bad file keeps failing the day until it is dealt with. `docs/runbook.md` has no step for quarantining a bad raw file (I did not edit it). The drill did not try recovery.
4. A 200 response with a bad body is not retried (1 request in cases 1 to 3). That matches the retry predicate and the plan; it also means a maintenance page that returns 200 fails the day at once instead of waiting it out.
5. `.env` `WAREHOUSE_DSN` names host `postgres` (reachable only inside the compose network). Through `localhost:5433` the same credentials were refused for the `warehouse` role; I did not investigate and used the compose `psql` for the read-only `core.city` comparison. Migration 001 already seeds the same 10 cities, and the comparison showed the scratch rows equal the warehouse rows, so no re-seed ran.
6. Migrations were applied by hand with `python -m replay.migrate` on the scratch database only, as the task asked; L-007 (migrations are a deploy step) concerns the warehouse and was not touched.

## Limits
- One run per case. Outcomes are deterministic except the backoff jitter, so no spread was measured.
- No guard-removed control for the body check: that needs a source edit, which this task does not allow. The measures themselves were shown to read non-zero (cases 4 and 5 give 1 file and 1 row; the hash control moves).
- The drill covers land and the QuakeJob failure path only. Weather jobs, marts and Airflow-level retries were not run; the DAGs stayed paused and untouched.
- Scratch database `replay_drill` dropped (0 rows in `pg_database` afterwards); the scratch raw files were deleted; scripts and outputs remain under the scratchpad.

## Scripts (verbatim)

### server.py
```python
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

here = Path(__file__).parent
real = {"quake": (here / "quake_real.json").read_bytes(), "weather": (here / "weather_real.json").read_bytes()}
trunc = {"quake": (here / "quake_trunc.json").read_bytes(), "weather": (here / "weather_trunc.json").read_bytes()}
HTML = b"<!doctype html><html><body><h1>Scheduled maintenance</h1><p>Back soon.</p></body></html>"
NOFEATURES = b'{"type":"FeatureCollection"}'


def script(kind):
    return {
        "1": [(200, "text/html", HTML, {})],
        "2": [(200, "application/json", trunc[kind], {})],
        "3": [(200, "application/json", NOFEATURES, {})],
        "4": [(503, "text/plain", b"service unavailable", {}), (200, "application/json", real[kind], {})],
        "5": [(429, "text/plain", b"slow down", {"Retry-After": "2"}), (200, "application/json", real[kind], {})],
    }


SCRIPTS = {f"/{kind}/{n}": steps for kind in ("quake", "weather") for n, steps in script(kind).items()}
SEEN = {}
LOG = open(sys.argv[2], "a", buffering=1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        steps = SCRIPTS.get(path)
        n = SEEN[path] = SEEN.get(path, 0) + 1
        if steps is None:
            status, ctype, body, headers = 404, "text/plain", b"no script", {}
        else:
            status, ctype, body, headers = steps[min(n - 1, len(steps) - 1)]
        LOG.write(json.dumps({"t": round(time.time(), 3), "path": path, "n": n, "status": status,
                              "bytes": len(body), "ua": self.headers.get("User-Agent"),
                              "query": self.path.partition("?")[2][:90]}) + "\n")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
```

### d2_driver.py
```python
import json
import os
import shutil
import sys
import time
import traceback
from datetime import date

os.environ.pop("ALERT_WEBHOOK_URL", None)
os.environ["NO_PROXY"] = "127.0.0.1"
sys.path.insert(0, os.path.dirname(__file__))
from common import RAW, SCRATCH

import psycopg

from replay import jobs, sources
from replay.raw import RawStore

PORT = sys.argv[1]
LOG = sys.argv[2]
DS = date(2024, 1, 15)
conn = psycopg.connect(SCRATCH)
store = RawStore(RAW, conn)


def reset():
    for child in RAW.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    conn.execute("truncate raw.landed_file")
    conn.commit()


def requests_for(path):
    with open(LOG) as fh:
        return [json.loads(line) for line in fh if json.loads(line)["path"] == path]


def raw_files():
    return sorted(str(p.relative_to(RAW)) for p in RAW.rglob("*") if p.is_file())


for kind, land, attr, src in (
    ("quake", jobs.land_quakes, "QUAKE_URL", "usgs"),
    ("weather", jobs.land_weather, "WEATHER_URL", "open_meteo"),
):
    for n in "12345":
        path = f"/{kind}/{n}"
        reset()
        setattr(sources, attr, f"http://127.0.0.1:{PORT}{path}")
        started = time.monotonic()
        outcome = "success"
        try:
            landed = land(store, DS)
            outcome = f"success, landed {[f.path for f in landed]}"
        except Exception as exc:
            outcome = "".join(traceback.format_exception_only(type(exc), exc)).strip()[:300]
            tb = traceback.format_exc().strip().splitlines()
            frames = [ln.strip() for ln in tb if ln.lstrip().startswith("File ") and "replay-engine/src" in ln]
        wall = time.monotonic() - started
        reqs = requests_for(path)
        (count,) = conn.execute("select count(*) from raw.landed_file").fetchone()
        print(f"=== {kind} case {n}")
        print("outcome:", outcome)
        if outcome.startswith("success") is False:
            for fr in frames:
                print("  frame:", fr.replace("/home/user/Downloads/Vertical/replay-engine/", ""))
        print("server requests:", len(reqs), [(r["status"], r["bytes"]) for r in reqs])
        if len(reqs) > 1:
            print("gap between requests s:", round(reqs[1]["t"] - reqs[0]["t"], 2))
        print("user agent seen:", sorted({r["ua"] for r in reqs}))
        print("raw dir files:", raw_files())
        print("raw.landed_file count:", count)
        print("wall s:", round(wall, 2))
reset()
print("=== reset at end: raw dir files", raw_files())
```

### d5_driver.py
```python
import hashlib
import json
import os
import shutil
import sys
import traceback
from datetime import date

os.environ.pop("ALERT_WEBHOOK_URL", None)
sys.path.insert(0, os.path.dirname(__file__))
from common import RAW, SCRATCH

import psycopg

from replay.jobs import QuakeJob
from replay.raw import RawStore

DS = date(2024, 1, 15)
HERE = os.path.dirname(__file__)
conn = psycopg.connect(SCRATCH, autocommit=True)

for child in RAW.iterdir():
    shutil.rmtree(child) if child.is_dir() else child.unlink()
conn.execute(
    "truncate raw.landed_file, stage.quake_event, core.quake_event, ops.run_log, ops.alert,"
    " ops.partition_hash, ops.applied_file restart identity"
)

store = RawStore(RAW, conn)
job = QuakeJob(RAW)


def show(label):
    print(f"--- {label}")
    for title, query in (
        ("ops.run_log", "select dag_id, ds, run_id, try_number, status, rows_read, rows_written, rows_rejected,"
                        " rows_collapsed, left(input_sha256, 12) from ops.run_log order by logged_at, run_id"),
        ("ops.alert", "select dag_id, ds, run_id, check_name, violations, left(detail, 160) from ops.alert order by alert_id"),
        ("core.quake_event count for ds", "select count(*) from core.quake_event where ds = '2024-01-15'"),
        ("ops.quake_event_hash(ds)", "select row_count, hash from ops.quake_event_hash('2024-01-15')"),
        ("ops.partition_hash rows", "select count(*) from ops.partition_hash"),
        ("ops.applied_file rows", "select count(*) from ops.applied_file"),
        ("raw.landed_file", "select ds, left(sha256, 8), path from raw.landed_file order by sha256"),
    ):
        print(f"{title}:", conn.execute(query).fetchall())
    print("raw dir:", sorted(str(p.relative_to(RAW)) for p in RAW.rglob("*") if p.is_file()))


real = open(os.path.join(HERE, "quake_real.json"), "rb").read()
features = json.loads(real)["features"]
print("real file features:", len(features), "sha256", hashlib.sha256(real).hexdigest()[:8])

store.land("usgs", DS, real)
show("before baseline run (real file landed)")
try:
    result = job.run(conn, DS, "d5-baseline", 1)
    print("baseline run ok:", result.staged)
except Exception as exc:
    print("baseline run FAILED:", type(exc).__name__, exc)
show("after baseline run")

bad = real.replace(b'"updated":', b'"updated_x":', 1)
bad_features = json.loads(bad)["features"]
print("bad copy features:", len(bad_features), "features without 'updated':",
      sum(1 for f in bad_features if "updated" not in f["properties"]),
      "differing bytes vs real:", sum(a != b for a, b in zip(real, bad)) + abs(len(real) - len(bad)),
      "sha256", hashlib.sha256(bad).hexdigest()[:8])
store.land("usgs", DS, bad)
show("BEFORE fault run (both files landed, bad file not yet applied)")
try:
    job.run(conn, DS, "d5-fault", 1)
    print("fault run: NO EXCEPTION")
except Exception as exc:
    print("fault run raised:", type(exc).__name__, str(exc)[:400])
    frames = [ln.strip() for ln in traceback.format_exc().splitlines() if ln.lstrip().startswith("File ") and "replay-engine/src" in ln]
    for fr in frames:
        print("  frame:", fr.replace("/home/user/Downloads/Vertical/replay-engine/", ""))
show("AFTER fault run")
```

### d5_control.py
```python
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import SCRATCH

import psycopg

conn = psycopg.connect(SCRATCH)
q = "select row_count, hash from ops.quake_event_hash('2024-01-15')"
print("stage.quake_event rows for ds after the failed run:", conn.execute("select count(*) from stage.quake_event where ds = '2024-01-15'").fetchone())
print("hash now:", conn.execute(q).fetchone())
conn.execute("update core.quake_event set magnitude = magnitude + 0.1 where ds = '2024-01-15' and event_id = (select min(event_id) from core.quake_event where ds = '2024-01-15')")
print("hash after nudging one magnitude by 0.1 (control, scratch only):", conn.execute(q).fetchone())
conn.rollback()
print("hash after rollback:", conn.execute(q).fetchone())
```
