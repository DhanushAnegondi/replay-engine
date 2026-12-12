# Test output, captured by the lead

Real output of the four test commands, run at the revision on the first line. Dev DSN password redacted.

```text
rev 4b176a1 2026-12-12T06:35:16Z
### $ uv run pytest tests/unit -q
........................................................................ [ 76%]
......................                                                   [100%]
94 passed in 0.78s
### exit=0
### $ make test-int
TEST_ADMIN_DSN=<redacted>ql://<redacted>:<redacted>@localhost:5433/<redacted> uv run pytest tests/integration -q
........................................................................ [ 72%]
............................                                             [100%]
100 passed in 8.52s
### exit=0
### $ make test-dags
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/dags -q
..........................                                               [100%]
26 passed in 2.85s
### exit=0
### $ make test-spark
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/spark -q
.....                                                                    [100%]
=============================== warnings summary ===============================
tests/spark/test_spark_marts.py::test_weather_daily_aggregates_per_city
  /home/airflow/.local/lib/python3.12/site-packages/pyspark/testing/utils.py:127: FutureWarning: PySpark does not yet fully support pandas >= 3.0.0. Some features may not work correctly. It is recommended to use pandas < 3.0.0 for now.
    require_minimum_pandas_version()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
5 passed, 1 warning in 21.75s
### exit=0
```
