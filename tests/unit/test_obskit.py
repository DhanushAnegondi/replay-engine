import json
import logging
from datetime import date

import httpx

from obskit import Alert, CheckResult, Monitor, WebhookSink, sinks_from_env
from obskit.airflow_callbacks import task_failure_alert

DS = date(2026, 12, 1)


class Recorder:
    def __init__(self):
        self.alerts = []

    def send(self, alert):
        self.alerts.append(alert)


class Exploding:
    def send(self, alert):
        raise RuntimeError("sink down")


def monitor(*sinks):
    return Monitor(conn=None, source="weather", ds=DS, run_id="r1", sinks=list(sinks))


def result(name, ok, observed=0, expected=0):
    return CheckResult(name, ok, observed, expected, f"{name} detail")


def test_report_sends_one_alert_per_failure_to_every_sink_and_returns_failures():
    a, b = Recorder(), Recorder()
    bad1, bad2 = result("nulls", False, 3, 0), result("rows", False, 90, 100)
    failures = monitor(a, b).report(bad1, result("fresh", True), bad2)
    assert failures == [bad1, bad2]
    assert a.alerts == b.alerts
    assert a.alerts == [
        Alert("weather", DS, "r1", "nulls", 3, "nulls detail"),
        Alert("weather", DS, "r1", "rows", 10, "rows detail"),
    ]


def test_report_with_only_passing_results_sends_nothing():
    sink = Recorder()
    assert monitor(sink).report(result("a", True)) == []
    assert sink.alerts == []


def test_raising_sink_does_not_stop_later_sinks(caplog):
    after = Recorder()
    with caplog.at_level(logging.ERROR, logger="obskit"):
        monitor(Exploding(), after).report(result("nulls", False, 1, 0))
    assert [a.check for a in after.alerts] == ["nulls"]
    assert "sink down" in caplog.text


def test_missing_observed_counts_as_one_violation():
    sink = Recorder()
    monitor(sink).report(CheckResult("fresh", False, None, 3600.0, "no rows"))
    assert sink.alerts[0].violations == 1


def test_webhook_posts_json_payload():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monitor(WebhookSink("http://hook/x", client)).report(result("nulls", False, 3, 0))
    assert seen[0].method == "POST" and str(seen[0].url) == "http://hook/x"
    assert json.loads(seen[0].content) == {
        "source": "weather",
        "ds": "2026-12-01",
        "run_id": "r1",
        "check": "nulls",
        "violations": 3,
        "detail": "nulls detail",
    }


def test_webhook_failure_is_logged_not_raised(caplog):
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with caplog.at_level(logging.ERROR, logger="obskit"):
        WebhookSink("http://hook/services/SECRET-TOKEN", client).send(Alert("w", DS, "r", "c", 1, "d"))
    assert "ConnectTimeout" in caplog.text
    assert "SECRET-TOKEN" not in caplog.text


def test_webhook_http_error_status_is_logged_not_raised(caplog):
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with caplog.at_level(logging.ERROR, logger="obskit"):
        WebhookSink("http://hook/services/SECRET-TOKEN", client).send(Alert("w", DS, "r", "c", 1, "d"))
    assert "500" in caplog.text
    assert "SECRET-TOKEN" not in caplog.text


def test_sinks_from_env_adds_webhook_only_when_url_set(monkeypatch):
    sentinel = _NullConn()
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "")
    assert [type(s).__name__ for s in sinks_from_env(conn=sentinel)] == ["LogSink", "TableSink"]
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "http://hook")
    assert [type(s).__name__ for s in sinks_from_env(conn=sentinel)] == [
        "LogSink",
        "TableSink",
        "WebhookSink",
    ]


class FakeTI:
    dag_id = "weather_daily"
    task_id = "load"


def test_task_failure_alert_builds_alert_from_airflow_context(monkeypatch):
    sink = Recorder()
    monkeypatch.setattr("obskit.airflow_callbacks.sinks_from_env", lambda conn=None: [sink])
    monkeypatch.setattr("obskit.airflow_callbacks.connect_from_env", lambda: _NullConn())
    ctx = {
        "task_instance": FakeTI(),
        "ds": "2026-12-01",
        "run_id": "scheduled__x",
        "exception": ValueError("boom"),
    }
    task_failure_alert(ctx)
    assert sink.alerts == [
        Alert("weather_daily", DS, "scheduled__x", "task_failed:load", 1, "ValueError: boom")
    ]


class _NullConn:
    autocommit = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False
