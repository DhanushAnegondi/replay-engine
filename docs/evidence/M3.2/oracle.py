#!/usr/bin/env python3
"""Independent M3.2 fact-checker oracle for replay-engine warehouse.

Uses ONLY Python standard library + read-only psql queries against Postgres.
Does NOT import anything from src/ or any project code.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SEED = 20240331
DATE_START = dt.date(2024, 1, 1)
DATE_END = dt.date(2024, 3, 31)
N_WEATHER_PAIRS = 6
N_QUAKE_DAYS = 3
MAX_API_REQUESTS = 14  # strictly under 15
POLITE_DELAY_SEC = 0.5
USER_AGENT = "replay-engine-m3.2-independent-oracle/1.0"

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]  # docs/evidence/M3.2 -> repo root
OUT_MD = SCRIPT_DIR / "oracle.md"


class RequestBudget:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.history: list[dict] = []

    def get_json(self, url: str, purpose: str) -> tuple[int, dict | None]:
        if len(self.history) >= self.limit:
            raise RuntimeError(
                f"API request budget exceeded ({self.limit}); refusing to fetch {url}"
            )
        if self.history:
            time.sleep(POLITE_DELAY_SEC)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
                body = resp.read().decode("utf-8")
                elapsed_ms = round((time.monotonic() - t0) * 1000)
                self.history.append(
                    {
                        "idx": len(self.history) + 1,
                        "purpose": purpose,
                        "url": url,
                        "status": status,
                        "elapsed_ms": elapsed_ms,
                    }
                )
                return status, json.loads(body)
        except urllib.error.HTTPError as exc:
            elapsed_ms = round((time.monotonic() - t0) * 1000)
            self.history.append(
                {
                    "idx": len(self.history) + 1,
                    "purpose": purpose,
                    "url": url,
                    "status": exc.code,
                    "elapsed_ms": elapsed_ms,
                }
            )
            return exc.code, None


def psql_json(sql: str) -> list[dict]:
    """Execute a read-only SQL query returning rows as JSON array."""
    wrapped = f"SELECT coalesce(json_agg(t), '[]'::json) FROM ({sql.strip().rstrip(';')}) t;"
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "postgres",
        "-d",
        "warehouse",
        "-Atq",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        wrapped,
    ]
    res = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    out = res.stdout.strip()
    if not out:
        return []
    return json.loads(out)


def q1(val: object) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def q2(val: object) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q3(val: object) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def epoch_ms_to_iso_ms(ms: int) -> str:
    ts = dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms)
    return ts.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ts.microsecond // 1000:03d}"


def epoch_ms_to_date(ms: int) -> str:
    ts = dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms)
    return ts.strftime("%Y-%m-%d")


def main() -> int:
    run_started_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    budget = RequestBudget(MAX_API_REQUESTS)

    # 1. Load cities and sample with fixed seed
    cities = psql_json(
        """
        SELECT city_id, name, country_code, latitude::text AS latitude, longitude::text AS longitude
        FROM core.city
        ORDER BY city_id
        """
    )
    n_days = (DATE_END - DATE_START).days + 1
    all_dates = [DATE_START + dt.timedelta(days=i) for i in range(n_days)]
    all_pairs = [(c, d) for c in cities for d in all_dates]

    rng = random.Random(SEED)
    sampled_weather_pairs = rng.sample(all_pairs, N_WEATHER_PAIRS)
    sampled_quake_days = rng.sample(all_dates, N_QUAKE_DAYS)

    # Query warehouse global max updated_ms for 2024 Q1 quakes (diagnostic context)
    quake_meta = psql_json(
        """
        SELECT max(updated_ms) AS max_updated_ms
        FROM core.quake_event
        WHERE ds BETWEEN '2024-01-01' AND '2024-03-31'
        """
    )
    wh_q1_max_updated_ms = int(quake_meta[0]["max_updated_ms"]) if quake_meta and quake_meta[0]["max_updated_ms"] else 0

    # 2. Weather checks (hourly + daily mart)
    weather_hourly_results: list[dict] = []
    weather_daily_results: list[dict] = []
    hourly_mismatches: list[dict] = []
    daily_mismatches: list[dict] = []

    total_hourly_rows_checked = 0
    total_hourly_rows_matched = 0
    total_hourly_cells_checked = 0
    total_hourly_cells_matched = 0
    total_daily_rows_checked = 0
    total_daily_rows_matched = 0
    total_daily_cells_checked = 0
    total_daily_cells_matched = 0

    for city, ds in sampled_weather_pairs:
        ds_str = ds.isoformat()
        city_id = int(city["city_id"])
        city_name = city["name"]
        lat = city["latitude"]
        lon = city["longitude"]

        params = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "start_date": ds_str,
                "end_date": ds_str,
                "hourly": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
                "models": "era5",
                "timezone": "UTC",
            }
        )
        url = f"https://archive-api.open-meteo.com/v1/archive?{params}"
        status, payload = budget.get_json(url, f"weather {city_name} {ds_str}")
        if status != 200 or not payload or "hourly" not in payload:
            raise RuntimeError(f"Open-Meteo request failed: status={status} url={url}")

        hourly = payload["hourly"]
        units = payload.get("hourly_units", {})
        api_times = hourly["time"]
        api_by_time: dict[str, dict] = {}
        for i, ts_str in enumerate(api_times):
            api_by_time[ts_str] = {
                "temperature_2m": q1(hourly["temperature_2m"][i]),
                "relative_humidity_2m": int(round(hourly["relative_humidity_2m"][i])),
                "precipitation": q1(hourly["precipitation"][i]),
                "wind_speed_10m": q1(hourly["wind_speed_10m"][i]),
                "raw_temperature_2m": hourly["temperature_2m"][i],
                "raw_relative_humidity_2m": hourly["relative_humidity_2m"][i],
                "raw_precipitation": hourly["precipitation"][i],
                "raw_wind_speed_10m": hourly["wind_speed_10m"][i],
            }

        db_hourly_rows = psql_json(
            f"""
            SELECT
                to_char(ts_utc, 'YYYY-MM-DD"T"HH24:MI') AS ts_utc,
                temperature_2m::text AS temperature_2m,
                relative_humidity_2m,
                precipitation::text AS precipitation,
                wind_speed_10m::text AS wind_speed_10m
            FROM core.weather_hourly
            WHERE city_id = {city_id} AND ds = DATE '{ds_str}'
            ORDER BY ts_utc
            """
        )
        db_by_time: dict[str, dict] = {}
        for r in db_hourly_rows:
            db_by_time[r["ts_utc"]] = {
                "temperature_2m": Decimal(r["temperature_2m"]),
                "relative_humidity_2m": int(r["relative_humidity_2m"]),
                "precipitation": Decimal(r["precipitation"]),
                "wind_speed_10m": Decimal(r["wind_speed_10m"]),
            }

        all_ts = sorted(set(api_by_time.keys()) | set(db_by_time.keys()))
        pair_rows_matched = 0
        pair_cells_matched = 0
        pair_cells_total = 0
        col_matches = {
            "temperature_2m": 0,
            "relative_humidity_2m": 0,
            "precipitation": 0,
            "wind_speed_10m": 0,
        }
        hour_records = []

        for ts_str in all_ts:
            total_hourly_rows_checked += 1
            a = api_by_time.get(ts_str)
            d = db_by_time.get(ts_str)
            row_ok = True
            for col in ("temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"):
                pair_cells_total += 1
                total_hourly_cells_checked += 1
                a_val = a[col] if a else None
                d_val = d[col] if d else None
                if a is not None and d is not None and a_val == d_val:
                    pair_cells_matched += 1
                    total_hourly_cells_matched += 1
                    col_matches[col] += 1
                else:
                    row_ok = False
                    hourly_mismatches.append(
                        {
                            "city": city_name,
                            "city_id": city_id,
                            "ds": ds_str,
                            "ts_utc": ts_str,
                            "column": col,
                            "expected_api": str(a_val),
                            "actual_db": str(d_val),
                        }
                    )
            if row_ok:
                pair_rows_matched += 1
                total_hourly_rows_matched += 1
            hour_records.append(
                {
                    "ts_utc": ts_str,
                    "api": a,
                    "db": d,
                    "ok": row_ok,
                }
            )

        weather_hourly_results.append(
            {
                "city_id": city_id,
                "city_name": city_name,
                "lat": lat,
                "lon": lon,
                "ds": ds_str,
                "url": url,
                "units": units,
                "api_hours": len(api_by_time),
                "db_hours": len(db_by_time),
                "rows_matched": pair_rows_matched,
                "rows_total": len(all_ts),
                "cells_matched": pair_cells_matched,
                "cells_total": pair_cells_total,
                "col_matches": col_matches,
                "hour_records": hour_records,
            }
        )

        # Recompute mart.weather_daily by hand from API hourly values
        temps = [api_by_time[t]["temperature_2m"] for t in sorted(api_by_time.keys())]
        precips = [api_by_time[t]["precipitation"] for t in sorted(api_by_time.keys())]
        winds = [api_by_time[t]["wind_speed_10m"] for t in sorted(api_by_time.keys())]

        expected_daily = {
            "hours": len(temps),
            "temp_min": min(temps),
            "temp_max": max(temps),
            "temp_mean": q2(sum(temps, Decimal("0")) / Decimal(len(temps))),
            "precip_sum": q1(sum(precips, Decimal("0"))),
            "wind_max": max(winds),
        }

        db_daily_rows = psql_json(
            f"""
            SELECT
                hours,
                temp_min::text AS temp_min,
                temp_max::text AS temp_max,
                temp_mean::text AS temp_mean,
                precip_sum::text AS precip_sum,
                wind_max::text AS wind_max
            FROM mart.weather_daily
            WHERE city_id = {city_id} AND ds = DATE '{ds_str}'
            """
        )
        total_daily_rows_checked += 1
        actual_daily = None
        if db_daily_rows:
            r = db_daily_rows[0]
            actual_daily = {
                "hours": int(r["hours"]),
                "temp_min": Decimal(r["temp_min"]),
                "temp_max": Decimal(r["temp_max"]),
                "temp_mean": Decimal(r["temp_mean"]),
                "precip_sum": Decimal(r["precip_sum"]),
                "wind_max": Decimal(r["wind_max"]),
            }

        daily_ok = True
        daily_cols_matched = 0
        for col in ("hours", "temp_min", "temp_max", "temp_mean", "precip_sum", "wind_max"):
            total_daily_cells_checked += 1
            exp_v = expected_daily[col]
            act_v = actual_daily[col] if actual_daily else None
            if actual_daily is not None and exp_v == act_v:
                total_daily_cells_matched += 1
                daily_cols_matched += 1
            else:
                daily_ok = False
                daily_mismatches.append(
                    {
                        "city": city_name,
                        "city_id": city_id,
                        "ds": ds_str,
                        "column": col,
                        "expected_recomputed": str(exp_v),
                        "actual_mart": str(act_v),
                    }
                )
        if daily_ok:
            total_daily_rows_matched += 1

        weather_daily_results.append(
            {
                "city_id": city_id,
                "city_name": city_name,
                "ds": ds_str,
                "expected": expected_daily,
                "actual": actual_daily,
                "cols_matched": daily_cols_matched,
                "ok": daily_ok,
            }
        )

    # 3. Quake checks (3 days)
    quake_day_results: list[dict] = []
    quake_differences: list[dict] = []

    total_quake_events_in_both = 0
    total_quake_events_exact = 0
    total_quake_field_checks = 0
    total_quake_field_matches = 0

    for ds in sampled_quake_days:
        ds_str = ds.isoformat()
        next_ds_str = (ds + dt.timedelta(days=1)).isoformat()
        params = urllib.parse.urlencode(
            {
                "format": "geojson",
                "starttime": ds_str,
                "endtime": next_ds_str,
                "minmagnitude": "2.5",
            }
        )
        url = f"https://earthquake.usgs.gov/fdsnws/event/1/query?{params}"
        status, payload = budget.get_json(url, f"quakes {ds_str}")
        if status != 200 or not payload or "features" not in payload:
            raise RuntimeError(f"USGS request failed: status={status} url={url}")

        api_events: dict[str, dict] = {}
        for feat in payload["features"]:
            eid = str(feat["id"])
            props = feat["properties"]
            coords = feat["geometry"]["coordinates"]
            time_ms = int(props["time"])
            updated_ms = int(props["updated"])
            mag = q3(props["mag"]) if props.get("mag") is not None else None
            depth = q3(coords[2]) if len(coords) > 2 and coords[2] is not None else None
            api_events[eid] = {
                "event_id": eid,
                "updated_ms": updated_ms,
                "time_ms": time_ms,
                "origin_ts_utc": epoch_ms_to_iso_ms(time_ms),
                "origin_ds": epoch_ms_to_date(time_ms),
                "magnitude": mag,
                "depth_km": depth,
                "mag_type": props.get("magType"),
                "status": props.get("status"),
            }

        db_rows = psql_json(
            f"""
            SELECT
                event_id,
                updated_ms,
                to_char(origin_ts_utc, 'YYYY-MM-DD"T"HH24:MI:SS.MS') AS origin_ts_utc,
                ds::text AS ds,
                magnitude::text AS magnitude,
                depth_km::text AS depth_km,
                mag_type,
                status
            FROM core.quake_event
            WHERE ds = DATE '{ds_str}'
            ORDER BY origin_ts_utc, event_id
            """
        )
        db_events: dict[str, dict] = {}
        for r in db_rows:
            db_events[r["event_id"]] = {
                "event_id": r["event_id"],
                "updated_ms": int(r["updated_ms"]),
                "origin_ts_utc": r["origin_ts_utc"],
                "ds": r["ds"],
                "magnitude": Decimal(r["magnitude"]),
                "depth_km": Decimal(r["depth_km"]),
                "mag_type": r["mag_type"],
                "status": r["status"],
            }

        api_ids = set(api_events.keys())
        db_ids = set(db_events.keys())
        in_both = sorted(api_ids & db_ids)
        only_in_api = sorted(api_ids - db_ids)
        only_in_db = sorted(db_ids - api_ids)

        day_exact = 0
        day_revised = 0
        day_unexplained = 0
        day_field_matches = 0
        day_field_total = 0

        for eid in in_both:
            total_quake_events_in_both += 1
            a = api_events[eid]
            d = db_events[eid]
            diffs = []
            for field in ("magnitude", "depth_km", "origin_ts_utc"):
                day_field_total += 1
                total_quake_field_checks += 1
                if a[field] == d[field]:
                    day_field_matches += 1
                    total_quake_field_matches += 1
                else:
                    diffs.append((field, str(a[field]), str(d[field])))

            if not diffs:
                day_exact += 1
                total_quake_events_exact += 1
            else:
                if a["updated_ms"] > d["updated_ms"]:
                    classification = "revised_later"
                    explained = True
                    day_revised += 1
                    note = (
                        f"API updated_ms={a['updated_ms']} ({epoch_ms_to_iso_ms(a['updated_ms'])}) > "
                        f"DB updated_ms={d['updated_ms']} ({epoch_ms_to_iso_ms(d['updated_ms'])})"
                    )
                else:
                    classification = "real_mismatch"
                    explained = False
                    day_unexplained += 1
                    note = (
                        f"API updated_ms={a['updated_ms']} <= DB updated_ms={d['updated_ms']} "
                        f"but values differ"
                    )
                for field, exp_v, act_v in diffs:
                    quake_differences.append(
                        {
                            "ds": ds_str,
                            "event_id": eid,
                            "diff_type": f"field:{field}",
                            "expected_api": exp_v,
                            "actual_db": act_v,
                            "api_updated_ms": a["updated_ms"],
                            "db_updated_ms": d["updated_ms"],
                            "classification": classification,
                            "explained": explained,
                            "note": note,
                        }
                    )

        for eid in only_in_api:
            a = api_events[eid]
            # Check if event exists in DB on another ds
            other = psql_json(
                f"""
                SELECT event_id, ds::text AS ds, updated_ms,
                       to_char(origin_ts_utc, 'YYYY-MM-DD"T"HH24:MI:SS.MS') AS origin_ts_utc,
                       magnitude::text AS magnitude, depth_km::text AS depth_km
                FROM core.quake_event
                WHERE event_id = '{eid.replace("'", "''")}'
                """
            )
            if a["origin_ds"] != ds_str:
                # Boundary event at exact endtime 00:00:00.000 of ds+1
                classification = "boundary_next_day"
                explained = bool(other and other[0]["ds"] == a["origin_ds"])
                note = (
                    f"USGS endtime inclusive returned event with origin_ts_utc={a['origin_ts_utc']} "
                    f"(ds={a['origin_ds']}); present in DB under ds={other[0]['ds'] if other else 'MISSING'}"
                )
            elif other:
                d_other = other[0]
                if a["updated_ms"] > int(d_other["updated_ms"]):
                    classification = "revised_later"
                    explained = True
                    day_revised += 1
                    note = (
                        f"Present in DB on ds={d_other['ds']} (origin={d_other['origin_ts_utc']}, "
                        f"db_updated_ms={d_other['updated_ms']}); API updated_ms={a['updated_ms']} moved origin to {a['origin_ts_utc']}"
                    )
                else:
                    classification = "real_mismatch"
                    explained = False
                    day_unexplained += 1
                    note = (
                        f"Present in DB on ds={d_other['ds']} with db_updated_ms={d_other['updated_ms']} >= API updated_ms={a['updated_ms']}"
                    )
            else:
                if a["updated_ms"] > wh_q1_max_updated_ms:
                    classification = "revised_later"
                    explained = True
                    day_revised += 1
                    note = (
                        f"API updated_ms={a['updated_ms']} ({epoch_ms_to_iso_ms(a['updated_ms'])}) > "
                        f"warehouse Q1 max updated_ms={wh_q1_max_updated_ms} (added or mag revised >=2.5 after load)"
                    )
                else:
                    classification = "real_mismatch"
                    explained = False
                    day_unexplained += 1
                    note = (
                        f"Missing from DB; API updated_ms={a['updated_ms']} ({epoch_ms_to_iso_ms(a['updated_ms'])}) <= "
                        f"warehouse Q1 max updated_ms={wh_q1_max_updated_ms}"
                    )
            quake_differences.append(
                {
                    "ds": ds_str,
                    "event_id": eid,
                    "diff_type": "only_in_api",
                    "expected_api": f"mag={a['magnitude']}, depth={a['depth_km']}, time={a['origin_ts_utc']}",
                    "actual_db": f"not on ds={ds_str}",
                    "api_updated_ms": a["updated_ms"],
                    "db_updated_ms": int(other[0]["updated_ms"]) if other else None,
                    "classification": classification,
                    "explained": explained,
                    "note": note,
                }
            )

        for eid in only_in_db:
            d = db_events[eid]
            # If budget allows, probe single eventid on USGS to classify deleted vs revised out of filter
            classification = "real_mismatch"
            explained = False
            api_upd = None
            note = "Present in DB, absent from USGS day query"
            if len(budget.history) < budget.limit:
                ev_url = f"https://earthquake.usgs.gov/fdsnws/event/1/query?{urllib.parse.urlencode({'format': 'geojson', 'eventid': eid})}"
                ev_status, ev_payload = budget.get_json(ev_url, f"quake single-event check {eid}")
                if ev_status in (404, 410):
                    classification = "deleted"
                    explained = True
                    note = f"USGS single-event query returned HTTP {ev_status} (event deleted)"
                elif ev_status == 200 and ev_payload and "properties" in ev_payload:
                    p = ev_payload["properties"]
                    api_upd = int(p["updated"])
                    api_mag = q3(p["mag"]) if p.get("mag") is not None else None
                    api_time = epoch_ms_to_iso_ms(int(p["time"]))
                    api_ds = epoch_ms_to_date(int(p["time"]))
                    if api_upd > d["updated_ms"] and (
                        api_mag is None or api_mag < Decimal("2.5") or api_ds != ds_str
                    ):
                        classification = "revised_later"
                        explained = True
                        day_revised += 1
                        note = (
                            f"Revised after load (api_updated_ms={api_upd} > db_updated_ms={d['updated_ms']}): "
                            f"now mag={api_mag}, origin={api_time}"
                        )
                    else:
                        classification = "real_mismatch"
                        explained = False
                        day_unexplained += 1
                        note = (
                            f"Still in USGS (status=200, api_updated_ms={api_upd}, mag={api_mag}, origin={api_time}) "
                            f"but missed day query"
                        )
                else:
                    day_unexplained += 1
                    note = f"USGS single-event probe returned HTTP {ev_status}"
            else:
                day_unexplained += 1
                note = "Present in DB, absent from USGS day query (API budget exhausted; could not probe eventid)"

            quake_differences.append(
                {
                    "ds": ds_str,
                    "event_id": eid,
                    "diff_type": "only_in_db",
                    "expected_api": "absent from day query",
                    "actual_db": f"mag={d['magnitude']}, depth={d['depth_km']}, time={d['origin_ts_utc']}",
                    "api_updated_ms": api_upd,
                    "db_updated_ms": d["updated_ms"],
                    "classification": classification,
                    "explained": explained,
                    "note": note,
                }
            )

        quake_day_results.append(
            {
                "ds": ds_str,
                "next_ds": next_ds_str,
                "url": url,
                "api_count": len(api_events),
                "db_count": len(db_events),
                "in_both": len(in_both),
                "only_in_api": len(only_in_api),
                "only_in_db": len(only_in_db),
                "exact_events": day_exact,
                "revised_or_explained": sum(
                    1 for qd in quake_differences if qd["ds"] == ds_str and qd["explained"]
                ),
                "unexplained": sum(
                    1 for qd in quake_differences if qd["ds"] == ds_str and not qd["explained"]
                ),
                "field_matches": day_field_matches,
                "field_total": day_field_total,
            }
        )

    # Compute overall verdict
    unexplained_quake_diffs = [qd for qd in quake_differences if not qd["explained"]]
    explained_quake_diffs = [qd for qd in quake_differences if qd["explained"]]
    total_unexplained = (
        len(hourly_mismatches) + len(daily_mismatches) + len(unexplained_quake_diffs)
    )
    verdict = "PASS" if total_unexplained == 0 else "FAIL"

    # Build oracle.md
    lines: list[str] = []
    lines.append("# M3.2 Independent Fact-Check Oracle Report")
    lines.append("")
    lines.append(f"- **Run timestamp (UTC):** `{run_started_utc}`")
    lines.append(f"- **Fixed PRNG seed:** `{SEED}` (`random.Random({SEED})`, Python {sys.version.split()[0]})")
    lines.append("- **Independence:** Standalone Python stdlib script (`docs/evidence/M3.2/oracle.py`); zero imports from `src/`; read-only `psql` queries against `warehouse`.")
    lines.append(f"- **Total external API requests:** `{len(budget.history)}` sequential requests (budget `< 15`, `{POLITE_DELAY_SEC}s` delay between requests).")
    lines.append(f"- **Verdict:** **{verdict}** (`{total_unexplained}` unexplained differences)")
    lines.append("")

    lines.append("## 1. Sampled Scope (Deterministic from Seed)")
    lines.append("")
    lines.append("### Weather `(city, ds)` pairs (6 of 910 in `2024-01-01..2024-03-31`)")
    lines.append("")
    lines.append("| # | city_id | City | Latitude | Longitude | ds |")
    lines.append("|---:|---:|---|---:|---:|---|")
    for idx, w in enumerate(weather_hourly_results, 1):
        lines.append(
            f"| {idx} | {w['city_id']} | {w['city_name']} | {w['lat']} | {w['lon']} | {w['ds']} |"
        )
    lines.append("")
    lines.append("### Quake days (3 of 91 in `2024-01-01..2024-03-31`)")
    lines.append("")
    lines.append("| # | ds | USGS window (`[starttime, endtime]`) |")
    lines.append("|---:|---|---|")
    for idx, q in enumerate(quake_day_results, 1):
        lines.append(f"| {idx} | {q['ds']} | `{q['ds']}` .. `{q['next_ds']}` |")
    lines.append("")

    lines.append("## 2. External API Requests Log")
    lines.append("")
    lines.append("| # | Purpose | HTTP | Latency (ms) | URL |")
    lines.append("|---:|---|---:|---:|---|")
    for h in budget.history:
        lines.append(
            f"| {h['idx']} | {h['purpose']} | {h['status']} | {h['elapsed_ms']} | `{h['url']}` |"
        )
    lines.append("")

    lines.append("## 3. Check 1 — Weather Hourly (`core.weather_hourly` vs Open-Meteo ERA5)")
    lines.append("")
    lines.append(
        f"Summary: **{total_hourly_rows_matched}/{total_hourly_rows_checked}** hourly rows exact match; "
        f"**{total_hourly_cells_matched}/{total_hourly_cells_checked}** metric cells exact match "
        f"(at API 1-decimal scale for `temperature_2m`, `precipitation`, `wind_speed_10m` and integer for `relative_humidity_2m`)."
    )
    lines.append("")
    lines.append("| City | ds | Expected Hours (API) | Actual Hours (DB) | Rows Matched | temp_2m | rh_2m | precip | wind_10m | API Units | Status |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for w in weather_hourly_results:
        cm = w["col_matches"]
        units_s = ", ".join(
            f"{k}={w['units'].get(k, '?')}"
            for k in ("temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m")
        )
        st = "PASS" if w["cells_matched"] == w["cells_total"] and w["api_hours"] == 24 and w["db_hours"] == 24 else "FAIL"
        lines.append(
            f"| {w['city_name']} ({w['city_id']}) | {w['ds']} | {w['api_hours']} | {w['db_hours']} | "
            f"{w['rows_matched']}/{w['rows_total']} | {cm['temperature_2m']}/24 | {cm['relative_humidity_2m']}/24 | "
            f"{cm['precipitation']}/24 | {cm['wind_speed_10m']}/24 | `{units_s}` | {st} |"
        )
    lines.append("")

    if hourly_mismatches:
        lines.append("### Hourly Mismatches")
        lines.append("")
        lines.append("| City | ds | ts_utc | Column | Expected (API) | Actual (DB) |")
        lines.append("|---|---|---|---|---:|---:|")
        for m in hourly_mismatches:
            lines.append(
                f"| {m['city']} ({m['city_id']}) | {m['ds']} | {m['ts_utc']} | {m['column']} | {m['expected_api']} | {m['actual_db']} |"
            )
        lines.append("")

    lines.append("<details>")
    lines.append("<summary>Full 144-row Hourly Expected (API) vs Actual (DB) Table</summary>")
    lines.append("")
    lines.append("| City | ts_utc | temp (exp / act) | rh (exp / act) | precip (exp / act) | wind (exp / act) | Match |")
    lines.append("|---|---|---|---|---|---|---|")
    for w in weather_hourly_results:
        for hr in w["hour_records"]:
            a = hr["api"]
            d = hr["db"]
            t_s = f"{a['temperature_2m'] if a else 'MISSING'} / {d['temperature_2m'] if d else 'MISSING'}"
            r_s = f"{a['relative_humidity_2m'] if a else 'MISSING'} / {d['relative_humidity_2m'] if d else 'MISSING'}"
            p_s = f"{a['precipitation'] if a else 'MISSING'} / {d['precipitation'] if d else 'MISSING'}"
            w_s = f"{a['wind_speed_10m'] if a else 'MISSING'} / {d['wind_speed_10m'] if d else 'MISSING'}"
            lines.append(
                f"| {w['city_name']} | {hr['ts_utc']} | {t_s} | {r_s} | {p_s} | {w_s} | {'OK' if hr['ok'] else 'DIFF'} |"
            )
    lines.append("")
    lines.append("</details>")
    lines.append("")

    lines.append("## 4. Check 2 — Weather Daily Mart (`mart.weather_daily` vs Recomputed from API)")
    lines.append("")
    lines.append(
        f"Summary: **{total_daily_rows_matched}/{total_daily_rows_checked}** daily rows exact match; "
        f"**{total_daily_cells_matched}/{total_daily_cells_checked}** metric cells exact match "
        f"(`hours`, `temp_min`, `temp_max`, `temp_mean` rounded half-away-from-zero to 2dp, `precip_sum`, `wind_max`)."
    )
    lines.append("")
    lines.append("| City | ds | hours (exp / act) | temp_min (exp / act) | temp_max (exp / act) | temp_mean (exp / act) | precip_sum (exp / act) | wind_max (exp / act) | Status |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for d in weather_daily_results:
        e = d["expected"]
        a = d["actual"]
        def pair(col: str) -> str:
            return f"{e[col]} / {a[col] if a else 'MISSING'}"
        lines.append(
            f"| {d['city_name']} ({d['city_id']}) | {d['ds']} | {pair('hours')} | {pair('temp_min')} | "
            f"{pair('temp_max')} | {pair('temp_mean')} | {pair('precip_sum')} | {pair('wind_max')} | "
            f"{'PASS' if d['ok'] else 'FAIL'} |"
        )
    lines.append("")

    if daily_mismatches:
        lines.append("### Daily Mart Mismatches")
        lines.append("")
        lines.append("| City | ds | Column | Expected (Recomputed) | Actual (Mart) |")
        lines.append("|---|---|---|---|---|")
        for m in daily_mismatches:
            lines.append(
                f"| {m['city']} ({m['city_id']}) | {m['ds']} | {m['column']} | {m['expected_recomputed']} | {m['actual_mart']} |"
            )
        lines.append("")

    lines.append("## 5. Check 3 — Quake Events (`core.quake_event` vs USGS FDSN GeoJSON)")
    lines.append("")
    lines.append(
        f"Summary: **{total_quake_events_exact}/{total_quake_events_in_both}** shared events exact match across "
        f"`magnitude`, `depth_km`, and `origin_ts_utc` (**{total_quake_field_matches}/{total_quake_field_checks}** field checks exact); "
        f"**{len(explained_quake_diffs)}** explained differences; **{len(unexplained_quake_diffs)}** unexplained differences."
    )
    lines.append("")
    lines.append("| ds | Expected Events (USGS) | Actual Events (DB) | In Both | Only API | Only DB | Exact Event Matches | Field Matches (mag/depth/time) | Explained Diffs | Unexplained Diffs | Status |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for q in quake_day_results:
        st = "PASS" if q["unexplained"] == 0 else "FAIL"
        lines.append(
            f"| {q['ds']} | {q['api_count']} | {q['db_count']} | {q['in_both']} | "
            f"{q['only_in_api']} | {q['only_in_db']} | {q['exact_events']}/{q['in_both']} | "
            f"{q['field_matches']}/{q['field_total']} | {q['revised_or_explained']} | {q['unexplained']} | {st} |"
        )
    lines.append("")

    lines.append("### Quake Differences Classification")
    lines.append("")
    if not quake_differences:
        lines.append("None — 100% event ID set match and 100% exact field match on all 3 sampled days.")
    else:
        lines.append("| ds | event_id | Diff Type | Expected (USGS) | Actual (DB) | API updated_ms | DB updated_ms | Classification | Explained | Note |")
        lines.append("|---|---|---|---|---|---:|---:|---|---|---|")
        for qd in quake_differences:
            lines.append(
                f"| {qd['ds']} | `{qd['event_id']}` | `{qd['diff_type']}` | `{qd['expected_api']}` | "
                f"`{qd['actual_db']}` | {qd['api_updated_ms'] if qd['api_updated_ms'] is not None else '-'} | "
                f"{qd['db_updated_ms'] if qd['db_updated_ms'] is not None else '-'} | "
                f"`{qd['classification']}` | {'yes' if qd['explained'] else 'NO'} | {qd['note']} |"
            )
    lines.append("")

    lines.append("## 6. Overall Match Counts & Verdict")
    lines.append("")
    lines.append("| Check | Exact Matches | Total Checked | Explained Diffs | Unexplained Diffs | Verdict |")
    lines.append("|---|---:|---:|---:|---:|---|")
    lines.append(
        f"| Weather hourly rows (`core.weather_hourly`) | {total_hourly_rows_matched} | {total_hourly_rows_checked} | 0 | {total_hourly_rows_checked - total_hourly_rows_matched} | {'PASS' if not hourly_mismatches else 'FAIL'} |"
    )
    lines.append(
        f"| Weather hourly cells (4 metrics × 24h × 6) | {total_hourly_cells_matched} | {total_hourly_cells_checked} | 0 | {len(hourly_mismatches)} | {'PASS' if not hourly_mismatches else 'FAIL'} |"
    )
    lines.append(
        f"| Weather daily mart rows (`mart.weather_daily`) | {total_daily_rows_matched} | {total_daily_rows_checked} | 0 | {total_daily_rows_checked - total_daily_rows_matched} | {'PASS' if not daily_mismatches else 'FAIL'} |"
    )
    lines.append(
        f"| Weather daily mart cells (6 cols × 6) | {total_daily_cells_matched} | {total_daily_cells_checked} | 0 | {len(daily_mismatches)} | {'PASS' if not daily_mismatches else 'FAIL'} |"
    )
    lines.append(
        f"| Quake shared events (`core.quake_event`) | {total_quake_events_exact} | {total_quake_events_in_both} | {len(explained_quake_diffs)} | {len(unexplained_quake_diffs)} | {'PASS' if not unexplained_quake_diffs else 'FAIL'} |"
    )
    lines.append(
        f"| Quake shared event fields (mag/depth/time) | {total_quake_field_matches} | {total_quake_field_checks} | {sum(1 for d in explained_quake_diffs if d['diff_type'].startswith('field:'))} | {sum(1 for d in unexplained_quake_diffs if d['diff_type'].startswith('field:'))} | {'PASS' if not unexplained_quake_diffs else 'FAIL'} |"
    )
    lines.append("")
    lines.append(f"### Final Verdict: **{verdict}**")
    lines.append("")
    if verdict == "PASS":
        lines.append(
            "All sampled warehouse values match the independent public source APIs (Open-Meteo ERA5 archive and USGS FDSN Event Web Service) "
            "at the exact storage scale, and any differences are fully explained."
        )
    else:
        lines.append(
            f"FAILED with **{total_unexplained}** unexplained difference(s) listed in the tables above."
        )
    lines.append("")

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    # Print concise summary to stdout
    print(f"VERDICT={verdict}")
    print(f"SEED={SEED}")
    print(f"API_REQUESTS={len(budget.history)}")
    print(f"WEATHER_HOURLY_ROWS={total_hourly_rows_matched}/{total_hourly_rows_checked}")
    print(f"WEATHER_HOURLY_CELLS={total_hourly_cells_matched}/{total_hourly_cells_checked}")
    print(f"WEATHER_DAILY_ROWS={total_daily_rows_matched}/{total_daily_rows_checked}")
    print(f"WEATHER_DAILY_CELLS={total_daily_cells_matched}/{total_daily_cells_checked}")
    print(f"QUAKE_SHARED_EVENTS={total_quake_events_exact}/{total_quake_events_in_both}")
    print(f"QUAKE_SHARED_FIELDS={total_quake_field_matches}/{total_quake_field_checks}")
    print(f"QUAKE_EXPLAINED_DIFFS={len(explained_quake_diffs)}")
    print(f"UNEXPLAINED_DIFFS={total_unexplained}")
    print(f"REPORT={OUT_MD}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
