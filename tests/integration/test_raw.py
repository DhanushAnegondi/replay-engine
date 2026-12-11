import os
from datetime import date

import psycopg

from replay.raw import RawStore

DS = date(2024, 1, 15)


def rows_seen_by_another_session(dsn):
    with psycopg.connect(dsn) as other:
        return other.execute("select source, ds, sha256, path, bytes_gz from raw.landed_file").fetchall()


def test_landing_twice_gives_one_file_and_one_committed_row(conn, warehouse, tmp_path):
    store = RawStore(tmp_path, conn)
    first = store.land("usgs", DS, b'{"features": []}')
    second = store.land("usgs", DS, b'{"features": []}')
    assert second == first
    assert len(list((tmp_path / "usgs").iterdir())) == 1
    seen = rows_seen_by_another_session(warehouse)
    assert seen == [("usgs", DS, first.sha256, first.path, first.bytes_gz)]
    assert not os.path.isabs(first.path)


def test_a_retry_registers_a_file_written_before_the_crash(conn, warehouse, tmp_path):
    store = RawStore(tmp_path, conn)
    landed = store.land("open_meteo", DS, b"[]")
    (path,) = (tmp_path / "open_meteo").iterdir()
    before = path.stat().st_mtime_ns
    conn.execute("delete from raw.landed_file")
    conn.commit()
    assert rows_seen_by_another_session(warehouse) == []
    store.land("open_meteo", DS, b"[]")
    assert [r[2] for r in rows_seen_by_another_session(warehouse)] == [landed.sha256]
    assert path.stat().st_mtime_ns == before


def test_files_lists_the_days_files_sorted_by_sha_and_each_reads_back(conn, tmp_path):
    store = RawStore(tmp_path, conn)
    payloads = [b'{"n": 1}', b'{"n": 2}', b'{"n": 3}']
    landed = [store.land("usgs", DS, p) for p in payloads]
    store.land("usgs", date(2024, 1, 16), b'{"other": 1}')
    files = store.files("usgs", DS)
    assert [f.sha256 for f in files] == sorted(f.sha256 for f in landed)
    assert sorted(store.read(f) for f in files) == sorted(payloads)
