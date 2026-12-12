import copy
import gzip
import hashlib
import json
import sys
import types
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from replay import sources
from replay.jobs import AuditFailed, MartJob, QuakeJob, WeatherJob, land_quakes, land_weather
from replay.raw import RawIntegrityError, RawStore

FIXTURES = Path(__file__).parents[1] / "fixtures"
WEATHER = (FIXTURES / "open_meteo_2024-01-15.json").read_bytes()
QUAKES = (FIXTURES / "usgs_2024-01-15.json").read_bytes()
DS = date(2024, 1, 15)
NEXT_DS = date(2024, 1, 16)


@pytest.fixture
def db(conn, monkeypatch):
    monkeypatch.delenv("ALERT_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("DQ_CHECKS_PATH", raising=False)
    conn.autocommit = True
    return conn


@pytest.fixture
def store(db, tmp_path):
    return RawStore(tmp_path, db)


def offline(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("network call during replay")

    monkeypatch.setattr(sources, "fetch_weather", no_network)
    monkeypatch.setattr(sources, "fetch_quakes", no_network)


def collection(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


def fixture_features():
    return json.loads(QUAKES)["features"]


def epoch_ms(*parts):
    return int(datetime(*parts, tzinfo=UTC).timestamp() * 1000)


def run_log(conn, dag_id):
    return conn.execute(
        "select run_id, status, rows_read, rows_written, rows_rejected, rows_collapsed from ops.run_log"
        " where dag_id = %s order by logged_at, run_id",
        (dag_id,),
    ).fetchall()


def logged_hashes(conn, table, ds):
    rows = conn.execute(
        "select hash from ops.partition_hash where table_name = %s and ds = %s order by logged_at, run_id",
        (table, ds),
    ).fetchall()
    return [h for (h,) in rows]


def current_hash(conn, function, ds):
    return conn.execute(f"select hash from ops.{function}(%s)", (ds,)).fetchone()[0]


def core_weather(conn):
    return conn.execute("select * from core.weather_hourly order by city_id, ts_utc").fetchall()


def test_weather_rerun_three_times_gives_one_hash_and_the_same_rows(db, store):
    store.land("open_meteo", DS, WEATHER)
    job = WeatherJob(store.root)
    snapshots = []
    for n in (1, 2, 3):
        job.run(db, DS, f"r{n}", 1)
        snapshots.append(core_weather(db))
    assert len(snapshots[0]) == 240
    assert snapshots[0] == snapshots[1] == snapshots[2]
    hashes = logged_hashes(db, "core.weather_hourly", DS)
    assert len(hashes) == 3 and len(set(hashes)) == 1
    assert run_log(db, "weather_hourly") == [(f"r{n}", "published", 240, 240, 0, 0) for n in (1, 2, 3)]


def test_audit_failure_keeps_the_published_day_alerts_and_logs(db, store):
    store.land("open_meteo", DS, WEATHER)
    job = WeatherJob(store.root)
    job.run(db, DS, "good", 1)
    published, published_hash = core_weather(db), current_hash(db, "weather_hourly_hash", DS)

    items = json.loads(WEATHER)
    items[4]["hourly"] = {key: [] for key in items[4]["hourly"]}
    db.execute("delete from raw.landed_file")
    store.land("open_meteo", DS, json.dumps(items).encode())
    with pytest.raises(AuditFailed):
        job.run(db, DS, "bad", 1)

    assert core_weather(db) == published
    assert current_hash(db, "weather_hourly_hash", DS) == published_hash
    alerts = db.execute("select dag_id, run_id, check_name, violations from ops.alert").fetchall()
    assert alerts == [("weather_hourly", "bad", "stage.weather_hourly:completeness", 2)]
    assert run_log(db, "weather_hourly") == [
        ("good", "published", 240, 240, 0, 0),
        ("bad", "audit_failed", 216, 0, 216, 0),
    ]
    assert logged_hashes(db, "core.weather_hourly", DS) == [published_hash]


def test_a_corrupt_raw_file_logs_a_failed_run_alerts_and_reraises(db, store):
    landed = store.land("open_meteo", DS, WEATHER)
    (store.root / landed.path).write_bytes(gzip.compress(b"[]", mtime=0))
    with pytest.raises(RawIntegrityError):
        WeatherJob(store.root).run(db, DS, "bad", 1)
    assert core_weather(db) == []
    assert run_log(db, "weather_hourly") == [("bad", "failed", 0, 0, 0, 0)]
    alerts = db.execute("select dag_id, run_id, check_name, violations from ops.alert").fetchall()
    assert alerts == [("weather_hourly", "bad", "run_failed", 1)]


def test_replay_reads_only_landed_files_and_rebuilds_the_same_hash(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: WEATHER)
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    land_weather(store, DS)
    land_quakes(store, DS)
    WeatherJob(store.root).run(db, DS, "original", 1)
    QuakeJob(store.root).run(db, DS, "original", 1)
    weather_hash = current_hash(db, "weather_hourly_hash", DS)
    quake_hash = current_hash(db, "quake_event_hash", DS)

    offline(monkeypatch)
    land_weather(store, DS)
    land_quakes(store, DS)
    db.execute("delete from core.weather_hourly")
    db.execute("delete from core.quake_event")
    WeatherJob(store.root).run(db, DS, "replay", 1)
    QuakeJob(store.root).run(db, DS, "replay", 1)

    assert logged_hashes(db, "core.weather_hourly", DS) == [weather_hash, weather_hash]
    assert logged_hashes(db, "core.quake_event", DS) == [quake_hash, quake_hash]


def wipe_warehouse_state(conn):
    tables = conn.execute(
        "select schemaname || '.' || tablename from pg_tables"
        " where schemaname in ('raw', 'stage', 'core', 'ops')"
        " and schemaname || '.' || tablename not in ('core.city', 'ops.schema_migration')"
    ).fetchall()
    conn.execute(f"truncate {', '.join(t for (t,) in tables)} restart identity cascade")


def test_replay_into_wiped_core_ops_and_registry_rebuilds_the_same_hashes(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: WEATHER)
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    land_weather(store, DS)
    land_quakes(store, DS)
    WeatherJob(store.root).run(db, DS, "original", 1)
    QuakeJob(store.root).run(db, DS, "original", 1)
    weather_hash = current_hash(db, "weather_hourly_hash", DS)
    quake_hash = current_hash(db, "quake_event_hash", DS)

    wipe_warehouse_state(db)
    offline(monkeypatch)
    land_weather(store, DS, replay=True)
    land_quakes(store, DS, replay=True)
    WeatherJob(store.root).run(db, DS, "replay", 1)
    QuakeJob(store.root).run(db, DS, "replay", 1)

    assert current_hash(db, "weather_hourly_hash", DS) == weather_hash
    assert current_hash(db, "quake_event_hash", DS) == quake_hash
    assert db.execute("select count(*) from raw.landed_file").fetchone() == (2,)


def test_replay_with_a_missing_raw_file_fails_without_fetching(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: WEATHER)
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    land_weather(store, DS)
    land_quakes(store, DS)
    wipe_warehouse_state(db)
    for path in (store.root / "usgs").glob("2024-01-15.*.json.gz"):
        path.unlink()
    offline(monkeypatch)

    assert len(land_weather(store, DS, replay=True)) == 1
    with pytest.raises(RuntimeError, match="replay never fetches"):
        land_quakes(store, DS, replay=True)
    with pytest.raises(RuntimeError, match="replay never fetches"):
        land_quakes(store, DS, refetch=True, replay=True)
    assert store.files("usgs", DS) == []


def test_landing_adopts_an_unregistered_file_instead_of_fetching(db, store, monkeypatch):
    landed = store.land("open_meteo", DS, WEATHER)
    db.execute("delete from raw.landed_file")
    (store.root / "open_meteo" / "2024-01-15.deadbeef.json.gz.tmp").write_bytes(b"half written")
    offline(monkeypatch)
    assert land_weather(store, DS) == [landed]


def test_a_200_html_body_lands_nothing_and_the_retry_lands_the_real_body(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: b"<html>maintenance</html>")
    with pytest.raises(ValueError):
        land_quakes(store, DS)
    assert store.files("usgs", DS) == []
    assert list((store.root / "usgs").glob("*.json.gz")) == []
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    assert len(land_quakes(store, DS)) == 1
    QuakeJob(store.root).run(db, DS, "r1", 1)
    assert run_log(db, "quake_events") == [("r1", "published", 66, 66, 0, 0)]


def test_a_quake_body_with_one_unparseable_feature_lands_nothing_and_the_plain_body_lands(
    db, store, monkeypatch
):
    no_id = {"type": "Feature", "properties": {"updated": 1}, "geometry": {"coordinates": [1, 2, 3]}}
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: collection(*fixture_features(), no_id))
    with pytest.raises(ValueError):
        land_quakes(store, DS)
    assert store.files("usgs", DS) == []
    assert list((store.root / "usgs").glob("*.json.gz")) == []
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    assert len(land_quakes(store, DS)) == 1
    QuakeJob(store.root).run(db, DS, "r1", 1)
    assert run_log(db, "quake_events") == [("r1", "published", 66, 66, 0, 0)]


def test_a_200_error_body_for_weather_lands_nothing(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: b'{"error":false}')
    with pytest.raises(ValueError):
        land_weather(store, DS)
    assert store.files("open_meteo", DS) == []
    assert list((store.root / "open_meteo").glob("*.json.gz")) == []


def test_quake_refetch_lands_a_second_file_for_the_day(db, store, monkeypatch):
    revised = fixture_features()
    revised[0]["properties"]["updated"] += 1000
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: collection(*revised))
    store.land("usgs", DS, QUAKES)
    assert len(land_quakes(store, DS)) == 1
    assert len(land_quakes(store, DS, refetch=True)) == 2


def weather_with_null_temperatures():
    items = json.loads(WEATHER)
    for item in items:
        item["hourly"]["temperature_2m"] = [None] * len(item["hourly"]["time"])
    return json.dumps(items).encode()


def weather_inputs(conn):
    return conn.execute(
        "select run_id, status, input_sha256 from ops.run_log"
        " where dag_id = 'weather_hourly' order by logged_at"
    ).fetchall()


def test_weather_refetch_recovers_a_day_landed_with_nulls(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: weather_with_null_temperatures())
    land_weather(store, DS)
    job = WeatherJob(store.root)
    with pytest.raises(AuditFailed, match="not_null=240"):
        job.run(db, DS, "nulls", 1)
    assert core_weather(db) == []

    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: WEATHER)
    assert len(land_weather(store, DS)) == 1
    assert len(land_weather(store, DS, refetch=True)) == 2
    job.run(db, DS, "refetched", 1)
    job.run(db, DS, "rerun", 1)

    good = hashlib.sha256(WEATHER).hexdigest()
    nulls = hashlib.sha256(weather_with_null_temperatures()).hexdigest()
    assert len(core_weather(db)) == 240
    assert weather_inputs(db) == [
        ("nulls", "audit_failed", nulls),
        ("refetched", "published", good),
        ("rerun", "published", good),
    ]
    hashes = logged_hashes(db, "core.weather_hourly", DS)
    assert len(hashes) == 2 and hashes[0] == hashes[1]


