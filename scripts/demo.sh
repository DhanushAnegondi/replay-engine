#!/usr/bin/env bash
# Live walkthrough on the running stack (`docker compose up -d --wait`): rerun, then replay, 3 days of weather_hourly.
# Needs the 2024-01-01..03-31 backfill from docs/evidence/M3.1 already in the warehouse. Pauses all DAGs on exit.
set -euo pipefail
cd "$(dirname "$0")/.."
unset WAREHOUSE_DSN

FROM=2024-02-10
TO=2024-02-12

psql() { docker compose exec -T postgres psql -U warehouse -d warehouse -v ON_ERROR_STOP=1 "$@"; }
pause_all() {
  echo "== 6. pause all DAGs"
  for dag in weather_hourly quake_events daily_marts; do
    docker compose exec -T airflow-scheduler airflow dags pause "$dag" >/dev/null 2>&1 || true
  done
  docker compose exec -T airflow-scheduler airflow dags list -o plain 2>/dev/null | awk '{print $1, "is_paused=" $4}' | grep -E '^(weather_hourly|quake_events|daily_marts)'
}
trap pause_all EXIT

state() {
  echo "-- snapshot hashes (docs/evidence/M3.1/snapshot.sql)"
  psql < docs/evidence/M3.1/snapshot.sql
  echo "-- rerun_hash_mismatch"
  psql -At -c "select count(*) from ops.rerun_hash_mismatch"
  echo "-- core.weather_hourly passes and distinct hashes, $FROM..$TO"
  psql -c "select ds, count(*) as passes, count(distinct hash) as distinct_hashes from ops.partition_hash where table_name = 'core.weather_hourly' and ds between '$FROM' and '$TO' group by ds order by ds"
  echo "-- raw.landed_file rows"
  psql -At -c "select count(*) from raw.landed_file"
}

echo "rev $(git rev-parse --short HEAD) $(date -u +%FT%TZ)"
echo "== 1. before"
state

echo "== 2. rerun: uv run python scripts/backfill.py --dag weather_hourly --from $FROM --to $TO --reprocess completed"
uv run python scripts/backfill.py --dag weather_hourly --from "$FROM" --to "$TO" --reprocess completed
echo "== 3. after rerun"
state

echo "== 4. replay: uv run python scripts/backfill.py --dag weather_hourly --from $FROM --to $TO --replay --reprocess completed"
uv run python scripts/backfill.py --dag weather_hourly --from "$FROM" --to "$TO" --replay --reprocess completed
echo "== 5. after replay"
state
echo "-- land task state of the replay runs (airflow metadata): expect skipped"
docker compose exec -T postgres psql -U airflow -d airflow -c "select ti.run_id, ti.try_number, ti.state from (select distinct on (ti.run_id) ti.run_id, ti.try_number, ti.state from task_instance ti join dag_run dr on dr.dag_id = ti.dag_id and dr.run_id = ti.run_id where ti.dag_id = 'weather_hourly' and ti.task_id = 'land' and dr.run_type = 'backfill' and dr.logical_date between '$FROM' and '$TO' order by ti.run_id, ti.try_number desc) ti order by ti.run_id"

