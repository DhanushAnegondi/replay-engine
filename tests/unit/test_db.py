from pathlib import Path

import psycopg
import pytest
from psycopg.pq import TransactionStatus

from replay.config import Settings
from replay.db import advisory_locks, connect

ENV = {
    "WAREHOUSE_DSN": "postgresql://u:p@h:1/db",
    "RAW_DATA_PATH": "/data/raw",
    "DQ_CHECKS_PATH": "/dq/checks",
    "ALERT_WEBHOOK_URL": "http://hook",
}


def held_keys(conn, pid):
    rows = conn.execute(
        "select classid::int, objid::int from pg_locks"
        " where locktype = 'advisory' and objsubid = 2 and pid = %s order by 1, 2",
        (pid,),
    ).fetchall()
    return [tuple(r) for r in rows]


class Recorder:
    class info:
        transaction_status = TransactionStatus.IDLE

    def __init__(self):
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql.split("(")[0], tuple(params)))


def test_settings_from_env_reads_all_four(monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    s = Settings.from_env()
    assert s == Settings("postgresql://u:p@h:1/db", Path("/data/raw"), Path("/dq/checks"), "http://hook")
    with pytest.raises(AttributeError):
        s.warehouse_dsn = "x"


def test_settings_webhook_is_optional(monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "")
    assert Settings.from_env().alert_webhook_url is None


@pytest.mark.parametrize("name", ["WAREHOUSE_DSN", "RAW_DATA_PATH", "DQ_CHECKS_PATH"])
def test_settings_names_the_missing_variable(monkeypatch, name):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv(name)
    with pytest.raises(RuntimeError, match=name):
        Settings.from_env()


def test_connect_returns_a_working_connection(warehouse):
    with connect(warehouse) as c:
        assert c.execute("select 1").fetchone() == (1,)


def test_locks_are_taken_sorted_and_released_in_reverse():
    rec = Recorder()
    with advisory_locks(rec, (3, 20240102), (1, 20240102), (2, 0)):
        pass
    taken = [p for sql, p in rec.calls if "unlock" not in sql]
    freed = [p for sql, p in rec.calls if "unlock" in sql]
    assert taken == [(1, 20240102), (2, 0), (3, 20240102)]
    assert freed == taken[::-1]


def test_locks_visible_from_second_session_then_released(warehouse):
    with connect(warehouse) as a, connect(warehouse) as b:
        with advisory_locks(a, (2, 0), (1, 20240101)):
            assert held_keys(b, a.info.backend_pid) == [(1, 20240101), (2, 0)]
        assert held_keys(b, a.info.backend_pid) == []


def test_locks_released_when_block_raises(warehouse):
    with connect(warehouse) as a, connect(warehouse) as b:
        with pytest.raises(ZeroDivisionError), advisory_locks(a, (1, 20240101), (2, 0)):
            1 / 0
        assert held_keys(b, a.info.backend_pid) == []


def test_locks_released_after_failed_statement_in_block(warehouse):
    with connect(warehouse) as a, connect(warehouse) as b:
        with pytest.raises(psycopg.errors.UndefinedTable), advisory_locks(a, (1, 20240101)):
            a.execute("select * from no_such_table")
        assert held_keys(b, a.info.backend_pid) == []


def test_second_session_blocks_on_held_key(warehouse):
    with connect(warehouse) as a, connect(warehouse) as b:
        with advisory_locks(a, (2, 0)):
            assert b.execute("select pg_try_advisory_lock(2, 0)").fetchone() == (False,)
        assert b.execute("select pg_try_advisory_lock(2, 0)").fetchone() == (True,)
