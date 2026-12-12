# Test output, captured by the lead

Real output of the four test commands, run at the revision on the first line. Dev DSN password redacted.

```text
rev e88c144 2026-12-12T01:58:41Z
### $ uv run pytest tests/unit -q
........................................................................ [ 92%]
......                                                                   [100%]
78 passed in 0.60s
### exit=0
### $ make test-int
TEST_ADMIN_DSN=postgresql://postgres:<redacted>@localhost:5433/postgres uv run pytest tests/integration -q
........................................................................ [ 86%]
...........                                                              [100%]
83 passed in 6.78s
### exit=0
### $ make test-dags
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/dags -q
...........                                                              [100%]
11 passed in 2.37s
### exit=0
### $ make test-spark
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/spark -q
...                                                                      [100%]
=============================== warnings summary ===============================
tests/spark/test_spark_marts.py::test_weather_daily_aggregates_per_city
  /home/airflow/.local/lib/python3.12/site-packages/pyspark/testing/utils.py:127: FutureWarning: PySpark does not yet fully support pandas >= 3.0.0. Some features may not work correctly. It is recommended to use pandas < 3.0.0 for now.
    require_minimum_pandas_version()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 passed, 1 warning in 11.41s
### exit=0
```
