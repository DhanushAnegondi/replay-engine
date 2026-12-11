from datetime import date

import pytest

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