def test_weather_refetch_of_identical_bytes_lands_nothing_and_keeps_the_hash(db, store, monkeypatch):
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: WEATHER)
    land_weather(store, DS)
    job = WeatherJob(store.root)
    job.run(db, DS, "first", 1)
    landed = db.execute("select sha256, landed_at from raw.landed_file").fetchall()

    land_weather(store, DS, refetch=True)
    job.run(db, DS, "refetched", 1)

    assert db.execute("select sha256, landed_at from raw.landed_file").fetchall() == landed
    hashes = logged_hashes(db, "core.weather_hourly", DS)
    assert len(hashes) == 2 and hashes[0] == hashes[1]


def land_an_event_moved_to_the_next_day(store):
    older = fixture_features()[0]
    newer = copy.deepcopy(older)
    newer["properties"].update(updated=older["properties"]["updated"] + 1000, mag=3.1)
    newer["properties"]["time"] = epoch_ms(2024, 1, 16, 0, 30)
    store.land("usgs", DS, QUAKES)
    store.land("usgs", NEXT_DS, collection(newer))
    return older


def hash_mismatches(conn):
    return conn.execute("select count(*) from ops.rerun_hash_mismatch").fetchone()[0]


@pytest.mark.parametrize("order", [(NEXT_DS, DS), (DS, NEXT_DS)], ids=["newer_first", "older_first"])
def test_quake_newer_revision_wins_in_any_order_and_touched_days_are_rehashed(db, store, order):
    older = land_an_event_moved_to_the_next_day(store)
    job = QuakeJob(store.root)
    for n, ds in enumerate(order):
        job.run(db, ds, f"r{n}", 1)

    event = db.execute(
        "select ds, updated_ms, magnitude from core.quake_event where event_id = %s", (older["id"],)
    ).fetchone()
    assert event == (NEXT_DS, older["properties"]["updated"] + 1000, Decimal("3.100"))
    counts = db.execute("select ds, count(*) from core.quake_event group by ds order by ds").fetchall()
    assert counts == [(DS, 65), (NEXT_DS, 1)]
    for ds in (DS, NEXT_DS):
        assert logged_hashes(db, "core.quake_event", ds)[-1] == current_hash(db, "quake_event_hash", ds)


