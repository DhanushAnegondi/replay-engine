def test_migrations_seed_ten_cities(conn):
    assert conn.execute("select count(*) from core.city").fetchone() == (10,)


def test_weather_hash_ignores_session_datestyle(conn):
    conn.execute("insert into core.weather_hourly values (1, '2024-01-01 05:00', default, 1.5, 0.0, 3.2, 80)")
    iso = conn.execute("select ops.weather_hourly_hash('2024-01-01')").fetchone()
    assert iso[0] is not None
    conn.execute("set datestyle = 'SQL, DMY'")
    assert conn.execute("select ops.weather_hourly_hash('2024-01-01')").fetchone() == iso
