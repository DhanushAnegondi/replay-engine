import hashlib
from pathlib import Path

import psycopg

from replay.config import Settings
from replay.db import connect

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "sql" / "migrations"


def apply(conn: psycopg.Connection, migrations_dir: Path) -> list[str]:
    conn.execute("create schema if not exists ops")
    conn.execute(
        "create table if not exists ops.schema_migration ("
        " name text primary key,"
        " sha256 char(64) not null,"
        " applied_at timestamptz not null default now())"
    )
    conn.commit()
    done = dict(conn.execute("select name, sha256 from ops.schema_migration").fetchall())
    files = sorted(migrations_dir.glob("[0-9][0-9][0-9]_*.sql"))
    todo = []
    for path in files:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name not in done:
            todo.append((path, sha))
        elif done[path.name] != sha:
            raise RuntimeError(f"applied migration {path.name} changed on disk")
    for path, sha in todo:
        try:
            conn.execute(path.read_text())
            conn.execute("insert into ops.schema_migration (name, sha256) values (%s, %s)", (path.name, sha))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return [path.name for path, _ in todo]


def main() -> None:
    with connect(Settings.from_env().warehouse_dsn) as conn:
        for name in apply(conn, MIGRATIONS_DIR):
            print(f"applied {name}")


if __name__ == "__main__":
    main()
