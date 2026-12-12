import argparse
import json
import subprocess
import sys
import time
from datetime import date

from replay.plan import DOWNSTREAM, BackfillStep, plan

AIRFLOW = ["docker", "compose", "exec", "-T", "airflow-scheduler", "airflow"]
POLL_SECONDS = 15


def airflow(*args: str) -> str:
    done = subprocess.run([*AIRFLOW, *args], capture_output=True, text=True)
    if done.returncode != 0:
        print(f"airflow {' '.join(args)} exited {done.returncode}:\n{done.stderr[-2000:]}", file=sys.stderr)
        raise SystemExit(3)
    return done.stdout


def day_states(step: BackfillStep) -> dict[str, str]:
    out = airflow(
        "dags",
        "list-runs",
        step.dag_id,
        "-o",
        "json",
        "-s",
        step.start.isoformat(),
        "-e",
        step.end.isoformat(),
    )
    runs = [] if out.strip() == "No data found" else json.loads(out)
    return {run["logical_date"][:10]: run["state"] for run in sorted(runs, key=lambda run: run["run_after"])}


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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill a DAG, then each downstream DAG, one step at a time."
    )
    parser.add_argument("--dag", required=True, choices=sorted(DOWNSTREAM))
    parser.add_argument("--from", dest="start", required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="end", required=True, type=date.fromisoformat)
    parser.add_argument("--reprocess", choices=["none", "failed", "completed"], default="none")
    parser.add_argument("--replay", action="store_true", help="skip land; load reads landed raw files only")
    parser.add_argument(
        "--refetch", action="store_true", help="land calls the API again; new bytes land beside the old"
    )
    parser.add_argument("--max-active-runs", type=int, default=4)
    parser.add_argument("--no-downstream", action="store_true")
    parser.add_argument("--timeout-minutes", type=int, default=120)
    args = parser.parse_args()
    if args.refetch and args.replay:
        parser.error("--refetch calls the API, --replay must not")
    conf = {key: True for key in ("replay", "refetch") if getattr(args, key)}

    steps = plan(args.dag, args.start, args.end)
    for step in steps[:1] if args.no_downstream else steps:
        airflow("dags", "unpause", step.dag_id)
        command = [
            "backfill", "create", "--dag-id", step.dag_id,
            "--from-date", step.start.isoformat(), "--to-date", step.end.isoformat(),
            "--reprocess-behavior", args.reprocess, "--max-active-runs", str(args.max_active_runs),
        ]  # fmt: skip
        if conf:
            command += ["--dag-run-conf", json.dumps(conf)]
        airflow(*command)
        states = wait(step, args.timeout_minutes * 60)
        label = f"{step.dag_id} {step.start}..{step.end}"
        if states is None:
            print(f"{label}: timed out after {args.timeout_minutes} min, runs still queued or running")
            return 2
        failed = sorted(day for day, state in states.items() if state != "success")
        print(f"{label}: {len(states) - len(failed)} success, {len(failed)} failed {failed}")
        if failed:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
