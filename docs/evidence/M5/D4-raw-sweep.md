# D4: raw integrity sweep (read-only)

## Objective
Re-verify every registered raw file against its recorded sha256 using the project's own `RawStore.read`, and reconcile `raw.landed_file` against `data/raw` in both directions. Nothing is written: the connection is set read-only and the script only selects and reads files.

## Expected (written before running)
- rows checked = 186 (plan: 91 open_meteo + 91 usgs from the M3.1 backfill, plus the extra files from the 2024-01-15 `dags test`, reruns and the replay drills; the plan states 186).
- errors = 0.
- files on disk under data/raw not registered = 0; registered rows with no file = 0.
- sha256 manifest: distinct sha256 per source equals row count per source (primary key is source, ds, sha256); the two sources sum to 186.
- bytes_gz recorded equals on-disk size for all rows (extra check, 0 mismatches).

## Commands
Script (kept in scratchpad, piped on stdin; read-only connection, `RawStore.read` per row, set comparison of registered paths vs files on disk):
```
docker compose exec -T airflow-scheduler python - < $SCRATCH/m5/d4_sweep.py
```
Script source:
```python
import os
from pathlib import Path

from replay.db import connect
from replay.raw import LandedFile, RawIntegrityError, RawStore

root = Path(os.environ["RAW_DATA_PATH"])
conn = connect(os.environ["WAREHOUSE_DSN"])
conn.read_only = True
store = RawStore(root, conn)
rows = conn.execute(
    "select source, ds, sha256, path, bytes_gz from raw.landed_file order by source, ds, sha256"
).fetchall()
checked = 0
errors = []
size_mismatch = []
per_source = {}
for row in rows:
    landed = LandedFile(*row)
    checked += 1
    try:
        store.read(landed)
    except RawIntegrityError as err:
        errors.append(str(err))
    if (root / landed.path).exists() and (root / landed.path).stat().st_size != landed.bytes_gz:
        size_mismatch.append(landed.path)
    per_source.setdefault(landed.source, set()).add(landed.sha256)
registered = {r[3] for r in rows}
on_disk = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
missing = sorted(p for p in registered if not (root / p).is_file())
unregistered = sorted(on_disk - registered)
print("rows_checked", checked)
print("errors", len(errors), errors[:5])
print("registered_rows_with_no_file", len(missing), missing[:5])
print("files_on_disk_unregistered", len(unregistered), unregistered[:5])
print("files_on_disk_total", len(on_disk))
print("bytes_gz_mismatch", len(size_mismatch), size_mismatch[:5])
for source in sorted(per_source):
    n = sum(1 for r in rows if r[0] == source)
    print("manifest", source, "rows", n, "distinct_sha256", len(per_source[source]))
conn.rollback()
```

## Output (verbatim, exit 0)
```
rows_checked 186
errors 0 []
registered_rows_with_no_file 0 []
files_on_disk_unregistered 0 []
files_on_disk_total 186
bytes_gz_mismatch 0 []
manifest open_meteo rows 93 distinct_sha256 93
manifest usgs rows 93 distinct_sha256 93
```

## Negative control (proves the sweep can fail)
On a throwaway copy of the raw dir inside the scheduler container (`/tmp/d4ctl`, deleted afterwards; real `data/raw` untouched): one usgs file had a byte overwritten, one open_meteo file removed, one stray file added. Same script with `RAW_DATA_PATH=/tmp/d4ctl`.
```
corrupted 2024-01-01.725d482f.json.gz
rows_checked 186
errors 2 ['open_meteo/2024-01-01.57354f3d.json.gz: unreadable', 'usgs/2024-01-01.725d482f.json.gz: unreadable']
registered_rows_with_no_file 1 ['open_meteo/2024-01-01.57354f3d.json.gz']
files_on_disk_unregistered 1 ['usgs/stray.json.gz']
files_on_disk_total 186
bytes_gz_mismatch 0 []
manifest open_meteo rows 93 distinct_sha256 93
manifest usgs rows 93 distinct_sha256 93
```
After cleanup `raw.landed_file` still holds 186 rows and the real raw dir is unchanged (the first sweep was run before the control; no write path touches it).

## Verdict: PASS
- rows checked 186 (matches plan), errors 0, unregistered files 0, registered rows with no file 0, bytes_gz mismatches 0.
- Manifest: open_meteo 93 rows / 93 distinct sha256; usgs 93 rows / 93 distinct sha256.
- Control detected all three injected faults (2 errors, 1 missing, 1 unregistered).

## Unexpected
- M3.1 evidence expected 91 + 91 files from the backfill; the warehouse holds 93 per source. The 2 extra per source were not traced here (suspected: earlier test and rerun landings; unverified). Totals still match the plan figure of 186.
- `RawStore.read` raises `RawIntegrityError` with message "unreadable" for a corrupted gzip body; "content does not match its sha256" is only reached when the gzip is valid but the bytes differ (not exercised by this control).
