from datetime import date

import pytest

from dqkit import Violation, run_checks

DS = date(2024, 1, 1)
OTHER_DS = date(2024, 1, 2)


@pytest.fixture(autouse=True)
def default_checks_path(monkeypatch):
    monkeypatch.delenv("DQ_CHECKS_PATH", raising=False)


def counts(conn, table, ds=DS):
    return {v.check: v.rows for v in run_checks(conn, table, ds)}


def load_weather_day(conn, ds=DS):
    conn.execute(
        "insert into stage.weather_hourly"
        " select %(ds)s::date, c.city_id, %(ds)s::date + make_interval(hours => h), 10.0, 0.0, 5.0, 50"
        " from core.city c, generate_series(0, 23) h",
        {"ds": ds},
    )


def insert_quake(
    conn,
    event_id,
    origin="2024-01-01 12:00",
    magnitude="4.5",
    mag_type="ml",
    latitude="10",
    longitude="20",
    depth="5",
    status="reviewed",
    ds=DS,
):
    conn.execute(
        "insert into stage.quake_event (ds, event_id, updated_ms, origin_ts_utc, magnitude, mag_type,"
        " place, latitude, longitude, depth_km, status, row_sha256)"
        " values (%s, %s, 1, %s, %s, %s, null, %s, %s, %s, %s, '\\x00')",
        (ds, event_id, origin, magnitude, mag_type, latitude, longitude, depth, status),
    )


def load_core_weather(conn, ds=DS):
    conn.execute(
        "insert into core.weather_hourly (city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m,"
        " relative_humidity_2m) select city_id, %(ds)s::date, 10.0, city_id * 0.5, 5.0, 50 from core.city",
        {"ds": ds},
    )


def load_core_temps(conn, city_id, temps, ds=DS):
    for hour, temp in enumerate(temps):
        conn.execute(
            "insert into core.weather_hourly (city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m,"
            " relative_humidity_2m) values (%s, %s::date + make_interval(hours => %s), %s, 0, 5, 50)",
            (city_id, ds, hour, temp),
        )


def load_stage_weather_daily(conn, ds=DS):
    conn.execute(
        "insert into stage.weather_daily"
        " select %(ds)s::date, city_id, 1, 10.0, 10.0, 10.0, city_id * 0.5, 5.0 from core.city",
        {"ds": ds},
    )


def load_core_quakes(conn, n, ds=DS):
    for i in range(n):
        conn.execute(
            "insert into core.quake_event (event_id, updated_ms, origin_ts_utc, magnitude, mag_type,"
            " latitude, longitude, depth_km, status, row_sha256)"
            " values (%s, 1, %s, 4.5, 'ml', 10, 20, 5, 'reviewed', '\\x00')",
            (f"{ds}:{i}", f"{ds} 12:00"),
        )


def test_run_checks_runs_sorted_files_and_caps_sample(conn, tmp_path):
    folder = tmp_path / "stage.weather_hourly"
    folder.mkdir()
    (folder / "b_seven.sql").write_text("select n from generate_series(1, 7) n")
    (folder / "a_clean.sql").write_text("select 1 where %(ds)s::date is null")
    (folder / "c_ds.sql").write_text("select %(ds)s::date as ds")
    found = run_checks(conn, "stage.weather_hourly", DS, checks_path=tmp_path)
    assert found == [
        Violation("b_seven", 7, [(1,), (2,), (3,), (4,), (5,)]),
        Violation("c_ds", 1, [(DS,)]),
    ]


def test_run_checks_unknown_table_raises(conn):
    with pytest.raises(FileNotFoundError):
        run_checks(conn, "stage.nope", DS)


def test_run_checks_folder_without_sql_files_raises(conn, tmp_path):
    (tmp_path / "stage.weather_hourly").mkdir()
    (tmp_path / "stage.weather_hourly" / "notes.txt").write_text("not a check")
    with pytest.raises(FileNotFoundError, match="no checks"):
        run_checks(conn, "stage.weather_hourly", DS, checks_path=tmp_path)


def test_dq_checks_path_env_is_honoured(conn, tmp_path, monkeypatch):
    folder = tmp_path / "stage.weather_hourly"
    folder.mkdir()
    (folder / "only_check.sql").write_text("select 1 as x")
    monkeypatch.setenv("DQ_CHECKS_PATH", str(tmp_path))
    assert run_checks(conn, "stage.weather_hourly", DS) == [Violation("only_check", 1, [(1,)])]


