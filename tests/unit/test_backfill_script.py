import importlib.util
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "backfill", Path(__file__).parents[2] / "scripts" / "backfill.py"
)
backfill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backfill)


def run(run_id, day, state, start_date="2026-12-12T00:31:30+00:00", run_after=None):
    return {
        "run_id": run_id,
        "logical_date": f"{day}T00:00:00+00:00",
        "run_after": run_after or f"{day}T00:00:00+00:00",
        "start_date": start_date,
        "state": state,
    }


def test_root_step_keeps_the_requested_reprocess_behavior():
    assert backfill.reprocess_behavior(0, "failed") == "failed"
    assert backfill.reprocess_behavior(0, "none") == "none"


@pytest.mark.parametrize("requested", ["none", "failed", "completed"])
def test_downstream_steps_rebuild_completed_days_so_marts_follow_their_inputs(requested):
    assert backfill.reprocess_behavior(1, requested) == "completed"


def test_day_states_ignore_scheduled_and_manual_runs_on_the_same_day():
    scheduled = run("scheduled__2024-01-02", "2024-01-01", "failed", start_date="2026-12-12T09:00:00+00:00")
    manual = run("manual__2024-01-02", "2024-01-01", "running", run_after="2026-12-12T09:00:00+00:00")
    ours = run("backfill__2024-01-02", "2024-01-01", "success")
    states = backfill.backfill_day_states([scheduled, manual, ours], [scheduled, manual])
    assert states == {"2024-01-01": "success"}


def test_day_states_keep_a_scheduled_run_the_backfill_took_over():
    taken_over = run("scheduled__2024-01-02", "2024-01-01", "queued")
    assert backfill.backfill_day_states([taken_over], []) == {"2024-01-01": "queued"}


def test_day_states_take_the_latest_started_run_when_run_after_ties():
    older = run("backfill__b", "2024-01-01", "success", start_date="2026-12-12T00:31:30+00:00")
    newer = run("backfill__a", "2024-01-01", "failed", start_date="2026-12-12T00:40:00+00:00")
    assert backfill.backfill_day_states([newer, older], []) == {"2024-01-01": "failed"}
    assert backfill.backfill_day_states([older, newer], []) == {"2024-01-01": "failed"}


def test_day_states_count_a_not_yet_started_run_as_the_latest():
    started = run("backfill__b", "2024-01-01", "success")
    queued = run("backfill__a", "2024-01-01", "queued", start_date="")
    assert backfill.backfill_day_states([queued, started], []) == {"2024-01-01": "queued"}


REFUSED = (
    "airflow.models.backfill.AlreadyRunningBackfill: Another backfill is running for Dag weather_hourly. "
    "There can be only one running backfill per Dag.\n"
)


def test_already_running_backfill_is_detected_from_stderr():
    assert backfill.already_running(subprocess.CompletedProcess([], 1, "", REFUSED))
    assert not backfill.already_running(subprocess.CompletedProcess([], 1, "", "DagNotFound: x"))
    assert not backfill.already_running(subprocess.CompletedProcess([], 0, REFUSED, ""))


def test_create_waits_for_the_active_backfill_then_creates(monkeypatch):
    answers = [
        subprocess.CompletedProcess([], 1, "", REFUSED),
        subprocess.CompletedProcess([], 1, "", REFUSED),
        subprocess.CompletedProcess([], 0, "created", ""),
    ]
    calls = []
    monkeypatch.setattr(backfill, "call", lambda command: calls.append(command) or answers.pop(0))
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    assert backfill.create_backfill(["backfill", "create"], timeout_s=60) is True
    assert len(calls) == 3


def test_create_gives_up_when_the_active_backfill_outlives_the_timeout(monkeypatch):
    monkeypatch.setattr(backfill, "call", lambda command: subprocess.CompletedProcess([], 1, "", REFUSED))
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    assert backfill.create_backfill(["backfill", "create"], timeout_s=-1) is False


