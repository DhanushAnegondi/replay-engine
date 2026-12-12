from datetime import date
from decimal import Decimal

import httpx
import pytest

from replay.sources import fetch_quakes, fetch_weather

DS = date(2024, 1, 15)
CITIES = [(Decimal("35.6895"), Decimal("139.6917")), (Decimal("-23.5505"), Decimal("-46.6333"))]


def client_for(*responses):
    seen = []
    queue = list(responses)

    def handler(request):
        seen.append(request)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def ok(body=b"[]"):
    return httpx.Response(200, content=body)


def test_weather_is_one_multi_location_request_on_era5_in_utc():
    client, seen = client_for(ok(b"[1,2]"))
    body = fetch_weather(DS, CITIES, client=client, sleep=lambda s: None)
    assert body == b"[1,2]"
    (request,) = seen
    q = request.url.params
    assert request.url.host == "archive-api.open-meteo.com"
    assert q["latitude"] == "35.6895,-23.5505"
    assert q["longitude"] == "139.6917,-46.6333"
    assert (q["start_date"], q["end_date"]) == ("2024-01-15", "2024-01-15")
    assert (q["models"], q["timezone"]) == ("era5", "UTC")
    assert q["hourly"] == "temperature_2m,precipitation,wind_speed_10m,relative_humidity_2m"


def test_quakes_ask_for_the_utc_day_window_and_send_a_generic_user_agent():
    client, seen = client_for(ok(b"{}"))
    fetch_quakes(DS, client=client, sleep=lambda s: None)
    (request,) = seen
    q = request.url.params
    assert (q["starttime"], q["endtime"]) == ("2024-01-15", "2024-01-16")
    assert (q["format"], q["minmagnitude"], q["orderby"]) == ("geojson", "2.5", "time-asc")
    assert request.headers["user-agent"].startswith("replay-engine/")
    assert "@" not in request.headers["user-agent"]


def test_quakes_ask_for_deleted_events_too():
    client, seen = client_for(ok(b"{}"))
    fetch_quakes(DS, client=client, sleep=lambda s: None)
    assert seen[0].url.params["includedeleted"] == "true"


def test_429_waits_at_least_retry_after_then_succeeds():
    client, seen = client_for(httpx.Response(429, headers={"Retry-After": "7"}), ok())
    sleeps = []
    assert fetch_quakes(DS, client=client, sleep=sleeps.append) == b"[]"
    assert len(seen) == 2
    assert len(sleeps) == 1 and sleeps[0] >= 7


def test_a_huge_retry_after_is_capped_at_60_seconds():
    client, _ = client_for(httpx.Response(429, headers={"Retry-After": "86400"}), ok())
    sleeps = []
    fetch_quakes(DS, client=client, sleep=sleeps.append)
    assert sleeps == [60]


def test_5xx_and_timeouts_are_retried_with_growing_backoff():
    client, seen = client_for(httpx.Response(503), httpx.ConnectTimeout("slow"), httpx.Response(500), ok())
    sleeps = []
    assert fetch_quakes(DS, client=client, sleep=sleeps.append) == b"[]"
    assert len(seen) == 4
    assert len(sleeps) == 3 and sleeps[0] >= 1 and sleeps[1] >= 2 and sleeps[2] >= 4


def test_gives_up_after_five_attempts_with_the_last_status():
    client, seen = client_for(*[httpx.Response(502)] * 5)
    with pytest.raises(httpx.HTTPStatusError) as err:
        fetch_quakes(DS, client=client, sleep=lambda s: None)
    assert err.value.response.status_code == 502
    assert len(seen) == 5


def test_a_400_is_not_retried():
    client, seen = client_for(httpx.Response(400, json={"error": True}))
    with pytest.raises(httpx.HTTPStatusError):
        fetch_weather(DS, CITIES, client=client, sleep=lambda s: None)
    assert len(seen) == 1
