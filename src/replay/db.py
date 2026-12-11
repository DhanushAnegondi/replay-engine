from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.pq import TransactionStatus


def connect(dsn: str) -> psycopg.Connection:
    return psycopg.connect(dsn)


@contextmanager
def advisory_locks(conn: psycopg.Connection, *keys: tuple[int, int]) -> Iterator[None]:
    held: list[tuple[int, int]] = []
    try:
        for key in sorted(keys):
            conn.execute("select pg_advisory_lock(%s, %s)", key)
            held.append(key)
        yield
    finally:
        if conn.info.transaction_status == TransactionStatus.INERROR:
            conn.rollback()
        for key in reversed(held):
            conn.execute("select pg_advisory_unlock(%s, %s)", key)
