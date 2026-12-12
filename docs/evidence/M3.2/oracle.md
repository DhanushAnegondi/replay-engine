# M3.2 Independent Fact-Check Oracle Report

- **Run timestamp (UTC):** `2026-12-12T01:03:20Z`
- **Fixed PRNG seed:** `20240331` (`random.Random(20240331)`, Python 3.12.3)
- **Independence:** Standalone Python stdlib script (`docs/evidence/M3.2/oracle.py`); zero imports from `src/`; read-only `psql` queries against `warehouse`.
- **Total external API requests:** `9` sequential requests (budget `< 15`, `0.5s` delay between requests).
- **Verdict:** **PASS** (`0` unexplained differences)

## 1. Sampled Scope (Deterministic from Seed)

### Weather `(city, ds)` pairs (6 of 910 in `2024-01-01..2024-03-31`)

| # | city_id | City | Latitude | Longitude | ds |
|---:|---:|---|---:|---:|---|
| 1 | 2 | Delhi | 28.6139 | 77.2090 | 2024-01-16 |
| 2 | 1 | Tokyo | 35.6895 | 139.6917 | 2024-01-31 |
| 3 | 1 | Tokyo | 35.6895 | 139.6917 | 2024-03-14 |
| 4 | 9 | Mexico City | 19.4326 | -99.1332 | 2024-01-23 |
| 5 | 4 | Lagos | 6.5244 | 3.3792 | 2024-01-07 |
| 6 | 9 | Mexico City | 19.4326 | -99.1332 | 2024-03-10 |

### Quake days (3 of 91 in `2024-01-01..2024-03-31`)

| # | ds | USGS window (`[starttime, endtime]`) |
|---:|---|---|
| 1 | 2024-01-03 | `2024-01-03` .. `2024-01-04` |
| 2 | 2024-01-07 | `2024-01-07` .. `2024-01-08` |
| 3 | 2024-01-21 | `2024-01-21` .. `2024-01-22` |

## 2. External API Requests Log

| # | Purpose | HTTP | Latency (ms) | URL |
|---:|---|---:|---:|---|
| 1 | weather Delhi 2024-01-16 | 200 | 73 | `https://archive-api.open-meteo.com/v1/archive?latitude=28.6139&longitude=77.2090&start_date=2024-01-16&end_date=2024-01-16&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 2 | weather Tokyo 2024-01-31 | 200 | 38 | `https://archive-api.open-meteo.com/v1/archive?latitude=35.6895&longitude=139.6917&start_date=2024-01-31&end_date=2024-01-31&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 3 | weather Tokyo 2024-03-14 | 200 | 37 | `https://archive-api.open-meteo.com/v1/archive?latitude=35.6895&longitude=139.6917&start_date=2024-03-14&end_date=2024-03-14&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 4 | weather Mexico City 2024-01-23 | 200 | 39 | `https://archive-api.open-meteo.com/v1/archive?latitude=19.4326&longitude=-99.1332&start_date=2024-01-23&end_date=2024-01-23&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 5 | weather Lagos 2024-01-07 | 200 | 39 | `https://archive-api.open-meteo.com/v1/archive?latitude=6.5244&longitude=3.3792&start_date=2024-01-07&end_date=2024-01-07&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 6 | weather Mexico City 2024-03-10 | 200 | 34 | `https://archive-api.open-meteo.com/v1/archive?latitude=19.4326&longitude=-99.1332&start_date=2024-03-10&end_date=2024-03-10&hourly=temperature_2m%2Crelative_humidity_2m%2Cprecipitation%2Cwind_speed_10m&models=era5&timezone=UTC` |
| 7 | quakes 2024-01-03 | 200 | 508 | `https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-03&endtime=2024-01-04&minmagnitude=2.5` |
| 8 | quakes 2024-01-07 | 200 | 191 | `https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-07&endtime=2024-01-08&minmagnitude=2.5` |
| 9 | quakes 2024-01-21 | 200 | 191 | `https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-21&endtime=2024-01-22&minmagnitude=2.5` |

## 3. Check 1 — Weather Hourly (`core.weather_hourly` vs Open-Meteo ERA5)