def test_newer_then_older_revision_and_reruns_log_no_hash_mismatch(db, store):
    land_an_event_moved_to_the_next_day(store)
    job = QuakeJob(store.root)
    for n, ds in enumerate((NEXT_DS, DS, NEXT_DS, DS)):
        job.run(db, ds, f"r{n}", 1)
    assert hash_mismatches(db) == 0


def test_older_day_loaded_first_then_reruns_log_no_hash_mismatch(db, store):
    land_an_event_moved_to_the_next_day(store)
    job = QuakeJob(store.root)
    for n, ds in enumerate((DS, NEXT_DS)):
        job.run(db, ds, f"r{n}", 1)
    assert hash_mismatches(db) == 0
    for n, ds in enumerate((DS, NEXT_DS), start=2):
        job.run(db, ds, f"r{n}", 1)
    assert hash_mismatches(db) == 0


def test_a_second_writer_of_the_same_day_waits_on_the_lock(db, store, warehouse):
    store.land("open_meteo", DS, WEATHER)

    class Holder(WeatherJob):
        def publish(self, conn, ds, staged):
            with psycopg.connect(warehouse, autocommit=True) as other:
                other.execute("set lock_timeout = '200ms'")
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    WeatherJob(self.raw_root).run(other, ds, "intruder", 1)
            return super().publish(conn, ds, staged)

    Holder(store.root).run(db, DS, "holder", 1)
    assert sorted(run_log(db, "weather_hourly")) == [
        ("holder", "published", 240, 240, 0, 0),
        ("intruder", "failed", 0, 0, 0, 0),
    ]


