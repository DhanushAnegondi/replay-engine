import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from pathlib import Path

import psycopg
from psycopg import sql

from dqkit import Violation, run_checks
from obskit import CheckResult, Monitor, sinks_from_env
from replay import sources
from replay.db import advisory_locks
from replay.parse import parse_quakes, parse_weather
from replay.raw import LandedFile, RawStore

log = logging.getLogger(__name__)

QUAKE_VOLUME_BOUNDS = (1, 5000)
WEATHER_COLUMNS = (
    "city_id",
    "ts_utc",
    "temperature_2m",
    "precipitation",
    "wind_speed_10m",
    "relative_humidity_2m",
)
QUAKE_COLUMNS = (
    "event_id",
    "updated_ms",
    "origin_ts_utc",
    "magnitude",
    "mag_type",
    "place",
    "latitude",
    "longitude",
    "depth_km",
    "status",
    "row_sha256",
)
WEATHER_DAILY_COLUMNS = (
    "ds",
    "city_id",
    "hours",
    "temp_min",
    "temp_max",
    "temp_mean",
    "precip_sum",
    "wind_max",
)
QUAKE_DAILY_COLUMNS = ("ds", "events", "reviewed_events", "max_magnitude")

LATEST_WEATHER_FILE = """
    select source, ds, sha256, path, bytes_gz
    from raw.landed_file
    where source = 'open_meteo' and ds = %s
    order by landed_at desc, sha256 collate "C" desc
    limit 1
"""

LATEST_QUAKES = """
    select distinct on (event_id)
        event_id, updated_ms, origin_ts_utc, magnitude, mag_type, place,
        latitude, longitude, depth_km, status, row_sha256
    from stage.quake_event
    where ds = %(ds)s
    order by event_id, updated_ms desc, row_sha256 desc
"""

QUAKE_DAYS_LEFT = f"""
    select distinct t.ds
    from core.quake_event t
    join ({LATEST_QUAKES}) s on s.event_id = t.event_id
    where (s.updated_ms, s.row_sha256) > (t.updated_ms, t.row_sha256)
      and t.ds <> %(ds)s
"""

QUAKE_MERGE = f"""
    merge into core.quake_event t
    using ({LATEST_QUAKES}) s
    on t.event_id = s.event_id
    when matched and (s.updated_ms, s.row_sha256) > (t.updated_ms, t.row_sha256) then
        update set updated_ms = s.updated_ms, origin_ts_utc = s.origin_ts_utc, magnitude = s.magnitude,
                   mag_type = s.mag_type, place = s.place, latitude = s.latitude, longitude = s.longitude,
                   depth_km = s.depth_km, status = s.status, row_sha256 = s.row_sha256
    when not matched then
        insert (event_id, updated_ms, origin_ts_utc, magnitude, mag_type, place,
                latitude, longitude, depth_km, status, row_sha256)
        values (s.event_id, s.updated_ms, s.origin_ts_utc, s.magnitude, s.mag_type, s.place,
                s.latitude, s.longitude, s.depth_km, s.status, s.row_sha256)
"""

MART_INPUTS = """
    with core_rows as (
        select (select count(*) from core.weather_hourly where ds = %(ds)s)
             + (select count(*) from core.quake_event where ds = %(ds)s) as n
    ),
    mart_rows as (
        select (select count(*) from stage.weather_daily where ds = %(ds)s)
             + (select count(*) from stage.quake_daily where ds = %(ds)s) as n
    )
    select core_rows.n, mart_rows.n, w.hash, q.hash
    from core_rows, mart_rows, ops.weather_hourly_hash(%(ds)s) w, ops.quake_event_hash(%(ds)s) q
"""


class AuditFailed(RuntimeError):
    pass


class NoRawFile(RuntimeError):
    pass


