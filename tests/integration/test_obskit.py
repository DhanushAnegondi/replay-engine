from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

from obskit import Monitor, TableSink

DS = date(2026, 12, 1)


def utc(day, hour):
    return datetime(2026, 12, day, hour, tzinfo=UTC)


@pytest.fixture
def obs(conn):
    conn.execute("create temp table obs (ds date, city text, temp numeric, seen_at timestamptz)")
    conn.execute(
        "insert into obs values"
        " ('2026-12-01', 'a', 1.0, '2026-12-01 10:00+00'),"
        " ('2026-12-01', 'b', null, '2026-12-01 11:00+00'),"
        " ('2026-12-01', null, null, '2026-12-01 12:00+00'),"
        " ('2026-12-02', null, null, '2026-12-02 09:00+00')"
    )
    return conn


def monitor(conn, *sinks):
    return Monitor(conn, "weather", DS, "r1", list(sinks))


def test_missing_values_counts_real_nulls_per_column(obs):
    res = monitor(obs).missing_values("obs", ["city", "temp"])
    assert (res.ok, res.observed, res.expected) == (False, 3, 0)
    assert res.detail == "city=1, temp=2"


def test_missing_values_respects_where(obs):
    res = monitor(obs).missing_values("obs", ["city", "temp"], where="ds = '2026-12-02'")
    assert (res.observed, res.detail) == (2, "city=1, temp=1")


def test_missing_values_passes_when_column_is_full(obs):
    res = monitor(obs).missing_values("obs", ["ds", "seen_at"])
    assert (res.ok, res.observed) == (True, 0)


def test_completeness_pass_and_fail(obs):
    m = monitor(obs)
    assert m.completeness("obs", 3).ok
    res = m.completeness("obs", 4)
    assert (res.ok, res.observed, res.expected) == (False, 3, 4)


def test_freshness_pass_and_fail(obs):
    m = monitor(obs)
    ok = m.freshness("obs", "seen_at", timedelta(hours=2), as_of=utc(2, 10))
    assert (ok.ok, ok.observed, ok.expected) == (True, 3600.0, 7200.0)
    late = m.freshness("obs", "seen_at", timedelta(hours=2), as_of=utc(2, 12))
    assert (late.ok, late.observed, late.expected) == (False, 10800.0, 7200.0)


def test_freshness_on_empty_table_fails_with_no_observation(obs):
    obs.execute("delete from obs")
    res = monitor(obs).freshness("obs", "seen_at", timedelta(hours=2), as_of=utc(2, 12))
    assert (res.ok, res.observed) == (False, None)


def test_volume_bounds(obs):
    m = monitor(obs)
    assert m.volume("obs", 3, 3).ok
    below = m.volume("obs", 4, 10)
    assert (below.ok, below.observed, below.expected) == (False, 3, 4)
    above = m.volume("obs", 0, 2)
    assert (above.ok, above.observed, above.expected) == (False, 3, 2)


def test_table_name_is_quoted_as_identifier(conn):
    conn.execute('create temp table "orders-2026" (ds date)')
    conn.execute("insert into \"orders-2026\" values ('2026-12-01')")
    assert monitor(conn).completeness("orders-2026", 1).ok


def test_schema_qualified_table(conn):
    res = monitor(conn).volume("core.city", 1, 1000, where="true")
    assert res.ok and res.observed > 0


def test_table_sink_writes_ops_alert_rows(obs, warehouse):
    with psycopg.connect(warehouse, autocommit=True) as sink_conn:
        m = monitor(obs, TableSink(sink_conn))
        failures = m.report(
            m.missing_values("obs", ["city", "temp"]),
            m.completeness("obs", 3),
            m.completeness("obs", 4),
        )
    assert len(failures) == 2
    rows = obs.execute(
        "select dag_id, ds, run_id, check_name, violations, detail from ops.alert order by alert_id"
    ).fetchall()
    assert rows == [
        ("weather", DS, "r1", "missing_values:obs", 3, "city=1, temp=2"),
        ("weather", DS, "r1", "completeness:obs", 1, "observed 3 rows, expected 4"),
    ]


def test_table_sink_refuses_a_transactional_connection(conn):
    with pytest.raises(ValueError, match="autocommit"):
        TableSink(conn)
