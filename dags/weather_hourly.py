from datetime import datetime, timedelta, timezone

from airflow.sdk import CronDataIntervalTimetable, Param, dag, task
from airflow.sdk.exceptions import AirflowFailException

from obskit.airflow_callbacks import task_failure_alert
from replay.config import Settings
from replay.db import connect
from replay.jobs import AuditFailed, NoRawFile, WeatherJob, land_weather
from replay.raw import RawIntegrityError, RawStore


@dag(
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=4,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "on_failure_callback": task_failure_alert,
    },
    params={"replay": Param(False, type="boolean"), "refetch": Param(False, type="boolean")},
)
def weather_hourly():
    @task
    def land(params=None, data_interval_start=None):
        settings = Settings.from_env()
        with connect(settings.warehouse_dsn) as conn:
            try:
                land_weather(
                    RawStore(settings.raw_path, conn),
                    data_interval_start.date(),
                    params["refetch"],
                    replay=params["replay"],
                )
            except (NoRawFile, RawIntegrityError) as err:
                raise AirflowFailException(str(err)) from err

    @task
    def load(data_interval_start=None, run_id=None, ti=None):
        settings = Settings.from_env()
        with connect(settings.warehouse_dsn) as conn:
            conn.autocommit = True
            try:
                WeatherJob(settings.raw_path).run(conn, data_interval_start.date(), run_id, ti.try_number)
            except AuditFailed as failed:
                raise AirflowFailException(str(failed)) from failed

    land() >> load()


weather_hourly()
