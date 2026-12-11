import os
from pathlib import Path

import psycopg
import pytest

from replay.migrate import apply

ADMIN_DSN = os.environ.get("TEST_ADMIN_DSN", "postgresql://postgres:postgres@localhost:5433/postgres")
SCRATCH_DB = "migrate_test"
REAL_MIGRATIONS = Path(__file__).resolve().parents[2] / "sql" / "migrations"


@pytest.fixture
def fresh():
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f"drop database if exists {SCRATCH_DB} with (force)")
        admin.execute(f"create database {SCRATCH_DB}")
    with psycopg.connect(ADMIN_DSN.rsplit("/", 1)[0] + f"/{SCRATCH_DB}") as conn:
        yield conn


@pytest.fixture
def mig(tmp_path):
    (tmp_path / "001_a.sql").write_text("create table t_a (id int primary key);")
    (tmp_path / "002_b.sql").write_text("create table t_b (id int primary key);")
    return tmp_path


def recorded(conn):
    return conn.execute("select name from ops.schema_migration order by name").fetchall()


def test_apply_runs_each_file_once_in_order(fresh, mig):
    assert apply(fresh, mig) == ["001_a.sql", "002_b.sql"]
    assert recorded(fresh) == [("001_a.sql",), ("002_b.sql",)]
    assert fresh.execute("select to_regclass('t_a'), to_regclass('t_b')").fetchone() == ("t_a", "t_b")


def test_second_run_applies_nothing(fresh, mig):
    apply(fresh, mig)
    assert apply(fresh, mig) == []
    assert len(recorded(fresh)) == 2


def test_new_file_after_first_run_is_the_only_one_applied(fresh, mig):
    apply(fresh, mig)
    (mig / "003_c.sql").write_text("create table t_c (id int primary key);")
    assert apply(fresh, mig) == ["003_c.sql"]


def test_changed_applied_file_raises_and_applies_nothing_new(fresh, mig):
    apply(fresh, mig)
    (mig / "001_a.sql").write_text("create table t_a (id int primary key, extra int);")
    (mig / "003_c.sql").write_text("create table t_c (id int primary key);")
    with pytest.raises(RuntimeError, match="001_a.sql"):
        apply(fresh, mig)
    assert fresh.execute("select to_regclass('t_c')").fetchone() == (None,)


def test_failing_file_rolls_back_alone_and_is_not_recorded(fresh, mig):
    (mig / "002_b.sql").write_text("create table t_b (id int); select 1/0;")
    with pytest.raises(psycopg.errors.DivisionByZero):
        apply(fresh, mig)
    assert recorded(fresh) == [("001_a.sql",)]
    assert fresh.execute("select to_regclass('t_a'), to_regclass('t_b')").fetchone() == ("t_a", None)


def test_non_migration_files_are_ignored(fresh, mig):
    (mig / "README.md").write_text("x")
    (mig / "notes.sql").write_text("this is not sql")
    assert apply(fresh, mig) == ["001_a.sql", "002_b.sql"]


def test_real_migrations_apply_to_empty_database_and_rerun_clean(fresh):
    names = apply(fresh, REAL_MIGRATIONS)
    assert names == sorted(p.name for p in REAL_MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql"))
    assert fresh.execute("select count(*) from core.city").fetchone() == (10,)
    assert apply(fresh, REAL_MIGRATIONS) == []
