import time
from datetime import timedelta

import httpx
from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential_jitter

WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
QUAKE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
HEADERS = {"User-Agent": "replay-engine/0.1 (open-source data engineering project)"}
HOURLY = "temperature_2m,precipitation,wind_speed_10m,relative_humidity_2m"
MIN_MAGNITUDE = "2.5"
ATTEMPTS = 5
MAX_RETRY_AFTER = 60.0
TIMEOUT = httpx.Timeout(30.0, connect=10.0)
backoff = wait_exponential_jitter(initial=1, max=30)


def retryable(exc):
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return isinstance(exc, httpx.TransportError)


def wait(state):
    delay = backoff(state)
    exc = state.outcome.exception()
    after = exc.response.headers.get("Retry-After", "") if isinstance(exc, httpx.HTTPStatusError) else ""
    return max(delay, min(float(after), MAX_RETRY_AFTER)) if after.isdigit() else delay


def get(url, params, client, sleep):
    def once(c):
        response = c.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        return response.content

    retrying = Retrying(
        retry=retry_if_exception(retryable),
        stop=stop_after_attempt(ATTEMPTS),
        wait=wait,
        sleep=sleep,
        reraise=True,
    )
    if client is not None:
        return retrying(once, client)
    with httpx.Client() as owned:
        return retrying(once, owned)


def fetch_weather(ds, cities, *, client=None, sleep=time.sleep):
    params = {
        "latitude": ",".join(str(lat) for lat, _ in cities),
        "longitude": ",".join(str(lon) for _, lon in cities),
        "start_date": ds.isoformat(),
        "end_date": ds.isoformat(),
        "hourly": HOURLY,
        "models": "era5",
        "timezone": "UTC",
    }
    return get(WEATHER_URL, params, client, sleep)


def fetch_quakes(ds, *, client=None, sleep=time.sleep):
    params = {
        "format": "geojson",
        "starttime": ds.isoformat(),
        "endtime": (ds + timedelta(days=1)).isoformat(),
        "minmagnitude": MIN_MAGNITUDE,
        "orderby": "time-asc",
        "includedeleted": "true",
    }
    return get(QUAKE_URL, params, client, sleep)
