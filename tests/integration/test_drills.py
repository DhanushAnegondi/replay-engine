import json
from datetime import date
from decimal import Decimal

import psycopg
import pytest

from replay.jobs import AuditFailed, WeatherJob
from replay.raw import RawStore

from .test_jobs import WEATHER, core_weather, current_hash, logged_hashes, run_log

DAY_A = date(2024, 1, 15)
DAY_B = date(2024, 1, 16)
REVISED_TEMPERATURE = 55.5


@pytest.fixture
def db(conn, monkeypatch):
    monkeypatch.delenv("ALERT_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("DQ_CHECKS_PATH", raising=False)
    conn.autocommit = True
    conn.execute("set lock_timeout = '500ms'")
    return conn


@pytest.fixture
def store(db, tmp_path):
    return RawStore(tmp_path, db)


def weather_for(ds, mutate=lambda items: None):
    items = json.loads(WEATHER)
    for item in items:
        item["hourly"]["time"] = [t.replace("2024-01-15", ds.isoformat()) for t in item["hourly"]["time"]]
    mutate(items)
    return json.dumps(items).encode()


def revise_first_hour(items):
    items[0]["hourly"]["temperature_2m"][0] = REVISED_TEMPERATURE


def empty_hourly(items):
    for item in items:
        item["hourly"] = {key: [] for key in item["hourly"]}


def null_values(items):
    for item in items:
        for key, series in item["hourly"].items():
            if key != "time":
                item["hourly"][key] = [None] * len(series)


def victim_connection(warehouse):
    victim = psycopg.connect(warehouse, autocommit=True)
    victim.execute("set lock_timeout = '500ms'")
    return victim


def reland(db, store, ds, payload):
    db.execute("delete from raw.landed_file where ds = %s", (ds,))
    store.land("open_meteo", ds, payload)


def revised_rows(db, ds):
    (n,) = db.execute(
        "select count(*) from core.weather_hourly where ds = %s and temperature_2m = %s",
        (ds, Decimal(str(REVISED_TEMPERATURE))),
    ).fetchone()
    return n


def advisory_locks_held(db):
    (n,) = db.execute(
        "select count(*) from pg_locks where locktype = 'advisory'"
        " and database = (select oid from pg_database where datname = current_database())"
    ).fetchone()
    return n


def ledger(db, ds):
    return db.execute("select * from ops.run_log where ds = %s order by logged_at", (ds,)).fetchall()


def partition_ledger(db, ds):
    return db.execute("select * from ops.partition_hash where ds = %s order by logged_at", (ds,)).fetchall()


def crashing_job(warehouse, how):
    class DiesAfterPublishBeforeCommit(WeatherJob):
        def publish(self, conn, ds, staged):
            result = super().publish(conn, ds, staged)
            if how == "interrupted":
                raise KeyboardInterrupt
            with psycopg.connect(warehouse, autocommit=True) as killer:
                killer.execute("select pg_terminate_backend(%s, 5000)", (conn.info.backend_pid,))
            return result

    return DiesAfterPublishBeforeCommit


CRASHES = [("backend_killed", psycopg.OperationalError), ("interrupted", KeyboardInterrupt)]


@pytest.mark.parametrize(("how", "error"), CRASHES, ids=[how for how, _ in CRASHES])
def test_a_load_that_dies_before_commit_leaves_the_published_day_and_a_rerun_matches_it(
    db, store, warehouse, how, error
):
    store.land("open_meteo", DAY_A, WEATHER)
    WeatherJob(store.root).run(db, DAY_A, "first", 1)
    published, published_hash = core_weather(db), current_hash(db, "weather_hourly_hash", DAY_A)
    assert len(published) == 240

    reland(db, store, DAY_A, weather_for(DAY_A, revise_first_hour))
    with victim_connection(warehouse) as victim:
        with pytest.raises(error):
            crashing_job(warehouse, how)(store.root).run(victim, DAY_A, "crash", 1)

        assert revised_rows(db, DAY_A) == 0
        assert core_weather(db) == published
        assert current_hash(db, "weather_hourly_hash", DAY_A) == published_hash
        assert logged_hashes(db, "core.weather_hourly", DAY_A) == [published_hash]
        assert run_log(db, "weather_hourly") == [("first", "published", 240, 240, 0, 0)]
        assert advisory_locks_held(db) == 0

        reland(db, store, DAY_A, WEATHER)
        WeatherJob(store.root).run(db, DAY_A, "rerun", 1)

    assert core_weather(db) == published
    assert logged_hashes(db, "core.weather_hourly", DAY_A) == [published_hash, published_hash]
    assert run_log(db, "weather_hourly") == [
        ("first", "published", 240, 240, 0, 0),
        ("rerun", "published", 240, 240, 0, 0),
    ]


def test_rerunning_only_the_unfinished_day_leaves_the_finished_day_untouched(db, store, warehouse):
    store.land("open_meteo", DAY_A, weather_for(DAY_A))
    store.land("open_meteo", DAY_B, weather_for(DAY_B))
    WeatherJob(store.root).run(db, DAY_A, "a1", 1)
    a_runs, a_hashes = ledger(db, DAY_A), partition_ledger(db, DAY_A)

    with victim_connection(warehouse) as victim:
        with pytest.raises(psycopg.OperationalError):
            crashing_job(warehouse, "backend_killed")(store.root).run(victim, DAY_B, "b1", 1)

    finished = {ds for (ds,) in db.execute("select ds from ops.run_log where status = 'published'")}
    unfinished = [ds for ds in (DAY_A, DAY_B) if ds not in finished]
    assert unfinished == [DAY_B]
    assert db.execute("select count(*) from core.weather_hourly where ds = %s", (DAY_B,)).fetchone() == (0,)
    assert advisory_locks_held(db) == 0

    for ds in unfinished:
        WeatherJob(store.root).run(db, ds, "b2", 2)

    assert ledger(db, DAY_A) == a_runs
    assert partition_ledger(db, DAY_A) == a_hashes
    b_runs = db.execute("select run_id, try_number, status from ops.run_log where ds = %s", (DAY_B,))
    assert b_runs.fetchall() == [("b2", 2, "published")]
    per_day = db.execute("select ds, count(*) from core.weather_hourly group by ds order by ds").fetchall()
    assert per_day == [(DAY_A, 240), (DAY_B, 240)]


EMPTY_DAYS = [
    pytest.param(empty_hourly, "completeness", 11, (0, 0, 0, 0), id="zero_hourly_rows"),
    pytest.param(null_values, "not_null", 240, (240, 0, 240, 0), id="all_values_null"),
]


@pytest.mark.parametrize(("break_day", "check", "violations", "counts"), EMPTY_DAYS)
def test_an_empty_weather_day_fails_the_audit_alerts_and_keeps_the_published_day(
    db, store, break_day, check, violations, counts
):
    store.land("open_meteo", DAY_A, WEATHER)
    job = WeatherJob(store.root)
    job.run(db, DAY_A, "good", 1)
    published, published_hash = core_weather(db), current_hash(db, "weather_hourly_hash", DAY_A)

    reland(db, store, DAY_A, weather_for(DAY_A, break_day))
    with pytest.raises(AuditFailed):
        job.run(db, DAY_A, "bad", 1)

    assert core_weather(db) == published
    assert current_hash(db, "weather_hourly_hash", DAY_A) == published_hash
    assert logged_hashes(db, "core.weather_hourly", DAY_A) == [published_hash]
    assert run_log(db, "weather_hourly") == [
        ("good", "published", 240, 240, 0, 0),
        ("bad", "audit_failed", *counts),
    ]
    alerts = db.execute("select dag_id, run_id, check_name, violations from ops.alert").fetchall()
    assert alerts == [("weather_hourly", "bad", f"stage.weather_hourly:{check}", violations)]
