from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from airflow.dag_processing.dagbag import DagBag
from airflow.sdk import CronDataIntervalTimetable
from airflow.sdk.exceptions import AirflowFailException

from obskit.airflow_callbacks import task_failure_alert
from replay.jobs import NoRawFile
from replay.raw import RawIntegrityError

EXPECTED = {
    "weather_hourly": (["land", "load"], 4),
    "quake_events": (["land", "load"], 4),
    "daily_marts": (["load"], 2),
}


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder="/opt/airflow/dags")


def test_three_dags_import_cleanly(dagbag):
    assert dagbag.import_errors == {}
    assert set(dagbag.dag_ids) == set(EXPECTED)


@pytest.mark.parametrize("dag_id", EXPECTED)
def test_daily_data_interval_schedule_without_catchup(dagbag, dag_id):
    dag = dagbag.get_dag(dag_id)
    assert dag.timetable == CronDataIntervalTimetable("0 0 * * *", timezone="UTC")
    assert dag.start_date == datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert dag.catchup is False
    assert dag.max_active_runs == EXPECTED[dag_id][1]
    assert dag.params["replay"] is False


@pytest.mark.parametrize("dag_id", EXPECTED)
def test_tasks_retry_twice_and_alert_on_failure(dagbag, dag_id):
    dag = dagbag.get_dag(dag_id)
    assert sorted(dag.task_ids) == EXPECTED[dag_id][0]
    for task in dag.tasks:
        assert task.retries == 2
        assert task.retry_delay == timedelta(minutes=1)
        assert task_failure_alert in task.on_failure_callback


@pytest.mark.parametrize("dag_id", ["weather_hourly", "quake_events"])
def test_load_runs_only_after_a_successful_land(dagbag, dag_id):
    load = dagbag.get_dag(dag_id).get_task("load")
    assert load.upstream_task_ids == {"land"}
    assert load.trigger_rule == "all_success"


@pytest.mark.parametrize("dag_id", ["weather_hourly", "quake_events"])
def test_land_refetches_only_when_asked(dagbag, dag_id):
    assert dagbag.get_dag(dag_id).params["refetch"] is False


@pytest.mark.parametrize(
    ("dag_id", "lander"), [("weather_hourly", "land_weather"), ("quake_events", "land_quakes")]
)
@pytest.mark.parametrize("replay", [True, False])
def test_land_passes_the_replay_param_to_the_lander(dagbag, monkeypatch, dag_id, lander, replay):
    callable_ = dagbag.get_dag(dag_id).get_task("land").python_callable
    seen = {}
    names = callable_.__globals__
    monkeypatch.setitem(names, lander, lambda *args, **kwargs: seen.update(kwargs))
    monkeypatch.setitem(names, "RawStore", lambda *args: None)
    monkeypatch.setitem(names, "connect", lambda dsn: nullcontext())
    monkeypatch.setitem(
        names, "Settings", SimpleNamespace(from_env=lambda: SimpleNamespace(warehouse_dsn="", raw_path=""))
    )

    callable_(
        params={"replay": replay, "refetch": False},
        data_interval_start=datetime(2024, 1, 15, tzinfo=timezone.utc),
    )

    assert seen["replay"] is replay


@pytest.mark.parametrize(
    ("dag_id", "lander"), [("weather_hourly", "land_weather"), ("quake_events", "land_quakes")]
)
@pytest.mark.parametrize(
    ("error", "fails_fast"),
    [
        (NoRawFile("usgs 2024-01-15: no raw file"), True),
        (RawIntegrityError("x.json.gz: unreadable"), True),
        (ValueError("usgs: 1 features failed parsing"), False),
        (RuntimeError("other"), False),
    ],
    ids=["no_raw_file", "raw_integrity", "value_error", "runtime_error"],
)
def test_land_fails_without_retry_only_for_a_missing_or_corrupt_raw_file(
    dagbag, monkeypatch, dag_id, lander, error, fails_fast
):
    callable_ = dagbag.get_dag(dag_id).get_task("land").python_callable
    names = callable_.__globals__

    def raise_error(*args, **kwargs):
        raise error

    monkeypatch.setitem(names, lander, raise_error)
    monkeypatch.setitem(names, "RawStore", lambda *args: None)
    monkeypatch.setitem(names, "connect", lambda dsn: nullcontext())
    monkeypatch.setitem(
        names, "Settings", SimpleNamespace(from_env=lambda: SimpleNamespace(warehouse_dsn="", raw_path=""))
    )

    def call():
        callable_(
            params={"replay": True, "refetch": False},
            data_interval_start=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

    if fails_fast:
        with pytest.raises(AirflowFailException):
            call()
    else:
        with pytest.raises(type(error)) as raised:
            call()
        assert raised.value is error
        assert not isinstance(raised.value, AirflowFailException)
