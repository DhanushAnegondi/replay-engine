import hashlib
import json
import logging
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

log = logging.getLogger(__name__)
EPOCH = datetime(1970, 1, 1)
WEATHER_FIELDS = ("temperature_2m", "precipitation", "wind_speed_10m", "relative_humidity_2m")


class WeatherRow(NamedTuple):
    city_id: int
    ts_utc: datetime
    temperature_2m: Decimal | None
    precipitation: Decimal | None
    wind_speed_10m: Decimal | None
    relative_humidity_2m: Decimal | None


class QuakeRow(NamedTuple):
    event_id: str
    updated_ms: int
    origin_ts_utc: datetime | None
    magnitude: Decimal | None
    mag_type: str | None
    place: str | None
    latitude: Decimal | None
    longitude: Decimal | None
    depth_km: Decimal | None
    status: str | None
    row_sha256: bytes


def _num(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise ValueError(f"not a number: {value!r}")
    return Decimal(value)


def _text(value):
    if value is not None and not isinstance(value, str):
        raise ValueError(f"not a string: {value!r}")
    return value


def parse_weather(payload, city_ids):
    items = json.loads(payload, parse_float=Decimal)
    if not isinstance(items, list) or len(items) != len(city_ids):
        raise ValueError(f"expected a list of {len(city_ids)} locations in request order")
    rows, rejected = [], 0
    for city_id, item in zip(city_ids, items, strict=True):
        try:
            series = [item["hourly"][key] for key in ("time", *WEATHER_FIELDS)]
            if len({len(s) for s in series}) != 1:
                raise ValueError("hourly arrays differ in length")
        except (KeyError, TypeError) as err:
            raise ValueError("location has no usable hourly block") from err
        for time, *values in zip(*series, strict=True):
            try:
                rows.append(WeatherRow(city_id, datetime.fromisoformat(time), *map(_num, values)))
            except (ValueError, TypeError):
                rejected += 1
    return rows, rejected


def _scaled(value, scale):
    if value is None:
        return None
    rounded = value.quantize(Decimal(1).scaleb(-scale), ROUND_HALF_UP)
    return format(abs(rounded) if rounded.is_zero() else rounded, "f")


def _literal(value):
    if value is None:
        return "NULL"
    quoted = value.replace("'", "''")
    return "E'" + quoted.replace("\\", "\\\\") + "'" if "\\" in value else f"'{quoted}'"


def _quake(feature):
    props = feature["properties"]
    lon, lat, depth = feature["geometry"]["coordinates"]
    event_id, updated = feature["id"], props["updated"]
    if not isinstance(event_id, str) or not event_id:
        raise ValueError("event id missing")
    if isinstance(updated, bool) or not isinstance(updated, int):
        raise ValueError("updated missing")
    fields = {
        "origin": None if props.get("time") is None else EPOCH + timedelta(milliseconds=props["time"]),
        "magnitude": _num(props.get("mag")),
        "mag_type": _text(props.get("magType")),
        "place": _text(props.get("place")),
        "latitude": _num(lat),
        "longitude": _num(lon),
        "depth": _num(depth),
        "status": _text(props.get("status")),
    }
    parts = [
        _literal(event_id),
        updated,
        fields["origin"] and fields["origin"].strftime("%Y-%m-%dT%H:%M:%S.%f"),
        _scaled(fields["magnitude"], 3),
        _literal(fields["mag_type"]),
        _literal(fields["place"]),
        _scaled(fields["latitude"], 7),
        _scaled(fields["longitude"], 7),
        _scaled(fields["depth"], 3),
        _literal(fields["status"]),
    ]
    row_sha = hashlib.sha256("|".join(str(p) for p in parts if p is not None).encode()).digest()
    return QuakeRow(
        event_id,
        updated,
        fields["origin"],
        fields["magnitude"],
        fields["mag_type"],
        fields["place"],
        fields["latitude"],
        fields["longitude"],
        fields["depth"],
        fields["status"],
        row_sha,
    )


def parse_quakes(payload):
    document = json.loads(payload, parse_float=Decimal)
    if not isinstance(document, dict) or not isinstance(document.get("features"), list):
        raise ValueError("not a GeoJSON FeatureCollection")
    newest, rejected = {}, 0
    for feature in document["features"]:
        try:
            row = _quake(feature)
        except (KeyError, TypeError, ValueError, ArithmeticError) as err:
            rejected += 1
            log.warning(
                "quake feature %s rejected: %r", feature.get("id") if isinstance(feature, dict) else None, err
            )
            continue
        kept = newest.get(row.event_id)
        if kept is None or (row.updated_ms, row.row_sha256) > (kept.updated_ms, kept.row_sha256):
            newest[row.event_id] = row
    return sorted(newest.values(), key=lambda r: r.event_id), rejected