def test_create_still_exits_3_on_any_other_airflow_error(monkeypatch):
    monkeypatch.setattr(backfill, "call", lambda command: subprocess.CompletedProcess([], 1, "", "boom"))
    with pytest.raises(SystemExit) as exited:
        backfill.create_backfill(["backfill", "create"], timeout_s=60)
    assert exited.value.code == 3


def test_max_active_runs_defaults_to_two(monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["backfill.py", "--dag", "weather_hourly", "--from", "2024-01-01", "--to", "2024-01-01"]
    )
    assert backfill.parse_args().max_active_runs == 2


def root_backfill_argv(monkeypatch, *flags):
    monkeypatch.setattr(
        "sys.argv",
        ["backfill.py", "--dag", "weather_hourly", "--from", "2024-01-01", "--to", "2024-01-02",
         "--no-downstream", *flags],
    )  # fmt: skip
    created = []
    monkeypatch.setattr(backfill, "upstream_gaps", lambda step, skip: False)
    monkeypatch.setattr(backfill, "airflow", lambda *args: "[]")
    monkeypatch.setattr(backfill, "create_backfill", lambda args, timeout_s: created.append(args) or True)
    monkeypatch.setattr(
        backfill, "wait", lambda step, timeout_s: {"2024-01-01": "success", "2024-01-02": "success"}
    )
    assert backfill.main() == 0
    return created[0]


def reprocess_of(argv):
    return argv[argv.index("--reprocess-behavior") + 1]


@pytest.mark.parametrize(
    ("flags", "expected"),
    [
        ([], "none"),
        (["--replay"], "completed"),
        (["--refetch"], "completed"),
        (["--replay", "--reprocess", "failed"], "failed"),
        (["--refetch", "--reprocess", "none"], "none"),
        (["--reprocess", "failed"], "failed"),
    ],
)
def test_replay_and_refetch_rerun_done_days_unless_reprocess_is_explicit(monkeypatch, flags, expected):
    assert reprocess_of(root_backfill_argv(monkeypatch, *flags)) == expected


PAUSED = '[{"dag_id": "weather_hourly", "is_paused": true}]'
DONE = {"2024-01-01": "success", "2024-01-02": "success"}
PAUSE = ("dags", "pause", "weather_hourly")


def main_with(monkeypatch, unpause_output, states):
    monkeypatch.setattr(
        "sys.argv",
        ["backfill.py", "--dag", "weather_hourly", "--from", "2024-01-01", "--to", "2024-01-02",
         "--no-downstream"],
    )  # fmt: skip
    calls = []
    monkeypatch.setattr(backfill, "upstream_gaps", lambda step, skip: False)
    monkeypatch.setattr(
        backfill, "airflow", lambda *args: calls.append(args) or (unpause_output if "unpause" in args else "")
    )
    monkeypatch.setattr(backfill, "create_backfill", lambda args, timeout_s: True)
    monkeypatch.setattr(backfill, "wait", lambda step, timeout_s: states)
    return backfill.main(), calls


def test_a_dag_found_paused_is_paused_again_after_a_clean_backfill(monkeypatch):
    code, calls = main_with(monkeypatch, PAUSED, DONE)
    assert code == 0
    assert calls[-1] == PAUSE


def test_a_dag_found_unpaused_is_left_unpaused(monkeypatch):
    code, calls = main_with(monkeypatch, "[]", DONE)
    assert code == 0
    assert PAUSE not in calls


def test_a_timed_out_backfill_leaves_the_dag_unpaused_so_active_runs_keep_scheduling(monkeypatch):
    code, calls = main_with(monkeypatch, PAUSED, None)
    assert code == 2
    assert PAUSE not in calls


def test_a_dag_found_paused_is_paused_again_after_a_failed_day(monkeypatch):
    code, calls = main_with(monkeypatch, PAUSED, {"2024-01-01": "success", "2024-01-02": "failed"})
    assert code == 1
    assert calls[-1] == PAUSE