@dataclass(frozen=True)
class Staged:
    rows_read: int
    rows_written: int
    rows_rejected: int
    input_sha256: str | None
    files: tuple[str, ...] = ()

    @property
    def rows_collapsed(self) -> int:
        return self.rows_read - self.rows_written - self.rows_rejected


@dataclass(frozen=True)
class RunResult:
    staged: Staged
    hashes: dict[tuple[str, date], str]


def day_key(ds: date) -> int:
    return int(ds.strftime("%Y%m%d"))


def input_digest(shas: list[str]) -> str:
    return hashlib.sha256("".join(sorted(shas)).encode()).hexdigest()


def _land(
    store: RawStore,
    source: str,
    ds: date,
    fetch: Callable[[], bytes],
    refetch: bool,
    check: Callable[[bytes], object],
    replay: bool,
) -> list[LandedFile]:
    store.adopt(source, ds)
    if refetch or not store.files(source, ds):
        if replay:
            raise NoRawFile(f"{source} {ds}: no raw file, replay never fetches")
        payload = fetch()
        check(payload)
        store.land(source, ds, payload)
    return store.files(source, ds)


def land_weather(store: RawStore, ds: date, refetch: bool = False, replay: bool = False) -> list[LandedFile]:
    cities = store.conn.execute("select latitude, longitude from core.city order by city_id").fetchall()
    return _land(
        store,
        "open_meteo",
        ds,
        lambda: sources.fetch_weather(ds, cities),
        refetch,
        lambda payload: parse_weather(payload, range(len(cities))),
        replay,
    )


def _refuse_rejects(payload: bytes) -> None:
    _, rejected = parse_quakes(payload)
    if rejected:
        raise ValueError(f"usgs: {rejected} features failed parsing, nothing landed")


def land_quakes(store: RawStore, ds: date, refetch: bool = False, replay: bool = False) -> list[LandedFile]:
    return _land(store, "usgs", ds, lambda: sources.fetch_quakes(ds), refetch, _refuse_rejects, replay)


def _columns(names: tuple[str, ...]) -> sql.Composable:
    return sql.SQL(", ").join(map(sql.Identifier, names))


def _stage_rows(conn: psycopg.Connection, table: str, columns: tuple[str, ...], ds: date, rows: list) -> None:
    placeholders = sql.SQL(", ").join([sql.Placeholder()] * (len(columns) + 1))
    insert = sql.SQL("insert into {} (ds, {}) values ({})").format(
        sql.Identifier("stage", table), _columns(columns), placeholders
    )
    with conn.cursor() as cur:
        cur.executemany(insert, [(ds, *row) for row in rows])


def _replace_day(conn: psycopg.Connection, table: str, columns: tuple[str, ...], ds: date) -> None:
    schema, name = table.split(".")
    target = sql.Identifier(schema, name)
    conn.execute(sql.SQL("delete from {} where ds = %s").format(target), (ds,))
    conn.execute(
        sql.SQL("insert into {} ({cols}) select {cols} from {} where ds = %s").format(
            target, sql.Identifier("stage", name), cols=_columns(columns)
        ),
        (ds,),
    )


