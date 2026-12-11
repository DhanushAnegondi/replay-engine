import json
from pathlib import Path

from replay.parse import parse_quakes

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "usgs_2024-01-15.json"
INSERT = (
    "insert into stage.quake_event (ds, event_id, updated_ms, origin_ts_utc, magnitude, mag_type, place,"
    " latitude, longitude, depth_km, status, row_sha256)"
    " values ('2024-01-15', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
SQL_SHA = (
    "select event_id, sha256(convert_to(ops.quake_row_text(event_id, updated_ms, origin_ts_utc, magnitude,"
    " mag_type, place, latitude, longitude, depth_km, status), 'UTF8')) from stage.quake_event"
)


def odd(id_, mag, place, coords):
    return {
        "id": id_,
        "properties": {
            "mag": mag,
            "place": place,
            "time": 1705277252921,
            "updated": 5,
            "status": "automatic",
            "magType": None,
        },
        "geometry": {"coordinates": coords},
    }


def test_python_row_sha_equals_the_sha_postgres_computes_from_the_stage_row(conn):
    payload = json.loads(FIXTURE.read_bytes())
    payload["features"] += [
        odd("q1", 4.5, "O'Brien \\ place", [1.00000005, 2, -0.0005]),
        odd("q2", None, None, [-0.00000004, 89.99999995, 700.1234567]),
        odd("q3", -0.0004, "plain", [179.99999995, -0.5, 0]),
    ]
    rows, rejected = parse_quakes(json.dumps(payload).encode())
    assert (len(rows), rejected) == (69, 0)
    conn.cursor().executemany(INSERT, [tuple(r) for r in rows])
    stored = {r.event_id: r.row_sha256 for r in rows}
    seen = dict(conn.execute(SQL_SHA).fetchall())
    assert {k: bytes(v) for k, v in seen.items()} == stored
