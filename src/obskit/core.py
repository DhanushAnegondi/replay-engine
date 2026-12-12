import logging
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from typing import Protocol

import httpx
import psycopg
from psycopg import sql

log = logging.getLogger("obskit")


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    observed: float | None
    expected: float
    detail: str

    @property
    def violations(self) -> int:
        if self.ok:
            return 0
        if self.observed is None:
            return 1
        return max(1, round(abs(self.observed - self.expected)))


@dataclass(frozen=True)
class Alert:
    source: str
    ds: date
    run_id: str
    check: str
    violations: int
    detail: str


class Sink(Protocol):
    def send(self, alert: Alert) -> None: ...


class LogSink:
    def send(self, alert: Alert) -> None:
        log.error("alert %s", asdict(alert))


class TableSink:
    def __init__(self, conn: psycopg.Connection):
        if not conn.autocommit:
            raise ValueError("TableSink needs an autocommit connection so an alert is never rolled back")
        self.conn = conn

    def send(self, alert: Alert) -> None:
        self.conn.execute(
            "insert into ops.alert (dag_id, ds, run_id, check_name, violations, detail)"
            " values (%s, %s, %s, %s, %s, %s)",
            (alert.source, alert.ds, alert.run_id, alert.check, alert.violations, alert.detail),
        )


class WebhookSink:
    def __init__(self, url: str, client: httpx.Client | None = None):
        self.url = url
        self.client = client or httpx.Client(timeout=5.0)

    def send(self, alert: Alert) -> None:
        payload = {**asdict(alert), "ds": alert.ds.isoformat()}
        try:
            self.client.post(self.url, json=payload).raise_for_status()
        except httpx.HTTPStatusError as exc:
            log.error("webhook failed: HTTP %s", exc.response.status_code)
        except httpx.HTTPError as exc:
            log.error("webhook failed: %s", type(exc).__name__)


def connect_from_env() -> psycopg.Connection:
    return psycopg.connect(os.environ["WAREHOUSE_DSN"], autocommit=True)


def sinks_from_env(conn: psycopg.Connection | None = None) -> list[Sink]:
    sinks: list[Sink] = [LogSink(), TableSink(conn or connect_from_env())]
    if url := os.environ.get("ALERT_WEBHOOK_URL"):
        sinks.append(WebhookSink(url))
    return sinks


def _table(name: str) -> sql.Identifier:
    return sql.Identifier(*name.split("."))


class Monitor:
    def __init__(self, conn: psycopg.Connection, source: str, ds: date, run_id: str, sinks: list[Sink]):
        self.conn = conn
        self.source = source
        self.ds = ds
        self.run_id = run_id
        self.sinks = sinks

    def _scalar_row(self, select: sql.Composable, table: str, where: str) -> tuple:
        query = sql.SQL("select {select} from {table} where {where}").format(
            select=select, table=_table(table), where=sql.SQL(where)
        )
        row = self.conn.execute(query, {"ds": self.ds}).fetchone()
        assert row is not None
        return row

    def missing_values(self, table: str, columns: list[str], where: str = "ds = %(ds)s") -> CheckResult:
        counts = sql.SQL(", ").join(
            sql.SQL("count(*) filter (where {c} is null)").format(c=sql.Identifier(c)) for c in columns
        )
        row = self._scalar_row(counts, table, where)
        total = sum(row)
        detail = ", ".join(f"{c}={n}" for c, n in zip(columns, row, strict=True))
        return CheckResult(f"missing_values:{table}", total == 0, total, 0, detail)

    def completeness(self, table: str, expected_rows: int, where: str = "ds = %(ds)s") -> CheckResult:
        (n,) = self._scalar_row(sql.SQL("count(*)"), table, where)
        detail = f"observed {n} rows, expected {expected_rows}"
        return CheckResult(f"completeness:{table}", n == expected_rows, n, expected_rows, detail)

    def volume(self, table: str, low: int, high: int, where: str = "ds = %(ds)s") -> CheckResult:
        (n,) = self._scalar_row(sql.SQL("count(*)"), table, where)
        expected = high if n > high else low
        detail = f"observed {n} rows, bounds {low}..{high}"
        return CheckResult(f"volume:{table}", low <= n <= high, n, expected, detail)

    def freshness(self, table: str, ts_column: str, max_lag: timedelta, as_of: datetime) -> CheckResult:
        (latest,) = self._scalar_row(sql.SQL("max({c})").format(c=sql.Identifier(ts_column)), table, "true")
        name, limit = f"freshness:{table}", max_lag.total_seconds()
        if latest is None:
            return CheckResult(name, False, None, limit, "no rows")
        lag = as_of - latest
        return CheckResult(
            name,
            lag <= max_lag,
            lag.total_seconds(),
            limit,
            f"latest {latest.isoformat()}, as of {as_of.isoformat()}",
        )

    def report(self, *results: CheckResult) -> list[CheckResult]:
        failures = [r for r in results if not r.ok]
        for r in failures:
            alert = Alert(self.source, self.ds, self.run_id, r.name, r.violations, r.detail)
            for sink in self.sinks:
                try:
                    sink.send(alert)
                except Exception:
                    log.exception("sink %s failed for %s", type(sink).__name__, r.name)
        return failures