class PartitionJob:
    dag_id: str
    audited: tuple[str, ...]

    def __init__(self, raw_root: Path | str | None = None):
        self.raw_root = raw_root

    def lock_keys(self, ds: date) -> list[tuple[int, int]]:
        raise NotImplementedError

    def stage(self, conn: psycopg.Connection, ds: date) -> Staged:
        raise NotImplementedError

    def publish(
        self, conn: psycopg.Connection, ds: date, staged: Staged
    ) -> tuple[list[tuple[str, date]], str]:
        raise NotImplementedError

    def run(self, conn: psycopg.Connection, ds: date, run_id: str, try_number: int) -> RunResult:
        if not conn.autocommit:
            raise ValueError("run needs a dedicated autocommit connection so each step commits on its own")
        staged = Staged(0, 0, 0, None)
        try:
            with advisory_locks(conn, *self.lock_keys(ds)):
                with conn.transaction():
                    staged = self.stage(conn, ds)
                violations = [(table, v) for table in self.audited for v in run_checks(conn, table, ds)]
                if violations:
                    self._reject(conn, ds, run_id, try_number, staged, violations)
                with conn.transaction():
                    partitions, input_sha256 = self.publish(conn, ds, staged)
                    staged = replace(staged, input_sha256=input_sha256)
                    hashes = {
                        (table, day): self._log_hash(conn, table, day, run_id, try_number, input_sha256)
                        for table, day in partitions
                    }
                    self._log_run(conn, ds, run_id, try_number, "published", staged)
        except AuditFailed:
            raise
        except Exception as exc:
            self._alert(
                conn, ds, run_id, CheckResult("run_failed", False, None, 0, f"{type(exc).__name__}: {exc}")
            )
            self._log_run(conn, ds, run_id, try_number, "failed", staged)
            raise
        return RunResult(staged, hashes)

    def _alert(self, conn, ds, run_id, *results: CheckResult) -> None:
        Monitor(conn, self.dag_id, ds, run_id, sinks_from_env(conn)).report(*results)

    def _reject(self, conn, ds, run_id, try_number, staged: Staged, violations: list[tuple[str, Violation]]):
        self._alert(
            conn,
            ds,
            run_id,
            *(CheckResult(f"{table}:{v.check}", False, v.rows, 0, repr(v.sample)) for table, v in violations),
        )
        everything_rejected = Staged(staged.rows_read, 0, staged.rows_read, staged.input_sha256)
        self._log_run(conn, ds, run_id, try_number, "audit_failed", everything_rejected)
        failed = ", ".join(f"{table}:{v.check}={v.rows}" for table, v in violations)
        raise AuditFailed(f"{self.dag_id} {ds}: {failed}")

    def _log_run(self, conn, ds, run_id, try_number, status: str, staged: Staged) -> None:
        conn.execute(
            "insert into ops.run_log (dag_id, ds, run_id, try_number, status, rows_read, rows_written,"
            " rows_rejected, rows_collapsed, input_sha256) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                self.dag_id,
                ds,
                run_id,
                try_number,
                status,
                staged.rows_read,
                staged.rows_written,
                staged.rows_rejected,
                staged.rows_collapsed,
                staged.input_sha256,
            ),
        )

    def _log_hash(self, conn, table: str, day: date, run_id, try_number, input_sha256: str) -> str:
        function = sql.Identifier("ops", table.split(".")[1] + "_hash")
        row = conn.execute(
            sql.SQL(
                "insert into ops.partition_hash"
                " (table_name, ds, run_id, try_number, input_sha256, row_count, hash)"
                " select %s, %s, %s, %s, %s, row_count, hash from {}(%s) returning hash"
            ).format(function),
            (table, day, run_id, try_number, input_sha256, day),
        ).fetchone()
        return row[0]


class WeatherJob(PartitionJob):
    dag_id = "weather_hourly"
    audited = ("stage.weather_hourly",)

    def lock_keys(self, ds):
        return [(1, day_key(ds))]

    def stage(self, conn, ds):
        latest = conn.execute(LATEST_WEATHER_FILE, (ds,)).fetchone()
        if latest is None:
            raise RuntimeError(f"weather {ds}: no landed file")
        landed = LandedFile(*latest)
        city_ids = [city_id for (city_id,) in conn.execute("select city_id from core.city order by city_id")]
        rows, rejected = parse_weather(RawStore(self.raw_root, conn).read(landed), city_ids)
        conn.execute("delete from stage.weather_hourly where ds = %s", (ds,))
        _stage_rows(conn, "weather_hourly", WEATHER_COLUMNS, ds, rows)
        return Staged(len(rows) + rejected, len(rows), rejected, landed.sha256)

    def publish(self, conn, ds, staged):
        _replace_day(conn, "core.weather_hourly", WEATHER_COLUMNS, ds)
        return [("core.weather_hourly", ds)], staged.input_sha256