Summary: **144/144** hourly rows exact match; **576/576** metric cells exact match (at API 1-decimal scale for `temperature_2m`, `precipitation`, `wind_speed_10m` and integer for `relative_humidity_2m`).

| City | ds | Expected Hours (API) | Actual Hours (DB) | Rows Matched | temp_2m | rh_2m | precip | wind_10m | API Units | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Delhi (2) | 2024-01-16 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |
| Tokyo (1) | 2024-01-31 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |
| Tokyo (1) | 2024-03-14 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |
| Mexico City (9) | 2024-01-23 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |
| Lagos (4) | 2024-01-07 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |
| Mexico City (9) | 2024-03-10 | 24 | 24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | `temperature_2m=°C, relative_humidity_2m=%, precipitation=mm, wind_speed_10m=km/h` | PASS |

<details>
<summary>Full 144-row Hourly Expected (API) vs Actual (DB) Table</summary>

| City | ts_utc | temp (exp / act) | rh (exp / act) | precip (exp / act) | wind (exp / act) | Match |
|---|---|---|---|---|---|---|
| Delhi | 2024-01-16T00:00 | 5.2 / 5.2 | 98 / 98 | 0.0 / 0.0 | 3.0 / 3.0 | OK |
| Delhi | 2024-01-16T01:00 | 5.3 / 5.3 | 98 / 98 | 0.0 / 0.0 | 2.6 / 2.6 | OK |
| Delhi | 2024-01-16T02:00 | 5.8 / 5.8 | 97 / 97 | 0.0 / 0.0 | 1.3 / 1.3 | OK |
| Delhi | 2024-01-16T03:00 | 5.2 / 5.2 | 98 / 98 | 0.0 / 0.0 | 0.8 / 0.8 | OK |
| Delhi | 2024-01-16T04:00 | 4.7 / 4.7 | 100 / 100 | 0.0 / 0.0 | 1.6 / 1.6 | OK |
| Delhi | 2024-01-16T05:00 | 8.6 / 8.6 | 92 / 92 | 0.0 / 0.0 | 2.6 / 2.6 | OK |
| Delhi | 2024-01-16T06:00 | 11.2 / 11.2 | 77 / 77 | 0.0 / 0.0 | 4.8 / 4.8 | OK |
| Delhi | 2024-01-16T07:00 | 12.8 / 12.8 | 74 / 74 | 0.0 / 0.0 | 5.1 / 5.1 | OK |
| Delhi | 2024-01-16T08:00 | 15.3 / 15.3 | 62 / 62 | 0.0 / 0.0 | 5.0 / 5.0 | OK |
| Delhi | 2024-01-16T09:00 | 15.7 / 15.7 | 61 / 61 | 0.0 / 0.0 | 5.8 / 5.8 | OK |
| Delhi | 2024-01-16T10:00 | 14.4 / 14.4 | 64 / 64 | 0.0 / 0.0 | 5.8 / 5.8 | OK |
| Delhi | 2024-01-16T11:00 | 13.9 / 13.9 | 66 / 66 | 0.0 / 0.0 | 6.8 / 6.8 | OK |
| Delhi | 2024-01-16T12:00 | 12.9 / 12.9 | 74 / 74 | 0.0 / 0.0 | 7.3 / 7.3 | OK |
| Delhi | 2024-01-16T13:00 | 12.0 / 12.0 | 79 / 79 | 0.0 / 0.0 | 7.8 / 7.8 | OK |
| Delhi | 2024-01-16T14:00 | 10.5 / 10.5 | 86 / 86 | 0.0 / 0.0 | 8.0 / 8.0 | OK |
| Delhi | 2024-01-16T15:00 | 9.0 / 9.0 | 90 / 90 | 0.0 / 0.0 | 8.1 / 8.1 | OK |
| Delhi | 2024-01-16T16:00 | 8.6 / 8.6 | 91 / 91 | 0.0 / 0.0 | 7.9 / 7.9 | OK |
| Delhi | 2024-01-16T17:00 | 8.0 / 8.0 | 92 / 92 | 0.0 / 0.0 | 7.6 / 7.6 | OK |
| Delhi | 2024-01-16T18:00 | 7.9 / 7.9 | 92 / 92 | 0.0 / 0.0 | 7.7 / 7.7 | OK |
| Delhi | 2024-01-16T19:00 | 7.6 / 7.6 | 92 / 92 | 0.0 / 0.0 | 7.3 / 7.3 | OK |
| Delhi | 2024-01-16T20:00 | 6.6 / 6.6 | 95 / 95 | 0.0 / 0.0 | 7.8 / 7.8 | OK |
| Delhi | 2024-01-16T21:00 | 6.3 / 6.3 | 95 / 95 | 0.0 / 0.0 | 8.6 / 8.6 | OK |
| Delhi | 2024-01-16T22:00 | 5.6 / 5.6 | 96 / 96 | 0.0 / 0.0 | 9.2 / 9.2 | OK |
| Delhi | 2024-01-16T23:00 | 5.4 / 5.4 | 97 / 97 | 0.0 / 0.0 | 9.0 / 9.0 | OK |
| Tokyo | 2024-01-31T00:00 | 5.3 / 5.3 | 70 / 70 | 0.0 / 0.0 | 6.8 / 6.8 | OK |
| Tokyo | 2024-01-31T01:00 | 7.7 / 7.7 | 60 / 60 | 0.0 / 0.0 | 5.9 / 5.9 | OK |
| Tokyo | 2024-01-31T02:00 | 9.5 / 9.5 | 55 / 55 | 0.0 / 0.0 | 1.5 / 1.5 | OK |
| Tokyo | 2024-01-31T03:00 | 11.5 / 11.5 | 52 / 52 | 0.0 / 0.0 | 5.6 / 5.6 | OK |
| Tokyo | 2024-01-31T04:00 | 12.5 / 12.5 | 49 / 49 | 0.0 / 0.0 | 10.3 / 10.3 | OK |
| Tokyo | 2024-01-31T05:00 | 13.1 / 13.1 | 49 / 49 | 0.0 / 0.0 | 12.0 / 12.0 | OK |
| Tokyo | 2024-01-31T06:00 | 13.5 / 13.5 | 51 / 51 | 0.0 / 0.0 | 14.4 / 14.4 | OK |
| Tokyo | 2024-01-31T07:00 | 13.6 / 13.6 | 55 / 55 | 0.0 / 0.0 | 15.8 / 15.8 | OK |
| Tokyo | 2024-01-31T08:00 | 12.7 / 12.7 | 68 / 68 | 0.0 / 0.0 | 15.1 / 15.1 | OK |
| Tokyo | 2024-01-31T09:00 | 11.9 / 11.9 | 78 / 78 | 0.0 / 0.0 | 16.7 / 16.7 | OK |
| Tokyo | 2024-01-31T10:00 | 11.4 / 11.4 | 80 / 80 | 0.0 / 0.0 | 18.3 / 18.3 | OK |
| Tokyo | 2024-01-31T11:00 | 10.9 / 10.9 | 82 / 82 | 0.0 / 0.0 | 17.9 / 17.9 | OK |
| Tokyo | 2024-01-31T12:00 | 10.6 / 10.6 | 84 / 84 | 0.0 / 0.0 | 13.7 / 13.7 | OK |
| Tokyo | 2024-01-31T13:00 | 9.5 / 9.5 | 87 / 87 | 0.0 / 0.0 | 10.2 / 10.2 | OK |
| Tokyo | 2024-01-31T14:00 | 8.9 / 8.9 | 88 / 88 | 0.0 / 0.0 | 9.0 / 9.0 | OK |
| Tokyo | 2024-01-31T15:00 | 8.2 / 8.2 | 91 / 91 | 0.0 / 0.0 | 7.2 / 7.2 | OK |
| Tokyo | 2024-01-31T16:00 | 7.6 / 7.6 | 91 / 91 | 0.0 / 0.0 | 6.4 / 6.4 | OK |
| Tokyo | 2024-01-31T17:00 | 6.9 / 6.9 | 91 / 91 | 0.0 / 0.0 | 6.5 / 6.5 | OK |
| Tokyo | 2024-01-31T18:00 | 6.4 / 6.4 | 93 / 93 | 0.2 / 0.2 | 5.1 / 5.1 | OK |
| Tokyo | 2024-01-31T19:00 | 6.3 / 6.3 | 92 / 92 | 0.4 / 0.4 | 7.1 / 7.1 | OK |
| Tokyo | 2024-01-31T20:00 | 5.9 / 5.9 | 91 / 91 | 0.5 / 0.5 | 10.5 / 10.5 | OK |
| Tokyo | 2024-01-31T21:00 | 5.7 / 5.7 | 88 / 88 | 0.0 / 0.0 | 12.0 / 12.0 | OK |
| Tokyo | 2024-01-31T22:00 | 7.0 / 7.0 | 78 / 78 | 0.0 / 0.0 | 9.8 / 9.8 | OK |
| Tokyo | 2024-01-31T23:00 | 8.1 / 8.1 | 73 / 73 | 0.0 / 0.0 | 7.9 / 7.9 | OK |
| Tokyo | 2024-03-14T00:00 | 8.5 / 8.5 | 48 / 48 | 0.0 / 0.0 | 4.5 / 4.5 | OK |
| Tokyo | 2024-03-14T01:00 | 10.1 / 10.1 | 48 / 48 | 0.0 / 0.0 | 9.7 / 9.7 | OK |
| Tokyo | 2024-03-14T02:00 | 11.5 / 11.5 | 49 / 49 | 0.0 / 0.0 | 14.8 / 14.8 | OK |
| Tokyo | 2024-03-14T03:00 | 13.0 / 13.0 | 47 / 47 | 0.1 / 0.1 | 18.4 / 18.4 | OK |
| Tokyo | 2024-03-14T04:00 | 13.8 / 13.8 | 45 / 45 | 0.0 / 0.0 | 17.0 / 17.0 | OK |
| Tokyo | 2024-03-14T05:00 | 14.1 / 14.1 | 44 / 44 | 0.0 / 0.0 | 14.9 / 14.9 | OK |
| Tokyo | 2024-03-14T06:00 | 14.3 / 14.3 | 43 / 43 | 0.0 / 0.0 | 16.6 / 16.6 | OK |
| Tokyo | 2024-03-14T07:00 | 14.0 / 14.0 | 45 / 45 | 0.0 / 0.0 | 20.2 / 20.2 | OK |
| Tokyo | 2024-03-14T08:00 | 13.3 / 13.3 | 51 / 51 | 0.0 / 0.0 | 16.6 / 16.6 | OK |
| Tokyo | 2024-03-14T09:00 | 11.5 / 11.5 | 63 / 63 | 0.0 / 0.0 | 12.3 / 12.3 | OK |
| Tokyo | 2024-03-14T10:00 | 10.0 / 10.0 | 69 / 69 | 0.0 / 0.0 | 8.7 / 8.7 | OK |
| Tokyo | 2024-03-14T11:00 | 9.6 / 9.6 | 70 / 70 | 0.0 / 0.0 | 7.0 / 7.0 | OK |
| Tokyo | 2024-03-14T12:00 | 9.3 / 9.3 | 71 / 71 | 0.0 / 0.0 | 11.8 / 11.8 | OK |
| Tokyo | 2024-03-14T13:00 | 9.1 / 9.1 | 65 / 65 | 0.0 / 0.0 | 14.1 / 14.1 | OK |
| Tokyo | 2024-03-14T14:00 | 8.6 / 8.6 | 61 / 61 | 0.0 / 0.0 | 14.3 / 14.3 | OK |
| Tokyo | 2024-03-14T15:00 | 7.6 / 7.6 | 62 / 62 | 0.0 / 0.0 | 11.9 / 11.9 | OK |
| Tokyo | 2024-03-14T16:00 | 6.9 / 6.9 | 65 / 65 | 0.0 / 0.0 | 9.0 / 9.0 | OK |
| Tokyo | 2024-03-14T17:00 | 5.9 / 5.9 | 69 / 69 | 0.0 / 0.0 | 8.0 / 8.0 | OK |
| Tokyo | 2024-03-14T18:00 | 4.6 / 4.6 | 75 / 75 | 0.0 / 0.0 | 6.8 / 6.8 | OK |
| Tokyo | 2024-03-14T19:00 | 3.8 / 3.8 | 78 / 78 | 0.0 / 0.0 | 4.5 / 4.5 | OK |
| Tokyo | 2024-03-14T20:00 | 4.3 / 4.3 | 73 / 73 | 0.0 / 0.0 | 1.8 / 1.8 | OK |
| Tokyo | 2024-03-14T21:00 | 4.2 / 4.2 | 74 / 74 | 0.0 / 0.0 | 4.0 / 4.0 | OK |
| Tokyo | 2024-03-14T22:00 | 5.7 / 5.7 | 75 / 75 | 0.0 / 0.0 | 4.2 / 4.2 | OK |
| Tokyo | 2024-03-14T23:00 | 8.6 / 8.6 | 60 / 60 | 0.0 / 0.0 | 6.8 / 6.8 | OK |
| Mexico City | 2024-01-23T00:00 | 19.3 / 19.3 | 54 / 54 | 0.0 / 0.0 | 3.2 / 3.2 | OK |
| Mexico City | 2024-01-23T01:00 | 16.8 / 16.8 | 65 / 65 | 0.0 / 0.0 | 5.8 / 5.8 | OK |
| Mexico City | 2024-01-23T02:00 | 15.9 / 15.9 | 68 / 68 | 0.0 / 0.0 | 7.7 / 7.7 | OK |
| Mexico City | 2024-01-23T03:00 | 15.1 / 15.1 | 73 / 73 | 0.0 / 0.0 | 5.6 / 5.6 | OK |
| Mexico City | 2024-01-23T04:00 | 13.6 / 13.6 | 78 / 78 | 0.0 / 0.0 | 4.8 / 4.8 | OK |
| Mexico City | 2024-01-23T05:00 | 12.4 / 12.4 | 82 / 82 | 0.0 / 0.0 | 4.8 / 4.8 | OK |
| Mexico City | 2024-01-23T06:00 | 11.3 / 11.3 | 82 / 82 | 0.0 / 0.0 | 5.4 / 5.4 | OK |
| Mexico City | 2024-01-23T07:00 | 10.1 / 10.1 | 87 / 87 | 0.0 / 0.0 | 5.6 / 5.6 | OK |
| Mexico City | 2024-01-23T08:00 | 9.5 / 9.5 | 86 / 86 | 0.0 / 0.0 | 6.1 / 6.1 | OK |
| Mexico City | 2024-01-23T09:00 | 8.7 / 8.7 | 89 / 89 | 0.0 / 0.0 | 5.6 / 5.6 | OK |
| Mexico City | 2024-01-23T10:00 | 7.7 / 7.7 | 92 / 92 | 0.0 / 0.0 | 5.2 / 5.2 | OK |
| Mexico City | 2024-01-23T11:00 | 6.7 / 6.7 | 91 / 91 | 0.0 / 0.0 | 4.7 / 4.7 | OK |
| Mexico City | 2024-01-23T12:00 | 6.5 / 6.5 | 90 / 90 | 0.0 / 0.0 | 3.9 / 3.9 | OK |
| Mexico City | 2024-01-23T13:00 | 6.2 / 6.2 | 90 / 90 | 0.0 / 0.0 | 3.6 / 3.6 | OK |
| Mexico City | 2024-01-23T14:00 | 7.0 / 7.0 | 87 / 87 | 0.0 / 0.0 | 5.4 / 5.4 | OK |
| Mexico City | 2024-01-23T15:00 | 11.5 / 11.5 | 72 / 72 | 0.0 / 0.0 | 4.7 / 4.7 | OK |
| Mexico City | 2024-01-23T16:00 | 15.9 / 15.9 | 58 / 58 | 0.0 / 0.0 | 5.1 / 5.1 | OK |
| Mexico City | 2024-01-23T17:00 | 19.1 / 19.1 | 50 / 50 | 0.0 / 0.0 | 5.8 / 5.8 | OK |
| Mexico City | 2024-01-23T18:00 | 21.3 / 21.3 | 45 / 45 | 0.0 / 0.0 | 5.8 / 5.8 | OK |
| Mexico City | 2024-01-23T19:00 | 22.6 / 22.6 | 41 / 41 | 0.0 / 0.0 | 6.7 / 6.7 | OK |
| Mexico City | 2024-01-23T20:00 | 23.6 / 23.6 | 39 / 39 | 0.0 / 0.0 | 9.2 / 9.2 | OK |
| Mexico City | 2024-01-23T21:00 | 23.5 / 23.5 | 38 / 38 | 0.0 / 0.0 | 12.6 / 12.6 | OK |
| Mexico City | 2024-01-23T22:00 | 22.6 / 22.6 | 36 / 36 | 0.0 / 0.0 | 11.2 / 11.2 | OK |
| Mexico City | 2024-01-23T23:00 | 22.3 / 22.3 | 39 / 39 | 0.0 / 0.0 | 10.5 / 10.5 | OK |
| Lagos | 2024-01-07T00:00 | 28.1 / 28.1 | 89 / 89 | 0.0 / 0.0 | 11.2 / 11.2 | OK |
| Lagos | 2024-01-07T01:00 | 27.7 / 27.7 | 90 / 90 | 0.0 / 0.0 | 9.2 / 9.2 | OK |
| Lagos | 2024-01-07T02:00 | 27.7 / 27.7 | 90 / 90 | 0.0 / 0.0 | 6.9 / 6.9 | OK |
| Lagos | 2024-01-07T03:00 | 27.7 / 27.7 | 88 / 88 | 0.2 / 0.2 | 4.7 / 4.7 | OK |
| Lagos | 2024-01-07T04:00 | 27.5 / 27.5 | 90 / 90 | 0.1 / 0.1 | 2.9 / 2.9 | OK |
| Lagos | 2024-01-07T05:00 | 27.0 / 27.0 | 92 / 92 | 0.2 / 0.2 | 2.6 / 2.6 | OK |
| Lagos | 2024-01-07T06:00 | 27.1 / 27.1 | 91 / 91 | 0.0 / 0.0 | 2.6 / 2.6 | OK |
| Lagos | 2024-01-07T07:00 | 27.1 / 27.1 | 91 / 91 | 0.0 / 0.0 | 3.3 / 3.3 | OK |
| Lagos | 2024-01-07T08:00 | 28.3 / 28.3 | 86 / 86 | 0.0 / 0.0 | 6.2 / 6.2 | OK |
| Lagos | 2024-01-07T09:00 | 28.7 / 28.7 | 85 / 85 | 0.0 / 0.0 | 7.1 / 7.1 | OK |
| Lagos | 2024-01-07T10:00 | 30.3 / 30.3 | 77 / 77 | 0.1 / 0.1 | 5.7 / 5.7 | OK |
| Lagos | 2024-01-07T11:00 | 30.4 / 30.4 | 76 / 76 | 0.2 / 0.2 | 5.9 / 5.9 | OK |
| Lagos | 2024-01-07T12:00 | 30.7 / 30.7 | 77 / 77 | 0.0 / 0.0 | 7.2 / 7.2 | OK |
| Lagos | 2024-01-07T13:00 | 30.4 / 30.4 | 79 / 79 | 0.0 / 0.0 | 9.4 / 9.4 | OK |
| Lagos | 2024-01-07T14:00 | 30.8 / 30.8 | 78 / 78 | 0.0 / 0.0 | 11.5 / 11.5 | OK |
| Lagos | 2024-01-07T15:00 | 30.3 / 30.3 | 78 / 78 | 0.3 / 0.3 | 12.3 / 12.3 | OK |
| Lagos | 2024-01-07T16:00 | 29.9 / 29.9 | 79 / 79 | 0.1 / 0.1 | 12.6 / 12.6 | OK |
| Lagos | 2024-01-07T17:00 | 29.2 / 29.2 | 83 / 83 | 0.0 / 0.0 | 11.1 / 11.1 | OK |
| Lagos | 2024-01-07T18:00 | 28.6 / 28.6 | 86 / 86 | 0.0 / 0.0 | 9.9 / 9.9 | OK |
| Lagos | 2024-01-07T19:00 | 28.6 / 28.6 | 89 / 89 | 0.0 / 0.0 | 11.0 / 11.0 | OK |
| Lagos | 2024-01-07T20:00 | 28.5 / 28.5 | 89 / 89 | 0.0 / 0.0 | 12.6 / 12.6 | OK |
| Lagos | 2024-01-07T21:00 | 28.3 / 28.3 | 89 / 89 | 0.0 / 0.0 | 14.1 / 14.1 | OK |
| Lagos | 2024-01-07T22:00 | 28.1 / 28.1 | 85 / 85 | 0.0 / 0.0 | 12.7 / 12.7 | OK |
| Lagos | 2024-01-07T23:00 | 28.2 / 28.2 | 86 / 86 | 0.0 / 0.0 | 12.5 / 12.5 | OK |
| Mexico City | 2024-03-10T00:00 | 28.8 / 28.8 | 13 / 13 | 0.0 / 0.0 | 13.2 / 13.2 | OK |
| Mexico City | 2024-03-10T01:00 | 27.0 / 27.0 | 13 / 13 | 0.0 / 0.0 | 6.6 / 6.6 | OK |
| Mexico City | 2024-03-10T02:00 | 25.1 / 25.1 | 16 / 16 | 0.0 / 0.0 | 5.1 / 5.1 | OK |
| Mexico City | 2024-03-10T03:00 | 21.5 / 21.5 | 22 / 22 | 0.0 / 0.0 | 6.9 / 6.9 | OK |
| Mexico City | 2024-03-10T04:00 | 19.3 / 19.3 | 34 / 34 | 0.0 / 0.0 | 6.6 / 6.6 | OK |
| Mexico City | 2024-03-10T05:00 | 17.5 / 17.5 | 46 / 46 | 0.0 / 0.0 | 7.3 / 7.3 | OK |
| Mexico City | 2024-03-10T06:00 | 15.9 / 15.9 | 54 / 54 | 0.0 / 0.0 | 6.5 / 6.5 | OK |
| Mexico City | 2024-03-10T07:00 | 14.2 / 14.2 | 63 / 63 | 0.0 / 0.0 | 5.1 / 5.1 | OK |
| Mexico City | 2024-03-10T08:00 | 13.0 / 13.0 | 73 / 73 | 0.0 / 0.0 | 4.7 / 4.7 | OK |
| Mexico City | 2024-03-10T09:00 | 11.9 / 11.9 | 81 / 81 | 0.0 / 0.0 | 6.2 / 6.2 | OK |
| Mexico City | 2024-03-10T10:00 | 11.4 / 11.4 | 84 / 84 | 0.0 / 0.0 | 4.5 / 4.5 | OK |
| Mexico City | 2024-03-10T11:00 | 10.2 / 10.2 | 88 / 88 | 0.0 / 0.0 | 2.1 / 2.1 | OK |
| Mexico City | 2024-03-10T12:00 | 9.4 / 9.4 | 90 / 90 | 0.0 / 0.0 | 2.9 / 2.9 | OK |
| Mexico City | 2024-03-10T13:00 | 9.2 / 9.2 | 90 / 90 | 0.0 / 0.0 | 5.1 / 5.1 | OK |
| Mexico City | 2024-03-10T14:00 | 11.2 / 11.2 | 79 / 79 | 0.0 / 0.0 | 4.3 / 4.3 | OK |
| Mexico City | 2024-03-10T15:00 | 15.5 / 15.5 | 59 / 59 | 0.0 / 0.0 | 3.2 / 3.2 | OK |
| Mexico City | 2024-03-10T16:00 | 19.7 / 19.7 | 42 / 42 | 0.0 / 0.0 | 3.7 / 3.7 | OK |
| Mexico City | 2024-03-10T17:00 | 23.4 / 23.4 | 31 / 31 | 0.0 / 0.0 | 5.2 / 5.2 | OK |
| Mexico City | 2024-03-10T18:00 | 25.7 / 25.7 | 27 / 27 | 0.0 / 0.0 | 6.9 / 6.9 | OK |
| Mexico City | 2024-03-10T19:00 | 27.6 / 27.6 | 23 / 23 | 0.0 / 0.0 | 9.7 / 9.7 | OK |
| Mexico City | 2024-03-10T20:00 | 29.1 / 29.1 | 19 / 19 | 0.0 / 0.0 | 13.1 / 13.1 | OK |
| Mexico City | 2024-03-10T21:00 | 29.8 / 29.8 | 18 / 18 | 0.0 / 0.0 | 16.9 / 16.9 | OK |
| Mexico City | 2024-03-10T22:00 | 29.4 / 29.4 | 19 / 19 | 0.0 / 0.0 | 19.4 / 19.4 | OK |
| Mexico City | 2024-03-10T23:00 | 27.6 / 27.6 | 24 / 24 | 0.0 / 0.0 | 22.2 / 22.2 | OK |