def test_weather_clean_day_passes_every_check(conn):
    load_weather_day(conn)
    assert run_checks(conn, "stage.weather_hourly", DS) == []


def test_weather_completeness_empty_day_flags_all_cities_and_total(conn):
    assert counts(conn, "stage.weather_hourly") == {"completeness": 11}


def test_weather_completeness_missing_hour_flags_city_and_total(conn):
    load_weather_day(conn)
    conn.execute("delete from stage.weather_hourly where city_id = 3 and ts_utc = '2024-01-01 05:00'")
    assert counts(conn, "stage.weather_hourly") == {"completeness": 2}


def test_weather_completeness_expected_rows_follow_core_city_count(conn):
    load_weather_day(conn)
    conn.execute("insert into core.city values (11, 'Test', 'XX', 0, 0)")
    try:
        assert counts(conn, "stage.weather_hourly") == {"completeness": 2}
    finally:
        conn.rollback()


def test_weather_completeness_row_on_next_day_flags_total_and_stray(conn):
    load_weather_day(conn)
    conn.execute("insert into stage.weather_hourly values (%s, 1, '2024-01-02 00:00', 10, 0, 5, 50)", (DS,))
    assert counts(conn, "stage.weather_hourly") == {"completeness": 2}


def test_weather_completeness_duplicate_hour_flags_total_only(conn):
    load_weather_day(conn)
    conn.execute("insert into stage.weather_hourly values (%s, 1, '2024-01-01 00:00', 10, 0, 5, 50)", (DS,))
    assert counts(conn, "stage.weather_hourly") == {"completeness": 1, "key_unique": 1}


def test_weather_other_ds_is_ignored(conn):
    load_weather_day(conn)
    load_weather_day(conn, OTHER_DS)
    conn.execute("update stage.weather_hourly set temperature_2m = null where ds = %s", (OTHER_DS,))
    assert run_checks(conn, "stage.weather_hourly", DS) == []


def test_weather_key_unique_counts_each_duplicated_key_once(conn):
    load_weather_day(conn)
    for city, hour in [(1, "00"), (1, "00"), (2, "07")]:
        conn.execute(
            "insert into stage.weather_hourly values (%s, %s, %s, 10, 0, 5, 50)",
            (DS, city, f"2024-01-01 {hour}:00"),
        )
    assert counts(conn, "stage.weather_hourly")["key_unique"] == 2


def test_weather_not_null_flags_each_row_with_a_null_once(conn):
    load_weather_day(conn)
    conn.execute(
        "update stage.weather_hourly set temperature_2m = null, wind_speed_10m = null"
        " where city_id = 1 and ts_utc = '2024-01-01 01:00'"
    )
    conn.execute(
        "update stage.weather_hourly set ts_utc = null where city_id = 2 and ts_utc = '2024-01-01 02:00'"
    )
    conn.execute(
        "update stage.weather_hourly set city_id = null where city_id = 3 and ts_utc = '2024-01-01 03:00'"
    )
    assert counts(conn, "stage.weather_hourly")["not_null"] == 3


def test_weather_range_accepts_the_bounds(conn):
    load_weather_day(conn)
    conn.execute(
        "update stage.weather_hourly set temperature_2m = -90, relative_humidity_2m = 0"
        " where city_id = 1 and ts_utc = '2024-01-01 00:00'"
    )
    conn.execute(
        "update stage.weather_hourly set temperature_2m = 60, relative_humidity_2m = 100"
        " where city_id = 1 and ts_utc = '2024-01-01 01:00'"
    )
    assert run_checks(conn, "stage.weather_hourly", DS) == []


def test_weather_range_counts_one_row_per_violating_row(conn):
    load_weather_day(conn)
    updates = [
        ("temperature_2m", 61),
        ("temperature_2m", -91),
        ("precipitation", -1),
        ("wind_speed_10m", -1),
        ("relative_humidity_2m", 101),
    ]
    for hour, (column, bad) in enumerate(updates):
        conn.execute(
            f"update stage.weather_hourly set {column} = %s where city_id = 4 and ts_utc = %s",
            (bad, f"2024-01-01 {hour:02d}:00"),
        )
    assert counts(conn, "stage.weather_hourly") == {"range": 5}


