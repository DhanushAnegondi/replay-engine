# M5 review fixes

## F1 jobs.py:173, quake land check accepts a body with a reject feature: REAL, fix HELD for a lead ruling
Reproduced with a scratch integration test (removed afterwards, tree clean): body of 66 fixture features plus one
feature with no id lands 1 file; `QuakeJob.run` raises "failed parsing" (R19); after `land_quakes(refetch=True)` with
a good body there are 2 files and `QuakeJob.run` raises again. The day stays failed until the raw file and its
`raw.landed_file` row are removed by hand.
Not fixed: the proposed fix (refuse a body with rejects at land) changes R19 for fresh bodies (no `failed` run_log
row, only the Airflow `task_failed:land` alert). That is a lead ruling, not mine. Options: (a) land-time
`_no_rejects` check plus an integration test (bad body lands nothing, next fetch publishes 66); (b) keep R19 and
drill the delete-row-and-file recovery into the runbook. No RED test committed, since it would break the suite.

## F2 dags land tasks: replay= wiring untested: REAL, fixed
Test `tests/dags/test_dag_integrity.py::test_land_passes_the_replay_param_to_the_lander` (both DAGs, replay True and
False). Commit 4b3b6bd. The code was already correct, so no RED on unchanged code; the mutation (delete the
`replay=params["replay"]` line in both DAGs) is the red: `review-fixes.mut.txt`, 4 failed, 11 passed. Dags restored.

## Suites
dags (container) 15 passed; unit 90 passed; integration 99 passed; ruff check clean; ruff format --check clean.
