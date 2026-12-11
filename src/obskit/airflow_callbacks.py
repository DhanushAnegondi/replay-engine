from datetime import date
from typing import Any

from obskit.core import CheckResult, Monitor, connect_from_env, sinks_from_env


def task_failure_alert(context: dict[str, Any]) -> None:
    ti = context["task_instance"]
    exc = context.get("exception")
    detail = f"{type(exc).__name__}: {exc}"[:500] if exc else "task failed"
    result = CheckResult(f"task_failed:{ti.task_id}", False, 1, 0, detail)
    with connect_from_env() as conn:
        sinks = sinks_from_env(conn)
        Monitor(conn, ti.dag_id, date.fromisoformat(context["ds"]), context["run_id"], sinks).report(result)
