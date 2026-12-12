import psycopg
import pytest


def test_migrations_seed_ten_cities(conn):
    assert conn.execute("select count(*) from core.city").fetchone() == (10,)


def test_weather_hash_ignores_session_datestyle(conn):
    conn.execute("insert into core.weather_hourly values (1, '2024-01-01 05:00', default, 1.5, 0.0, 3.2, 80)")
    iso = conn.execute("select ops.weather_hourly_hash('2024-01-01')").fetchone()
    assert iso[0] is not None
    conn.execute("set datestyle = 'SQL, DMY'")
    assert conn.execute("select ops.weather_hourly_hash('2024-01-01')").fetchone() == iso


QUAKE_INSERT = (
    "insert into core.quake_event (event_id, updated_ms, origin_ts_utc, magnitude, mag_type,"
    " latitude, longitude, depth_km, status, row_sha256)"
    " values ('e', 1, '2024-01-01', 4.5, %s, 0, 0, 5, %s, '\\x00')"
)


def test_core_quake_event_takes_a_deleted_event_without_mag_type(conn):
    conn.execute(QUAKE_INSERT, (None, "deleted"))
    assert conn.execute("select status, mag_type from core.quake_event").fetchone() == ("deleted", None)


@pytest.mark.parametrize(("mag_type", "status"), [(None, "reviewed"), ("ml", "rumoured")])
def test_core_quake_event_refuses_a_live_event_without_mag_type_and_an_unknown_status(conn, mag_type, status):
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute(QUAKE_INSERT, (mag_type, status))