</details>

## 4. Check 2 — Weather Daily Mart (`mart.weather_daily` vs Recomputed from API)

Summary: **6/6** daily rows exact match; **36/36** metric cells exact match (`hours`, `temp_min`, `temp_max`, `temp_mean` rounded half-away-from-zero to 2dp, `precip_sum`, `wind_max`).

| City | ds | hours (exp / act) | temp_min (exp / act) | temp_max (exp / act) | temp_mean (exp / act) | precip_sum (exp / act) | wind_max (exp / act) | Status |
|---|---|---|---|---|---|---|---|---|
| Delhi (2) | 2024-01-16 | 24 / 24 | 4.7 / 4.7 | 15.7 / 15.7 | 9.10 / 9.10 | 0.0 / 0.0 | 9.2 / 9.2 | PASS |
| Tokyo (1) | 2024-01-31 | 24 / 24 | 5.3 / 5.3 | 13.6 / 13.6 | 9.36 / 9.36 | 1.1 / 1.1 | 18.3 / 18.3 | PASS |
| Tokyo (1) | 2024-03-14 | 24 / 24 | 3.8 / 3.8 | 14.3 / 14.3 | 9.26 / 9.26 | 0.1 / 0.1 | 20.2 / 20.2 | PASS |
| Mexico City (9) | 2024-01-23 | 24 / 24 | 6.2 / 6.2 | 23.6 / 23.6 | 14.55 / 14.55 | 0.0 / 0.0 | 12.6 / 12.6 | PASS |
| Lagos (4) | 2024-01-07 | 24 / 24 | 27.0 / 27.0 | 30.8 / 30.8 | 28.72 / 28.72 | 1.2 / 1.2 | 14.1 / 14.1 | PASS |
| Mexico City (9) | 2024-03-10 | 24 / 24 | 9.2 / 9.2 | 29.8 / 29.8 | 19.73 / 19.73 | 0.0 / 0.0 | 22.2 / 22.2 | PASS |

