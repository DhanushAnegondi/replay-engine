import gzip
import hashlib
import os
import tempfile
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path


class RawIntegrityError(ValueError):
    pass


@dataclass(frozen=True)
class LandedFile:
    source: str
    ds: date
    sha256: str
    path: str
    bytes_gz: int


class RawStore:
    def __init__(self, root, conn):
        self.root = Path(root)
        self.conn = conn

    def land(self, source, ds, payload):
        digest = hashlib.sha256(payload).hexdigest()
        relative = f"{source}/{ds.isoformat()}.{digest[:8]}.json.gz"
        path = self.root / relative
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
            with os.fdopen(fd, "wb") as out:
                out.write(gzip.compress(payload, mtime=0))
            os.replace(tmp, path)
        landed = LandedFile(source, ds, digest, relative, path.stat().st_size)
        self.conn.execute(
            "insert into raw.landed_file (source, ds, sha256, path, bytes_gz) values (%s, %s, %s, %s, %s)"
            " on conflict do nothing",
            (landed.source, landed.ds, landed.sha256, landed.path, landed.bytes_gz),
        )
        self.conn.commit()
        return landed

    def adopt(self, source, ds):
        for path in sorted((self.root / source).glob(f"{ds.isoformat()}.*.json.gz")):
            try:
                payload = gzip.decompress(path.read_bytes())
            except (OSError, EOFError, zlib.error) as err:
                raise RawIntegrityError(f"{path}: unreadable") from err
            if path.name != f"{ds.isoformat()}.{hashlib.sha256(payload).hexdigest()[:8]}.json.gz":
                raise RawIntegrityError(f"{path}: content does not match its name")
            self.land(source, ds, payload)

    def files(self, source, ds):
        rows = self.conn.execute(
            "select source, ds, sha256, path, bytes_gz from raw.landed_file"
            ' where source = %s and ds = %s order by sha256 collate "C"',
            (source, ds),
        ).fetchall()
        return [LandedFile(*row) for row in rows]

    def read(self, landed):
        try:
            payload = gzip.decompress((self.root / landed.path).read_bytes())
        except (OSError, EOFError, zlib.error) as err:
            raise RawIntegrityError(f"{landed.path}: unreadable") from err
        if hashlib.sha256(payload).hexdigest() != landed.sha256:
            raise RawIntegrityError(f"{landed.path}: content does not match its sha256")
        return payload