def test_quake_clean_day_passes_including_window_edges_and_other_ds_noise(conn):
    insert_quake(conn, "a", origin="2024-01-01 00:00:00")
    insert_quake(conn, "b", origin="2024-01-01 23:59:59.999999", magnitude="-2", status="automatic")
    insert_quake(conn, "c", magnitude="10")
    insert_quake(conn, "bad_other_day", origin="2030-01-01", magnitude="99", status="x", ds=OTHER_DS)
    assert run_checks(conn, "stage.quake_event", DS) == []


def test_quake_empty_day_is_not_a_violation(conn):
    assert run_checks(conn, "stage.quake_event", DS) == []


def test_quake_in_window_flags_end_exclusive_and_before_start(conn):
    insert_quake(conn, "ok")
    insert_quake(conn, "next_day_midnight", origin="2024-01-02 00:00:00")
    insert_quake(conn, "prev_day", origin="2023-12-31 23:59:59")
    assert counts(conn, "stage.quake_event") == {"in_window": 2}


def test_quake_valid_row_counts_each_bad_row_once(conn):
    insert_quake(conn, "ok")
    insert_quake(conn, "mag_high", magnitude="10.1")
    insert_quake(conn, "mag_low", magnitude="-2.1")
    insert_quake(conn, "bad_status", status="rumoured")
    insert_quake(conn, "two_nulls", magnitude=None, status=None)
    insert_quake(conn, "no_type", mag_type=None)
    insert_quake(conn, "no_depth", depth=None)
    insert_quake(conn, "no_origin", origin=None)
    insert_quake(conn, "lat_out", latitude="90.5")
    insert_quake(conn, "lon_out", longitude="-180.5")
    assert counts(conn, "stage.quake_event") == {"valid_row": 9}


def test_quake_valid_row_accepts_a_deleted_event_without_mag_type_only(conn):
    insert_quake(conn, "gone", mag_type=None, status="deleted")
    assert run_checks(conn, "stage.quake_event", DS) == []
    insert_quake(conn, "no_type", mag_type=None)
    assert counts(conn, "stage.quake_event") == {"valid_row": 1}