class QuakeJob(PartitionJob):
    dag_id = "quake_events"
    audited = ("stage.quake_event",)

    def lock_keys(self, ds):
        return [(2, 0)]

    def stage(self, conn, ds):
        store = RawStore(self.raw_root, conn)
        files = store.files("usgs", ds)
        if not files:
            raise RuntimeError(f"quakes {ds}: no landed file")
        conn.execute("delete from stage.quake_event where ds = %s", (ds,))
        read = rejected = 0
        end = datetime.combine(ds + timedelta(days=1), time())
        for landed in files:
            payload = store.read(landed)
            rows, bad = parse_quakes(payload)
            read += len(json.loads(payload)["features"])
            rejected += bad
            rows = [r for r in rows if not (r.origin_ts_utc and r.origin_ts_utc >= end)]
            _stage_rows(conn, "quake_event", QUAKE_COLUMNS, ds, rows)
        if rejected:
            raise ValueError(
                f"quakes {ds}: {rejected} of {read} features failed parsing: {[f.path for f in files]}"
            )
        (written,) = conn.execute(f"select count(*) from ({LATEST_QUAKES}) s", {"ds": ds}).fetchone()
        shas = tuple(landed.sha256 for landed in files)
        return Staged(read, written, rejected, input_digest(list(shas)), shas)

    def publish(self, conn, ds, staged):
        days_left = [day for (day,) in conn.execute(QUAKE_DAYS_LEFT, {"ds": ds})]
        conn.execute(QUAKE_MERGE, {"ds": ds})
        with conn.cursor() as cur:
            cur.executemany(
                "insert into ops.applied_file (source, sha256) values ('usgs', %s) on conflict do nothing",
                [(sha,) for sha in staged.files],
            )
        applied = [
            sha for (sha,) in conn.execute("select sha256 from ops.applied_file where source = 'usgs'")
        ]
        return [("core.quake_event", day) for day in sorted({ds, *days_left})], input_digest(applied)

    def run(self, conn, ds, run_id, try_number):
        result = super().run(conn, ds, run_id, try_number)
        monitor = Monitor(conn, self.dag_id, ds, run_id, sinks_from_env(conn))
        try:
            monitor.report(monitor.volume("core.quake_event", *QUAKE_VOLUME_BOUNDS))
        except psycopg.Error:
            log.exception("quake %s: volume monitor failed after publish", ds)
        return result


class MartJob(PartitionJob):
    dag_id = "daily_marts"
    audited = ("stage.weather_daily", "stage.quake_daily")

    def lock_keys(self, ds):
        return [(3, day_key(ds)), (1, day_key(ds)), (2, 0)]

    def stage(self, conn, ds):
        from replay import spark_marts

        (inputs,) = conn.execute(
            "select count(distinct table_name) from ops.partition_hash"
            " where ds = %s and table_name in ('core.weather_hourly', 'core.quake_event')",
            (ds,),
        ).fetchone()
        if inputs < 2:
            raise RuntimeError(f"marts {ds}: weather or quake partition not published yet")
        conn.execute("delete from stage.weather_daily where ds = %s", (ds,))
        conn.execute("delete from stage.quake_daily where ds = %s", (ds,))
        spark_marts.build(ds)
        read, written, weather_hash, quake_hash = conn.execute(MART_INPUTS, {"ds": ds}).fetchone()
        return Staged(read, written, 0, input_digest([weather_hash, quake_hash]))

    def publish(self, conn, ds, staged):
        _replace_day(conn, "mart.weather_daily", WEATHER_DAILY_COLUMNS, ds)
        _replace_day(conn, "mart.quake_daily", QUAKE_DAILY_COLUMNS, ds)
        return [("mart.weather_daily", ds), ("mart.quake_daily", ds)], staged.input_sha256
