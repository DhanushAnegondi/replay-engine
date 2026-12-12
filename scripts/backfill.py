import argparse
import json
import os
import subprocess
import sys
import time
from datetime import date

import psycopg
from psycopg import sql

from replay.plan import DOWNSTREAM, UPSTREAM, BackfillStep, day_ranges, missing_upstream, plan

COMPOSE = ["docker", "compose", "exec", "-T"]
AIRFLOW = [*COMPOSE, "airflow-scheduler", "airflow"]
PSQL = [*COMPOSE, "postgres", "psql", "-U", "warehouse", "-d", "warehouse", "-At", "-F", "|", "-c"]
POLL_SECONDS = 15


def call(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True)


def checked(done: subprocess.CompletedProcess[str]) -> str:
    if done.returncode != 0:
        print(f"{' '.join(done.args)} exited {done.returncode}:\n{done.stderr[-2000:]}", file=sys.stderr)
        raise SystemExit(3)
    return done.stdout


def airflow(*args: str) -> str:
    return checked(call([*AIRFLOW, *args]))


def published_days(dag_ids: list[str], start: date, end: date) -> set[tuple[str, date]]:
    query = sql.SQL(
        "select distinct dag_id, ds::text from ops.run_log"
        " where status = 'published' and dag_id = any({}) and ds between {} and {}"
    ).format(sql.Literal(dag_ids), sql.Literal(start), sql.Literal(end))
    if dsn := os.environ.get("WAREHOUSE_DSN"):
        with psycopg.connect(dsn) as conn:
            rows = conn.execute(query).fetchall()
    else:
        rows = [line.split("|") for line in checked(call([*PSQL, query.as_string()])).splitlines()]
    return {(dag_id, date.fromisoformat(ds)) for dag_id, ds in rows}


def upstream_gaps(step: BackfillStep, skip: set[str]) -> bool:
    upstreams = [up for up in UPSTREAM[step.dag_id] if up not in skip]
    if not upstreams:
        return False
    published = published_days(upstreams, step.start, step.end)
    missing = missing_upstream(step.dag_id, step.start, step.end, published)
    gaps = {up: days for up, days in missing.items() if up in upstreams}
    for up, days in gaps.items():
        print(f"{step.dag_id} {step.start}..{step.end}: {up} not published on {day_ranges(days)}")
    return bool(gaps)


def reprocess_behavior(step_index: int, requested: str) -> str:
    return requested if step_index == 0 else "completed"


def list_runs(step: BackfillStep, *flags: str) -> list[dict[str, str]]:
    out = airflow(
        "dags", "list-runs", step.dag_id, "-o", "json",
        "-s", step.start.isoformat(), "-e", step.end.isoformat(), *flags,
    )  # fmt: skip
    return [] if out.strip() == "No data found" else json.loads(out)


def backfill_day_states(runs: list[dict[str, str]], non_backfill: list[dict[str, str]]) -> dict[str, str]:
    others = {run["run_id"] for run in non_backfill}
    ours = [run for run in runs if run["run_id"] not in others]
    ours.sort(key=lambda run: (run["run_after"], run["start_date"] or "~", run["run_id"]))
    return {run["logical_date"][:10]: run["state"] for run in ours}


def day_states(step: BackfillStep) -> dict[str, str]:
    return backfill_day_states(list_runs(step), list_runs(step, "--no-backfill"))


def wait(step: BackfillStep, timeout_s: int) -> dict[str, str] | None:
    days = (step.end - step.start).days + 1
    deadline = time.monotonic() + timeout_s
    while True:
        states = day_states(step)
        if len(states) == days and set(states.values()) <= {"success", "failed"}:
            return states
        if time.monotonic() > deadline:
            return None
        time.sleep(POLL_SECONDS)


def already_running(done: subprocess.CompletedProcess[str]) -> bool:
    return done.returncode != 0 and "AlreadyRunningBackfill" in done.stderr


def create_backfill(args: list[str], timeout_s: int) -> bool:
    deadline = time.monotonic() + timeout_s
    while already_running(done := call([*AIRFLOW, *args])):
        if time.monotonic() > deadline:
            return False
        time.sleep(POLL_SECONDS)
    checked(done)
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backfill a DAG, then each downstream DAG, one step at a time."
    )
    parser.add_argument("--dag", required=True, choices=sorted(DOWNSTREAM))
    parser.add_argument("--from", dest="start", required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="end", required=True, type=date.fromisoformat)
    parser.add_argument(
        "--reprocess",
        choices=["none", "failed", "completed"],
        help="root DAG only; default none, completed with --replay/--refetch; downstream always completed",
    )
    parser.add_argument("--replay", action="store_true", help="land from disk only, never fetch")
    parser.add_argument(
        "--refetch", action="store_true", help="land calls the API again; new bytes land beside the old"
    )
    parser.add_argument("--max-active-runs", type=int, default=2)
    parser.add_argument("--no-downstream", action="store_true")
    parser.add_argument("--timeout-minutes", type=int, default=120)
    args = parser.parse_args()
    if args.refetch and args.replay:
        parser.error("--refetch calls the API, --replay must not")
    return args


def main() -> int:
    args = parse_args()
    conf = {key: True for key in ("replay", "refetch") if getattr(args, key)}
    timeout_s = args.timeout_minutes * 60
    requested = args.reprocess or ("completed" if conf else "none")

    steps = plan(args.dag, args.start, args.end)[: 1 if args.no_downstream else None]
    planned = {step.dag_id for step in steps}
    if any(upstream_gaps(step, skip=planned) for step in steps):
        return 1
    for index, step in enumerate(steps):
        label = f"{step.dag_id} {step.start}..{step.end}"
        if upstream_gaps(step, skip=set()):
            return 1
        was_paused = any(
            row["is_paused"] for row in json.loads(airflow("dags", "unpause", step.dag_id, "-o", "json"))
        )
        command = [
            "backfill", "create", "--dag-id", step.dag_id,
            "--from-date", step.start.isoformat(), "--to-date", step.end.isoformat(),
            "--reprocess-behavior", reprocess_behavior(index, requested),
            "--max-active-runs", str(args.max_active_runs),
        ]  # fmt: skip
        if conf:
            command += ["--dag-run-conf", json.dumps(conf)]
        if not create_backfill(command, timeout_s):
            print(f"{label}: another backfill still active after {args.timeout_minutes} min")
            return 2
        states = wait(step, timeout_s)
        if states is None:
            print(f"{label}: timed out after {args.timeout_minutes} min, runs still queued or running")
            return 2
        if was_paused:
            airflow("dags", "pause", step.dag_id)
        failed = sorted(day for day, state in states.items() if state != "success")
        print(f"{label}: {len(states) - len(failed)} success, {len(failed)} failed {failed}")
        if failed:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
