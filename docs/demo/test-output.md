# Test output, captured by the lead

Real output of the four test commands, run at the revision on the first line. Dev DSN password redacted.

```text
rev 503ca5b 2026-12-12T04:53:44Z
### $ uv run pytest tests/unit -q
........................................................................ [ 80%]
..................                                                       [100%]
90 passed in 0.52s
### exit=0
### $ make test-int
TEST_ADMIN_DSN=postgresql://postgres:<redacted>@localhost:5433/postgres uv run pytest tests/integration -q
........................................................................ [ 72%]
...........................                                              [100%]
99 passed in 8.37s
### exit=0
### $ make test-dags
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/dags -q
...........                                                              [100%]
11 passed in 2.33s
### exit=0
### $ make test-spark
docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/spark -q
.....                                                                    [100%]
=============================== warnings summary ===============================
tests/spark/test_spark_marts.py::test_weather_daily_aggregates_per_city
  /home/airflow/.local/lib/python3.12/site-packages/pyspark/testing/utils.py:127: FutureWarning: PySpark does not yet fully support pandas >= 3.0.0. Some features may not work correctly. It is recommended to use pandas < 3.0.0 for now.
    require_minimum_pandas_version()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
5 passed, 1 warning in 12.44s
### exit=0
```
