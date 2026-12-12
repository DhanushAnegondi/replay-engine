from datetime import date, timedelta

import pytest

from replay import plan as plan_module
from replay.plan import BackfillStep, plan

JAN1, MAR31 = date(2024, 1, 1), date(2024, 3, 31)


def test_weather_backfill_then_marts_over_the_same_days():
    assert plan("weather_hourly", JAN1, MAR31) == [
        BackfillStep("weather_hourly", JAN1, MAR31),
        BackfillStep("daily_marts", JAN1, MAR31),
    ]


def test_quake_backfill_then_marts_over_the_same_days():
    assert plan("quake_events", JAN1, JAN1) == [
        BackfillStep("quake_events", JAN1, JAN1),
        BackfillStep("daily_marts", JAN1, JAN1),
    ]


def test_marts_have_no_downstream():
    assert plan("daily_marts", JAN1, MAR31) == [BackfillStep("daily_marts", JAN1, MAR31)]


def test_unknown_dag_is_refused():
    with pytest.raises(ValueError, match="unknown dag"):
        plan("weather_daily", JAN1, MAR31)


def test_reversed_range_is_refused():
    with pytest.raises(ValueError, match="after"):
        plan("weather_hourly", MAR31, JAN1)


def test_marts_wait_on_both_cores_and_cores_on_nothing():
    assert sorted(plan_module.UPSTREAM["daily_marts"]) == ["quake_events", "weather_hourly"]
    assert plan_module.UPSTREAM["weather_hourly"] == plan_module.UPSTREAM["quake_events"] == []


def test_marts_gate_names_each_upstream_and_its_unpublished_days():
    published = {("weather_hourly", JAN1 + timedelta(n)) for n in range(5)}
    published |= {("quake_events", JAN1), ("quake_events", JAN1 + timedelta(3))}
    assert plan_module.missing_upstream("daily_marts", JAN1, JAN1 + timedelta(4), published) == {
        "quake_events": [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 5)],
    }


def test_marts_gate_passes_when_every_upstream_day_is_published():
    published = {(dag, JAN1) for dag in ("weather_hourly", "quake_events")}
    assert plan_module.missing_upstream("daily_marts", JAN1, JAN1, published) == {}


def test_single_upstream_or_root_dags_are_not_gated():
    assert plan_module.missing_upstream("weather_hourly", JAN1, MAR31, set()) == {}


def test_missing_days_print_as_compressed_ranges():
    days = [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4), date(2024, 1, 7), date(2024, 2, 1)]
    assert plan_module.day_ranges(days) == "2024-01-02..2024-01-04, 2024-01-07, 2024-02-01"
