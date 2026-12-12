import time
from datetime import datetime, timedelta, timezone

import pytest
from airflow.models.backfill import ReprocessBehavior, _do_dry_run
from airflow.models.dagrun import DagRun
from airflow.models.serialized_dag import SerializedDagModel
from airflow.settings import Session
from airflow.utils.state import DagRunState
from airflow.utils.types import DagRunType

DAG_ID = "weather_hourly"
DAY1 = datetime(2024, 1, 1, tzinfo=timezone.utc)
SERIALIZE_WAIT_SECONDS = 120
SEEDED = {
    1: (DagRunType.BACKFILL_JOB, DagRunState.SUCCESS),
    2: (DagRunType.BACKFILL_JOB, DagRunState.FAILED),
    3: (DagRunType.SCHEDULED, DagRunState.SUCCESS),
    4: (DagRunType.SCHEDULED, DagRunState.FAILED),
    5: (DagRunType.MANUAL, DagRunState.FAILED),
    6: (DagRunType.BACKFILL_JOB, DagRunState.RUNNING),
    7: (DagRunType.BACKFILL_JOB, DagRunState.QUEUED),
}
SELECTED = {
    ReprocessBehavior.NONE: {8},
    ReprocessBehavior.FAILED: {2, 4, 5, 8},
    ReprocessBehavior.COMPLETED: {1, 2, 3, 4, 5, 8},
}


def wait_for_serialized_dag(session):
    deadline = time.monotonic() + SERIALIZE_WAIT_SECONDS
    while session.scalar(SerializedDagModel.latest_item_select_object(DAG_ID)) is None:
        if time.monotonic() > deadline:
            pytest.fail(f"{DAG_ID} not serialized after {SERIALIZE_WAIT_SECONDS}s, is the dag-processor up?")
        time.sleep(2)
        session.rollback()


@pytest.fixture
def session():
    with Session() as session:
        wait_for_serialized_dag(session)
        session.query(DagRun).filter(
            DagRun.dag_id == DAG_ID, DagRun.logical_date.between(DAY1, DAY1 + timedelta(days=7))
        ).delete()
        for day, (run_type, state) in SEEDED.items():
            logical = DAY1 + timedelta(days=day - 1)
            session.add(
                DagRun(
                    dag_id=DAG_ID,
                    run_id=f"probe_{day}",
                    run_type=run_type,
                    state=state,
                    logical_date=logical,
                    run_after=logical + timedelta(days=1),
                    start_date=logical + timedelta(days=1),
                )
            )
        session.flush()
        yield session
        session.rollback()


@pytest.mark.parametrize("behavior", list(ReprocessBehavior))
def test_airflow_private_do_dry_run_selects_dates_per_reprocess_behavior(session, behavior):
    infos = _do_dry_run(
        dag_id=DAG_ID,
        from_date=DAY1,
        to_date=DAY1 + timedelta(days=7),
        reverse=False,
        reprocess_behavior=behavior,
        session=session,
    )
    assert {i.logical_date.day for i in infos} == SELECTED[behavior]