def test_quake_run_log_counts_collapsed_duplicates(db, store):
    features = fixture_features()
    revised = copy.deepcopy(features[1])
    revised["properties"]["updated"] += 1
    first = store.land("usgs", DS, QUAKES)
    second = store.land("usgs", DS, collection(features[0], revised))

    QuakeJob(store.root).run(db, DS, "r1", 1)

    assert run_log(db, "quake_events") == [("r1", "published", 68, 66, 0, 2)]
    digest = hashlib.sha256("".join(sorted([first.sha256, second.sha256])).encode()).hexdigest()
    assert db.execute("select input_sha256 from ops.run_log").fetchone() == (digest,)
    assert db.execute("select count(*) from ops.alert").fetchone() == (0,)


def test_an_event_at_next_midnight_is_left_to_the_next_day(db, store):
    midnight = copy.deepcopy(fixture_features()[0])
    midnight["id"] = "us_midnight"
    midnight["properties"]["time"] = epoch_ms(2024, 1, 16)
    store.land("usgs", DS, collection(*fixture_features(), midnight))
    store.land("usgs", NEXT_DS, collection(midnight))

    QuakeJob(store.root).run(db, DS, "r1", 1)
    QuakeJob(store.root).run(db, NEXT_DS, "r2", 1)

    assert run_log(db, "quake_events") == [
        ("r1", "published", 67, 66, 0, 1),
        ("r2", "published", 1, 1, 0, 0),
    ]
    assert db.execute("select ds, count(*) from core.quake_event group by ds order by ds").fetchall() == [
        (DS, 66),
        (NEXT_DS, 1),
    ]


