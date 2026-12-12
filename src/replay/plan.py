from dataclasses import dataclass
from datetime import date, timedelta

DOWNSTREAM = {
    "weather_hourly": ["daily_marts"],
    "quake_events": ["daily_marts"],
    "daily_marts": [],
}
UPSTREAM = {dag_id: [up for up, downs in DOWNSTREAM.items() if dag_id in downs] for dag_id in DOWNSTREAM}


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


def missing_upstream(
    dag_id: str, start: date, end: date, published: set[tuple[str, date]]
) -> dict[str, list[date]]:
    if len(UPSTREAM[dag_id]) < 2:
        return {}
    days = [start + timedelta(n) for n in range((end - start).days + 1)]
    missing = {up: [day for day in days if (up, day) not in published] for up in UPSTREAM[dag_id]}
    return {up: days for up, days in missing.items() if days}


def day_ranges(days: list[date]) -> str:
    runs: list[list[date]] = []
    for day in days:
        if runs and day - runs[-1][-1] == timedelta(1):
            runs[-1].append(day)
        else:
            runs.append([day])
    return ", ".join(str(run[0]) if len(run) == 1 else f"{run[0]}..{run[-1]}" for run in runs)
