import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from replay.parse import parse_quakes, parse_weather

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CITY_IDS = list(range(1, 11))


def weather_item(temp, precip=0, wind=1, hum=50, times=("2024-01-15T00:00",)):
    n = len(times)
    return {
        "hourly": {
            "time": list(times),
            "temperature_2m": temp if isinstance(temp, list) else [temp] * n,
            "precipitation": [precip] * n,
            "wind_speed_10m": [wind] * n,
            "relative_humidity_2m": [hum] * n,
        }
    }


def feature(id_="ev1", updated=1000, mag=4.5, place="X", time=0, status="reviewed", coords=(1.5, 2.5, 3.0)):
    return {
        "id": id_,
        "properties": {
            "mag": mag,
            "place": place,
            "time": time,
            "updated": updated,
            "status": status,
            "magType": "ml",
        },
        "geometry": {"coordinates": list(coords)},
    }


def quake_payload(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


def sha(text):
    return hashlib.sha256(text.encode()).digest()


def test_weather_fixture_is_240_rows_with_city_order_mapping():
    rows, rejected = parse_weather((FIXTURES / "open_meteo_2024-01-15.json").read_bytes(), CITY_IDS)
    assert (len(rows), rejected) == (240, 0)
    first = rows[0]
    assert first.city_id == 1
    assert first.ts_utc == datetime(2024, 1, 15, 0, 0)
    assert (first.temperature_2m, first.precipitation) == (Decimal("7.3"), Decimal("0.0"))
    assert (first.wind_speed_10m, first.relative_humidity_2m) == (Decimal("9.5"), Decimal("56"))
    lagos_last = [r for r in rows if r.city_id == 4][-1]
    assert lagos_last.ts_utc == datetime(2024, 1, 15, 23, 0)
    assert lagos_last.temperature_2m == Decimal("27.8")
    assert lagos_last.wind_speed_10m == Decimal("7.4")
    assert lagos_last.relative_humidity_2m == 89
    reykjavik_first = [r for r in rows if r.city_id == 10][0]
    assert (reykjavik_first.temperature_2m, reykjavik_first.wind_speed_10m) == (
        Decimal("-5.1"),
        Decimal("8.4"),
    )
    assert {r.city_id for r in rows} == set(CITY_IDS)
    assert all(sum(r.city_id == c for r in rows) == 24 for c in CITY_IDS)


def test_weather_items_map_to_city_ids_by_request_order():
    payload = json.dumps([weather_item(1), weather_item(2)]).encode()
    rows, _ = parse_weather(payload, [7, 3])
    assert [(r.city_id, r.temperature_2m) for r in rows] == [(7, Decimal("1")), (3, Decimal("2"))]


def test_weather_values_are_exact_decimals_not_floats():
    payload = (
        b'[{"hourly": {"time": ["2024-01-15T00:00"], "temperature_2m": [4567890123456789.12],'
        b' "precipitation": [0.1], "wind_speed_10m": [0.30], "relative_humidity_2m": [100]}}]'
    )
    (row,), rejected = parse_weather(payload, [1])
    assert rejected == 0
    assert row.temperature_2m == Decimal("4567890123456789.12")
    assert row.precipitation == Decimal("0.1")
    assert str(row.wind_speed_10m) == "0.30"
    assert all(
        isinstance(v, Decimal) for v in (row.temperature_2m, row.precipitation, row.relative_humidity_2m)
    )


def test_weather_null_measure_passes_through_for_the_audit_to_catch():
    payload = json.dumps([weather_item([None, 2.5], times=("2024-01-15T00:00", "2024-01-15T01:00"))]).encode()
    rows, rejected = parse_weather(payload, [1])
    assert rejected == 0
    assert [r.temperature_2m for r in rows] == [None, Decimal("2.5")]


def test_weather_rejects_bad_time_and_non_numeric_value_per_row():
    item = weather_item([1.0, "warm", 3.0], times=("2024-01-15T00:00", "2024-01-15T01:00", "not-a-time"))
    rows, rejected = parse_weather(json.dumps([item]).encode(), [1])
    assert [r.temperature_2m for r in rows] == [Decimal("1.0")]
    assert rejected == 2


@pytest.mark.parametrize(
    "payload",
    [
        json.dumps([weather_item(1)]).encode(),
        json.dumps({"error": True, "reason": "limit"}).encode(),
        json.dumps([{"hourly": {"time": ["2024-01-15T00:00"], "temperature_2m": []}}]).encode(),
    ],
)
def test_weather_contract_break_raises(payload):
    with pytest.raises(ValueError):
        parse_weather(payload, [1, 2])


def test_quake_fixture_has_66_unique_rows_with_hand_checked_fields():
    rows, rejected = parse_quakes((FIXTURES / "usgs_2024-01-15.json").read_bytes())
    assert (len(rows), rejected) == (66, 0)
    by_id = {r.event_id: r for r in rows}
    r = by_id["us7000lxxq"]
    assert r.updated_ms == 1711733877040
    assert r.origin_ts_utc == datetime(2024, 1, 15, 0, 7, 32, 921000)
    assert (r.magnitude, r.mag_type, r.status) == (Decimal("2.5"), "ml", "reviewed")
    assert r.place == "61 km ENE of King Cove, Alaska"
    assert (r.longitude, r.latitude, r.depth_km) == (
        Decimal("-161.5032"),
        Decimal("55.3567"),
        Decimal("120.392"),
    )
    assert [x.event_id for x in rows] == sorted(by_id)


def test_quake_row_sha_is_sha256_of_the_pinned_text_format():
    payload = quake_payload(feature(updated=1000, mag=4.5, place="O'Brien", time=1705277252921))
    (row,), _ = parse_quakes(payload)
    text = "'ev1'|1000|2024-01-15T00:07:32.921000|4.500|'ml'|'O''Brien'|2.5000000|1.5000000|3.000|'reviewed'"
    assert row.row_sha256 == sha(text)


def test_quake_row_text_skips_null_numbers_and_escapes_backslash():
    payload = quake_payload(feature(mag=None, place="a\\b", time=0))
    (row,), _ = parse_quakes(payload)
    text = "'ev1'|1000|1970-01-01T00:00:00.000000|'ml'|E'a\\\\b'|2.5000000|1.5000000|3.000|'reviewed'"
    assert row.row_sha256 == sha(text)
    assert row.magnitude is None


def test_quake_row_text_rounds_half_away_from_zero_to_column_scale():
    payload = quake_payload(feature(mag=-0.0004, coords=(1.00000005, 2, -0.0005)))
    (row,), _ = parse_quakes(payload)
    text = "'ev1'|1000|1970-01-01T00:00:00.000000|0.000|'ml'|'X'|2.0000000|1.0000001|-0.001|'reviewed'"
    assert row.row_sha256 == sha(text)


def test_quake_deleted_revision_parses_with_no_mag_type_or_place_and_wins_on_updated():
    gone = feature(id_="gone", updated=2000, place=None, status="deleted")
    gone["properties"]["magType"] = None
    rows, rejected = parse_quakes(quake_payload(feature(id_="gone", updated=1000), gone))
    assert rejected == 0
    assert [(r.event_id, r.updated_ms, r.status, r.mag_type, r.place) for r in rows] == [
        ("gone", 2000, "deleted", None, None)
    ]


def test_quake_duplicate_id_keeps_highest_updated():
    payload = quake_payload(
        feature(updated=2000, mag=5.5), feature(updated=3000, mag=6.5), feature(updated=1000, mag=4.5)
    )
    rows, rejected = parse_quakes(payload)
    assert (len(rows), rejected) == (1, 0)
    assert (rows[0].updated_ms, rows[0].magnitude) == (3000, Decimal("6.5"))


def test_quake_duplicate_with_same_updated_keeps_highest_row_sha():
    a, b = feature(updated=1000, mag=4.5), feature(updated=1000, mag=4.6)
    sha_a = sha("'ev1'|1000|1970-01-01T00:00:00.000000|4.500|'ml'|'X'|2.5000000|1.5000000|3.000|'reviewed'")
    sha_b = sha("'ev1'|1000|1970-01-01T00:00:00.000000|4.600|'ml'|'X'|2.5000000|1.5000000|3.000|'reviewed'")
    winner = Decimal("4.5") if sha_a > sha_b else Decimal("4.6")
    for features in ([a, b], [b, a]):
        (row,), _ = parse_quakes(quake_payload(*features))
        assert row.magnitude == winner


def test_quake_rejects_missing_id_or_updated_before_dedup():
    no_id = feature(updated=9000)
    del no_id["id"]
    no_updated = feature(updated=0)
    del no_updated["properties"]["updated"]
    payload = quake_payload(
        feature(updated=1000), no_id, no_updated, feature(id_="", updated=1), feature(id_="ev2", updated=None)
    )
    rows, rejected = parse_quakes(payload)
    assert [(r.event_id, r.updated_ms) for r in rows] == [("ev1", 1000)]
    assert rejected == 4


def test_quake_reject_logs_the_feature_id(caplog):
    bad_mag = feature(id_="ev-bad", mag="big")
    no_updated = feature(id_="ev-no-updated")
    del no_updated["properties"]["updated"]
    with caplog.at_level("WARNING", logger="replay.parse"):
        parse_quakes(quake_payload(feature(), bad_mag, no_updated))
    assert [r.getMessage().split(" rejected")[0] for r in caplog.records] == [
        "quake feature ev-bad",
        "quake feature ev-no-updated",
    ]


def test_quake_reject_of_a_feature_without_id_logs_none(caplog):
    no_id = feature()
    del no_id["id"]
    with caplog.at_level("WARNING", logger="replay.parse"):
        parse_quakes(quake_payload(no_id))
    assert [r.getMessage().split(" rejected")[0] for r in caplog.records] == ["quake feature None"]


def test_quake_rejects_non_numeric_measure_and_missing_geometry():
    bad_mag = feature(id_="ev2", mag="big")
    no_geometry = feature(id_="ev3")
    del no_geometry["geometry"]
    rows, rejected = parse_quakes(quake_payload(feature(), bad_mag, no_geometry))
    assert [r.event_id for r in rows] == ["ev1"]
    assert rejected == 2


@pytest.mark.parametrize("payload", [b"[]", b'{"features": 3}', b"not json"])
def test_quake_contract_break_raises(payload):
    with pytest.raises(ValueError):
        parse_quakes(payload)