## 5. Check 3 — Quake Events (`core.quake_event` vs USGS FDSN GeoJSON)

Summary: **198/198** shared events exact match across `magnitude`, `depth_km`, and `origin_ts_utc` (**594/594** field checks exact); **0** explained differences; **0** unexplained differences.

| ds | Expected Events (USGS) | Actual Events (DB) | In Both | Only API | Only DB | Exact Event Matches | Field Matches (mag/depth/time) | Explained Diffs | Unexplained Diffs | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2024-01-03 | 80 | 80 | 80 | 0 | 0 | 80/80 | 240/240 | 0 | 0 | PASS |
| 2024-01-07 | 62 | 62 | 62 | 0 | 0 | 62/62 | 186/186 | 0 | 0 | PASS |
| 2024-01-21 | 56 | 56 | 56 | 0 | 0 | 56/56 | 168/168 | 0 | 0 | PASS |

### Quake Differences Classification

None — 100% event ID set match and 100% exact field match on all 3 sampled days.

## 6. Overall Match Counts & Verdict

| Check | Exact Matches | Total Checked | Explained Diffs | Unexplained Diffs | Verdict |
|---|---:|---:|---:|---:|---|
| Weather hourly rows (`core.weather_hourly`) | 144 | 144 | 0 | 0 | PASS |
| Weather hourly cells (4 metrics × 24h × 6) | 576 | 576 | 0 | 0 | PASS |
| Weather daily mart rows (`mart.weather_daily`) | 6 | 6 | 0 | 0 | PASS |
| Weather daily mart cells (6 cols × 6) | 36 | 36 | 0 | 0 | PASS |
| Quake shared events (`core.quake_event`) | 198 | 198 | 0 | 0 | PASS |
| Quake shared event fields (mag/depth/time) | 594 | 594 | 0 | 0 | PASS |

### Final Verdict: **PASS**

All sampled warehouse values match the independent public source APIs (Open-Meteo ERA5 archive and USGS FDSN Event Web Service) at the exact storage scale, and any differences are fully explained.