def test_one_malformed_quake_feature_fails_the_day_and_keeps_the_published_day(db, store):
    job = QuakeJob(store.root)
    store.land("usgs", DS, QUAKES)
    job.run(db, DS, "r1", 1)
    published_hash = current_hash(db, "quake_event_hash", DS)
    no_id = {"type": "Feature", "properties": {"updated": 1}, "geometry": {"coordinates": [1, 2, 3]}}
    store.land("usgs", DS, collection(fixture_features()[0], no_id))

    with pytest.raises(ValueError, match="1 of 68 features failed parsing"):
        job.run(db, DS, "r2", 1)

    assert run_log(db, "quake_events") == [("r1", "published", 66, 66, 0, 0), ("r2", "failed", 0, 0, 0, 0)]
    alerts = db.execute("select run_id, check_name, detail from ops.alert where run_id = 'r2'").fetchall()
    assert [(run, name) for run, name, _ in alerts] == [("r2", "run_failed")]
    assert "1 of 68" in alerts[0][2]
    assert db.execute("select count(*) from core.quake_event where ds = %s", (DS,)).fetchone() == (66,)
    assert current_hash(db, "quake_event_hash", DS) == published_hash


def test_schema_drift_rejecting_every_feature_does_not_publish_an_empty_day(db, store):
    drifted = copy.deepcopy(fixture_features()[:5])
    for feature in drifted:
        feature["properties"]["updatedAt"] = feature["properties"].pop("updated")
    store.land("usgs", DS, collection(*drifted))

    with pytest.raises(ValueError, match="5 of 5 features failed parsing"):
        QuakeJob(store.root).run(db, DS, "r1", 1)

    assert run_log(db, "quake_events") == [("r1", "failed", 0, 0, 0, 0)]
    assert db.execute("select count(*) from core.quake_event where ds = %s", (DS,)).fetchone() == (0,)


def test_a_later_deleted_revision_flips_the_core_row_and_the_day_stays_published(db, store):
    store.land("usgs", DS, QUAKES)
    job = QuakeJob(store.root)
    job.run(db, DS, "r1", 1)
    first = fixture_features()[0]
    gone = copy.deepcopy(first)
    gone["properties"].update(
        updated=first["properties"]["updated"] + 1000, status="deleted", magType=None, place=None
    )
    store.land("usgs", DS, collection(gone))
    job.run(db, DS, "r2", 1)

    row = db.execute(
        "select status, updated_ms, mag_type from core.quake_event where event_id = %s", (first["id"],)
    ).fetchone()
    assert row == ("deleted", first["properties"]["updated"] + 1000, None)
    counts = db.execute(
        "select count(*), count(*) filter (where status <> 'deleted') from core.quake_event where ds = %s",
        (DS,),
    ).fetchone()
    assert counts == (66, 65)
    assert run_log(db, "quake_events")[-1] == ("r2", "published", 67, 66, 0, 1)
    assert hash_mismatches(db) == 0


def test_an_empty_quake_day_publishes_and_only_raises_a_volume_alert(db, store):
    empty_ds = date(2024, 1, 20)
    store.land("usgs", empty_ds, collection())
    QuakeJob(store.root).run(db, empty_ds, "r1", 1)
    assert run_log(db, "quake_events") == [("r1", "published", 0, 0, 0, 0)]
    alerts = db.execute("select check_name, violations from ops.alert").fetchall()
    assert alerts == [("volume:core.quake_event", 1)]


