# Module interfaces (lead, M1). Builders code to these signatures; change one only via the lead.

```
src/replay/                      pipeline core
  config.py    Settings.from_env() -> frozen dataclass: warehouse_dsn, raw_path, dq_checks_path, alert_webhook_url
  db.py        connect(dsn) -> psycopg.Connection
               advisory_locks(conn, *keys: tuple[int, int])   context manager; takes keys SORTED (no deadlock)
  migrate.py   apply(conn, migrations_dir) -> list[str]        applies sql/migrations/NNN_*.sql once, in order,
                                                               recorded in ops.schema_migration; `python -m replay.migrate`
  raw.py       RawStore(root, conn).land(source, ds, payload: bytes) -> LandedFile   content-addressed, write-once
               RawStore.files(source, ds) -> list[LandedFile]   sorted by sha; read(f) verifies sha256
  sources.py   fetch_weather(ds, cities) -> bytes ; fetch_quakes(ds) -> bytes   (httpx + tenacity, the only API calls)
  jobs.py      PartitionJob (template method): run(conn, ds, run_id, try_number) =
                 locks -> stage() -> dqkit audits -> publish() -> ops hash + ops.run_log, one transaction
               WeatherJob, QuakeJob, MartJob(PartitionJob)  only stage()/publish()/lock_keys differ
  plan.py      plan(root_dag, start, end) -> list[BackfillStep]  identity edges: weather/quake -> daily_marts
src/obskit/                      observability library (importable anywhere, no Airflow import at module top)
  Monitor(conn, source, ds, run_id, sinks).missing_values(table, columns, where) / completeness(table, expected_rows, where)
     / volume(table, low, high, where) / freshness(table, ts_column, max_lag, as_of) -> CheckResult
  Monitor.report(*results) sends one Alert per failure; sinks_from_env(conn=None) -> [LogSink, TableSink?, WebhookSink?]
  sinks: LogSink, TableSink (ops.alert), WebhookSink(url) ; sinks_from_env()
  airflow_callbacks.task_failure_alert(context)   on_failure_callback for every DAG
src/dqkit/                       data-quality runner
  run_checks(conn, table, ds, checks_path=Settings.dq_checks_path) -> list[Violation(check, rows, sample)]
  SQL lives at $DQ_CHECKS_PATH/<schema.table>/<check>.sql; each file is ONE select returning violating rows,
  parameter %(ds)s only. Zero rows = pass.
tests/conftest.py                `warehouse` (session: fresh DB `warehouse_test`, all migrations) and `conn`
                                 (function: truncates raw/stage/core.weather_hourly,quake_event/mart/ops, keeps core.city)
```
Lock keys: weather (1, yyyymmdd), quake (2, 0) global, marts (3, yyyymmdd). Marts also take (1, yyyymmdd) and (2, 0).
