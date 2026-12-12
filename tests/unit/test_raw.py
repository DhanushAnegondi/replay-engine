import gzip
import hashlib
from datetime import date

import pytest

from replay.raw import RawIntegrityError, RawStore

DS = date(2024, 1, 15)
PAYLOAD = b'{"features": []}'


class FakeConn:
    def __init__(self):
        self.calls = []
        self.commits = 0

    def execute(self, sql, params=()):
        self.calls.append(params)

    def commit(self):
        self.commits += 1


@pytest.fixture
def store(tmp_path):
    return RawStore(tmp_path, FakeConn())


def test_land_writes_content_addressed_gzip_and_registers_it(store, tmp_path):
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    landed = store.land("usgs", DS, PAYLOAD)
    path = tmp_path / "usgs" / f"2024-01-15.{digest[:8]}.json.gz"
    assert landed.sha256 == digest
    assert landed.bytes_gz == path.stat().st_size
    assert gzip.decompress(path.read_bytes()) == PAYLOAD
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]
    assert store.conn.commits == 1
    assert len(store.conn.calls) == 1


def test_gzip_bytes_do_not_depend_on_when_or_where_they_were_written(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    RawStore(a, FakeConn()).land("usgs", DS, PAYLOAD)
    RawStore(b, FakeConn()).land("usgs", DS, PAYLOAD)
    (fa,), (fb,) = (list((r / "usgs").iterdir()) for r in (a, b))
    assert fa.read_bytes() == fb.read_bytes()
    assert fa.read_bytes()[4:8] == b"\x00\x00\x00\x00"


def test_landing_the_same_bytes_twice_keeps_one_untouched_file(store, tmp_path):
    first = store.land("usgs", DS, PAYLOAD)
    (path,) = (tmp_path / "usgs").iterdir()
    before = path.stat().st_mtime_ns
    second = store.land("usgs", DS, PAYLOAD)
    assert second == first
    assert path.stat().st_mtime_ns == before
    assert len(list((tmp_path / "usgs").iterdir())) == 1


def test_different_bytes_for_the_same_day_land_as_a_second_file(store, tmp_path):
    a = store.land("usgs", DS, PAYLOAD)
    b = store.land("usgs", DS, b'{"features": [1]}')
    assert a.sha256 != b.sha256
    assert len(list((tmp_path / "usgs").iterdir())) == 2


def test_read_returns_the_original_bytes(store):
    assert store.read(store.land("usgs", DS, PAYLOAD)) == PAYLOAD


def test_read_fails_on_a_flipped_byte(store, tmp_path):
    landed = store.land("usgs", DS, PAYLOAD * 50)
    (path,) = (tmp_path / "usgs").iterdir()
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 0xFF
    path.write_bytes(bytes(raw))
    with pytest.raises(RawIntegrityError):
        store.read(landed)


def test_read_fails_on_a_valid_gzip_with_other_content(store, tmp_path):
    landed = store.land("usgs", DS, PAYLOAD)
    (path,) = (tmp_path / "usgs").iterdir()
    path.write_bytes(gzip.compress(b'{"features": [999]}', mtime=0))
    with pytest.raises(RawIntegrityError):
        store.read(landed)


def _valid_gzip_name(payload):
    return f"2024-01-15.{hashlib.sha256(payload).hexdigest()[:8]}.json.gz"


def test_adopt_rejects_a_file_that_is_not_gzip_and_registers_nothing(store, tmp_path):
    (tmp_path / "usgs").mkdir()
    (tmp_path / "usgs" / "2024-01-15.deadbeef.json.gz").write_bytes(b"junk, not gzip")
    with pytest.raises(RawIntegrityError):
        store.adopt("usgs", DS)
    assert store.conn.calls == []


def test_adopt_rejects_a_truncated_gzip_and_registers_nothing(store, tmp_path):
    (tmp_path / "usgs").mkdir()
    path = tmp_path / "usgs" / _valid_gzip_name(PAYLOAD)
    path.write_bytes(gzip.compress(PAYLOAD, mtime=0)[:10])
    with pytest.raises(RawIntegrityError):
        store.adopt("usgs", DS)
    assert store.conn.calls == []