def test_weather_daily_reconcile_passes_when_mart_matches_core(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    assert run_checks(conn, "stage.weather_daily", DS) == []


def test_weather_daily_reconcile_empty_day_passes(conn):
    assert run_checks(conn, "stage.weather_daily", DS) == []


def test_weather_daily_reconcile_missing_mart_row_flags_the_row(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    conn.execute("delete from stage.weather_daily where city_id = 10")
    assert counts(conn, "stage.weather_daily") == {"reconcile": 1}


def test_weather_daily_reconcile_precip_drift_flags_both_versions_of_the_row(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    conn.execute("update stage.weather_daily set precip_sum = precip_sum + 0.1 where city_id = 1")
    assert counts(conn, "stage.weather_daily") == {"reconcile": 2}


def test_weather_daily_reconcile_wrong_temp_max_is_caught(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    conn.execute("update stage.weather_daily set temp_max = 11.0 where city_id = 2")
    assert counts(conn, "stage.weather_daily") == {"reconcile": 2}


def test_weather_daily_reconcile_duplicated_mart_row_is_caught(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    conn.execute("insert into stage.weather_daily select * from stage.weather_daily where city_id = 4")
    assert counts(conn, "stage.weather_daily") == {"reconcile": 1}


def test_weather_daily_reconcile_null_city_row_is_caught(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    conn.execute("insert into stage.weather_daily values (%s, null, 1, 10, 10, 10, 0, 5)", (DS,))
    assert counts(conn, "stage.weather_daily") == {"reconcile": 1}


def test_weather_daily_reconcile_stage_row_for_a_day_without_core_is_caught(conn):
    load_stage_weather_daily(conn)
    assert counts(conn, "stage.weather_daily") == {"reconcile": 10}


def test_weather_daily_reconcile_matches_spark_rounding_and_counts(conn):
    load_core_temps(conn, 1, ["0.1", "0.1", "0.1", "0.2"])
    conn.execute(
        "insert into stage.weather_daily values (%s, 1, 4, 0.1, 0.2, 0.13, 0.0, 5.0)",
        (DS,),
    )
    assert run_checks(conn, "stage.weather_daily", DS) == []


def test_weather_daily_reconcile_ignores_other_ds(conn):
    load_core_weather(conn)
    load_stage_weather_daily(conn)
    load_core_weather(conn, OTHER_DS)
    assert run_checks(conn, "stage.weather_daily", DS) == []


def test_quake_daily_reconcile_passes_when_events_match_core(conn):
    load_core_quakes(conn, 3)
    conn.execute("insert into stage.quake_daily values (%s, 3, 3, 4.5)", (DS,))
    assert run_checks(conn, "stage.quake_daily", DS) == []


def test_quake_daily_reconcile_zero_event_day_passes(conn):
    assert run_checks(conn, "stage.quake_daily", DS) == []


def test_quake_daily_reconcile_events_off_by_one_flags_both_versions(conn):
    load_core_quakes(conn, 3)
    conn.execute("insert into stage.quake_daily values (%s, 4, 3, 4.5)", (DS,))
    assert counts(conn, "stage.quake_daily") == {"reconcile": 2}


def test_quake_daily_reconcile_zero_event_day_with_bogus_mart_row_is_caught(conn):
    conn.execute("insert into stage.quake_daily values (%s, 2, 0, 4.5)", (DS,))
    assert counts(conn, "stage.quake_daily") == {"reconcile": 1}


def test_quake_daily_reconcile_missing_mart_row_is_caught(conn):
    load_core_quakes(conn, 3)
    assert counts(conn, "stage.quake_daily") == {"reconcile": 1}


def test_quake_daily_reconcile_duplicated_mart_row_is_caught(conn):
    load_core_quakes(conn, 3)
    conn.execute("insert into stage.quake_daily values (%s, 3, 3, 4.5), (%s, 3, 3, 4.5)", (DS, DS))
    assert counts(conn, "stage.quake_daily") == {"reconcile": 1}


def test_quake_daily_reconcile_counts_reviewed_and_max_magnitude(conn):
    load_core_quakes(conn, 3)
    conn.execute("update core.quake_event set status = 'automatic' where event_id = %s", (f"{DS}:0",))
    conn.execute("update core.quake_event set magnitude = 7.25 where event_id = %s", (f"{DS}:1",))
    conn.execute("insert into stage.quake_daily values (%s, 3, 2, 7.25)", (DS,))
    assert run_checks(conn, "stage.quake_daily", DS) == []
    conn.execute("update stage.quake_daily set reviewed_events = 3")
    assert counts(conn, "stage.quake_daily") == {"reconcile": 2}
    conn.execute("update stage.quake_daily set reviewed_events = 2, max_magnitude = 4.5")
    assert counts(conn, "stage.quake_daily") == {"reconcile": 2}


def delete_core_quake(conn, event_id, magnitude=9):
    conn.execute(
        "update core.quake_event set status = 'deleted', mag_type = null, magnitude = %s where event_id = %s",
        (magnitude, event_id),
    )


def test_quake_daily_reconcile_leaves_deleted_events_out_of_every_measure(conn):
    load_core_quakes(conn, 4)
    delete_core_quake(conn, f"{DS}:3")
    conn.execute("insert into stage.quake_daily values (%s, 3, 3, 4.5)", (DS,))
    assert run_checks(conn, "stage.quake_daily", DS) == []
    conn.execute("update stage.quake_daily set events = 4, reviewed_events = 4, max_magnitude = 9")
    assert counts(conn, "stage.quake_daily") == {"reconcile": 2}


def test_quake_daily_reconcile_expects_no_mart_row_for_a_day_of_only_deleted_events(conn):
    load_core_quakes(conn, 1)
    delete_core_quake(conn, f"{DS}:0")
    assert run_checks(conn, "stage.quake_daily", DS) == []
    conn.execute("insert into stage.quake_daily values (%s, 1, 0, 9)", (DS,))
    assert counts(conn, "stage.quake_daily") == {"reconcile": 1}


def test_quake_daily_reconcile_ignores_other_ds(conn):
    load_core_quakes(conn, 3)
    conn.execute("insert into stage.quake_daily values (%s, 3, 3, 4.5)", (DS,))
    load_core_quakes(conn, 2, OTHER_DS)
    assert run_checks(conn, "stage.quake_daily", DS) == []
