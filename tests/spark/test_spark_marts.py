import os
from datetime import date
from decimal import Decimal as D

import psycopg
import pytest

from replay.spark_marts import build

DAY = date(1999, 1, 1)
QUAKE_FREE_DAY = date(1999, 1, 2)
OTHER_DAY = date(1999, 1, 3)
TEST_DAYS = [DAY, QUAKE_FREE_DAY, OTHER_DAY]

TABLES = ["core.weather_hourly", "core.quake_event", "stage.weather_daily", "stage.quake_daily"]


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["WAREHOUSE_DSN"], autocommit=True) as c:
        _clean(c)
        yield c
        _clean(c)


def _clean(c):
    for table in TABLES:
        c.execute(f"delete from {table} where ds = any(%s)", (TEST_DAYS,))


def _weather(c, city_id, day, rows):
    for hour, (temp, precip, wind) in enumerate(rows):
        c.execute(
            "insert into core.weather_hourly (city_id, ts_utc, temperature_2m, precipitation,"
            " wind_speed_10m, relative_humidity_2m) values (%s, %s::date + %s * interval '1 hour',"
            " %s, %s, %s, 50)",
            (city_id, day, hour, temp, precip, wind),
        )


def _quake(c, event_id, day, magnitude, status):
    c.execute(
        "insert into core.quake_event (event_id, updated_ms, origin_ts_utc, magnitude, mag_type,"
        " latitude, longitude, depth_km, status, row_sha256) values (%s, 1, %s::date + interval"
        " '1 hour', %s, 'ml', 0, 0, 10, %s, '\\x00')",
        (event_id, day, magnitude, status),
    )


def _stage(c, table, columns):
    return set(c.execute(f"select {columns} from {table} where ds = %s", (DAY,)).fetchall())


def test_weather_daily_aggregates_per_city(conn):
    _weather(conn, 1, DAY, [(10.0, 0.0, 5.0), (12.5, 1.3, 7.5), (11.0, 0.4, 6.2)])
    _weather(conn, 2, DAY, [(-5.5, 0.0, 1.0), (-4.0, 0.0, 2.0)])
    _weather(conn, 3, DAY, [(0.1, 0, 0)] * 7 + [(0.3, 0, 0)])
    _weather(conn, 1, OTHER_DAY, [(59.0, 9.9, 9.9)])

    written = build(DAY)

    assert written == {"weather_daily": 3, "quake_daily": 0}
    assert _stage(
        conn, "stage.weather_daily", "city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max"
    ) == {
        (1, 3, D("10.0"), D("12.5"), D("11.17"), D("1.7"), D("7.5")),
        (2, 2, D("-5.5"), D("-4.0"), D("-4.75"), D("0.0"), D("2.0")),
        (3, 8, D("0.1"), D("0.3"), D("0.13"), D("0.0"), D("0.0")),
    }


def test_quake_daily_counts_and_max(conn):
    _quake(conn, "a", DAY, 4.5, "reviewed")
    _quake(conn, "b", DAY, 5.123, "automatic")
    _quake(conn, "c", DAY, 2.0, "reviewed")
    _quake(conn, "d", OTHER_DAY, 8.0, "reviewed")

    written = build(DAY)

    assert written == {"weather_daily": 0, "quake_daily": 1}
    assert _stage(conn, "stage.quake_daily", "events, reviewed_events, max_magnitude") == {(3, 2, D("5.123"))}


def test_quake_daily_leaves_deleted_events_out_of_every_measure(conn):
    _quake(conn, "a", DAY, 4.5, "reviewed")
    _quake(conn, "b", DAY, 5.123, "automatic")
    _quake(conn, "gone", DAY, 9.0, "deleted")

    written = build(DAY)

    assert written == {"weather_daily": 0, "quake_daily": 1}
    assert _stage(conn, "stage.quake_daily", "events, reviewed_events, max_magnitude") == {(2, 1, D("5.123"))}


def test_quake_day_of_only_deleted_events_writes_no_mart_row(conn):
    _quake(conn, "gone", DAY, 9.0, "deleted")

    assert build(DAY) == {"weather_daily": 0, "quake_daily": 0}


def test_quake_free_day_writes_no_rows(conn):
    _quake(conn, "d", OTHER_DAY, 8.0, "reviewed")

    written = build(QUAKE_FREE_DAY)

    assert written == {"weather_daily": 0, "quake_daily": 0}
    assert conn.execute(
        "select count(*) from stage.quake_daily where ds = %s", (QUAKE_FREE_DAY,)
    ).fetchone() == (0,)