def test_marts_publish_both_tables_from_the_locked_core_day(db, store, warehouse, monkeypatch):
    def build(ds):
        with psycopg.connect(warehouse, autocommit=True) as spark:
            spark.execute(
                "insert into stage.weather_daily"
                " select ds, city_id, count(*), min(temperature_2m), max(temperature_2m),"
                " round(avg(temperature_2m), 2), sum(precipitation), max(wind_speed_10m)"
                " from core.weather_hourly where ds = %(ds)s group by ds, city_id",
                {"ds": ds},
            )
            spark.execute(
                "insert into stage.quake_daily"
                " select ds, count(*), count(*) filter (where status = 'reviewed'), max(magnitude)"
                " from core.quake_event where ds = %(ds)s group by ds",
                {"ds": ds},
            )

    monkeypatch.setitem(sys.modules, "replay.spark_marts", types.SimpleNamespace(build=build))
    store.land("open_meteo", DS, WEATHER)
    store.land("usgs", DS, QUAKES)
    with pytest.raises(RuntimeError, match="not published"):
        MartJob().run(db, DS, "early", 1)
    WeatherJob(store.root).run(db, DS, "r1", 1)
    QuakeJob(store.root).run(db, DS, "r1", 1)

    for n in (1, 2):
        MartJob().run(db, DS, f"r{n}", 1)

    assert run_log(db, "daily_marts") == [("early", "failed", 0, 0, 0, 0)] + [
        (f"r{n}", "published", 306, 11, 0, 295) for n in (1, 2)
    ]
    marts = (("mart.weather_daily", "weather_daily_hash"), ("mart.quake_daily", "quake_daily_hash"))
    for table, function in marts:
        assert logged_hashes(db, table, DS) == [current_hash(db, function, DS)] * 2
    assert db.execute("select count(*) from mart.weather_daily").fetchone() == (10,)


def test_a_monitor_error_after_publish_is_logged_and_the_published_run_stands(db, store, monkeypatch, caplog):
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: QUAKES)
    land_quakes(store, DS)

    def broken_volume(self, *args, **kwargs):
        raise psycopg.OperationalError("connection lost during the volume query")

    monkeypatch.setattr("obskit.Monitor.volume", broken_volume)
    with caplog.at_level("ERROR", logger="replay.jobs"):
        QuakeJob(store.root).run(db, DS, "run", 1)

    statuses = [s for (s,) in db.execute("select status from ops.run_log where dag_id = 'quake_events'")]
    assert statuses == ["published"]
    assert db.execute("select count(*) from core.quake_event where ds = %s", (DS,)).fetchone()[0] > 0
    assert "volume monitor failed" in caplog.text


def weather_with_new_generationtime():
    items = json.loads(WEATHER)
    for item in items:
        item["generationtime_ms"] += 1.0
    return json.dumps(items).encode()


def input_digests(conn, dag_id):
    return [
        d
        for (d,) in conn.execute(
            "select input_sha256 from ops.run_log where dag_id = %s order by logged_at", (dag_id,)
        )
    ]


def test_weather_refetch_differing_only_in_generationtime_keeps_the_partition_hash(db, store, monkeypatch):
    store.land("open_meteo", DS, WEATHER)
    job = WeatherJob(store.root)
    job.run(db, DS, "first", 1)
    before = current_hash(db, "weather_hourly_hash", DS)

    refetched = weather_with_new_generationtime()
    assert refetched != WEATHER
    monkeypatch.setattr(sources, "fetch_weather", lambda ds, cities: refetched)
    assert len(land_weather(store, DS, refetch=True)) == 2
    job.run(db, DS, "second", 1)

    first, second = input_digests(db, "weather_hourly")
    assert first == hashlib.sha256(WEATHER).hexdigest()
    assert second == hashlib.sha256(refetched).hexdigest()
    assert current_hash(db, "weather_hourly_hash", DS) == before
    assert logged_hashes(db, "core.weather_hourly", DS) == [before, before]


def test_quake_refetch_differing_only_in_metadata_generated_keeps_the_partition_hash(db, store, monkeypatch):
    store.land("usgs", DS, QUAKES)
    job = QuakeJob(store.root)
    job.run(db, DS, "first", 1)
    before = current_hash(db, "quake_event_hash", DS)

    body = json.loads(QUAKES)
    body["metadata"]["generated"] += 1
    refetched = json.dumps(body).encode()
    monkeypatch.setattr(sources, "fetch_quakes", lambda ds: refetched)
    assert len(land_quakes(store, DS, refetch=True)) == 2
    job.run(db, DS, "second", 1)

    first, second = input_digests(db, "quake_events")
    old_sha, new_sha = hashlib.sha256(QUAKES).hexdigest(), hashlib.sha256(refetched).hexdigest()
    assert old_sha != new_sha
    assert first == hashlib.sha256(old_sha.encode()).hexdigest()
    assert second == hashlib.sha256("".join(sorted([old_sha, new_sha])).encode()).hexdigest()
    assert current_hash(db, "quake_event_hash", DS) == before
    assert logged_hashes(db, "core.quake_event", DS) == [before, before]
