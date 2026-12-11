from dataclasses import dataclass
from datetime import date

DOWNSTREAM = {
    "weather_hourly": ["daily_marts"],
    "quake_events": ["daily_marts"],
    "daily_marts": [],
}


@dataclass(frozen=True)
class BackfillStep:
    dag_id: str
    start: date
    end: date


def plan(root_dag: str, start: date, end: date) -> list[BackfillStep]:
    if root_dag not in DOWNSTREAM:
        raise ValueError(f"unknown dag {root_dag!r}, expected one of {sorted(DOWNSTREAM)}")
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    order = [root_dag]
    for dag_id in order:
        order += [child for child in DOWNSTREAM[dag_id] if child not in order]
    return [BackfillStep(dag_id, start, end) for dag_id in order]
