import os

import psycopg
import pytest

from replay.migrate import MIGRATIONS_DIR, apply

ADMIN_DSN = os.environ.get("TEST_ADMIN_DSN", "postgresql://postgres:postgres@localhost:5433/postgres")
TEST_DB = f"warehouse_test_{os.getpid()}"
KEEP = {"core.city", "ops.schema_migration"}


@pytest.fixture(scope="session")
def warehouse():
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"drop database if exists {TEST_DB} with (force)")
        admin.execute(f"create database {TEST_DB}")
    dsn = ADMIN_DSN.rsplit("/", 1)[0] + f"/{TEST_DB}"
    with psycopg.connect(dsn) as conn:
        apply(conn, MIGRATIONS_DIR)
    yield dsn
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"drop database if exists {TEST_DB} with (force)")


@pytest.fixture
def conn(warehouse):
    with psycopg.connect(warehouse) as conn:
        tables = conn.execute(
            "select schemaname || '.' || tablename from pg_tables"
            " where schemaname in ('raw', 'stage', 'core', 'mart', 'ops')"
        ).fetchall()
        doomed = [t for (t,) in tables if t not in KEEP]
        conn.execute(f"truncate {', '.join(doomed)} restart identity cascade")
        conn.commit()
        yield conn
