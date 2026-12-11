# replay-engine (DE-04)

Idempotent backfill and replay engine: Airflow 3 + Postgres 17 + PySpark on real public data
(Open-Meteo archive, USGS earthquakes). Objective, expected result and owner table: `PLAN.md`.

## Every agent, every task
- Read `PLAN.md` row for your task. Load each listed skill with the Skill tool before writing code
  (the governor checks `ledger/trace.jsonl`; a skipped skill is a send-back). Skills that refuse the Skill tool
  (`poteto-mode`, `principle-*`, `tdd`: disable-model-invocation) are loaded by reading
  `.claude/skills/<name>/SKILL.md` with the Read tool; that read counts.
- Your role file is `.claude/agents/uni-<pack>/<agent>.md` (or `.claude/agents/<agent>.md`); follow its Steps.
- Code style: `ponytail` while writing, `ponytail-review` on your diff before handoff. Process: `poteto-mode`.
- Handoff in the `agent-contract` shape (Status, Changed, Checks with command + exit code, Test RED/GREEN,
  Problems noticed, Open). Max 15 lines.
- Simple beats clever: no class without two callers, no config without two values, no comments that restate code.
- SQL reads like a human wrote it: lowercase keywords are fine, CTEs over nesting, explicit column lists.
- Never `now()`/`datetime.now()` inside a partition's logic: the data interval is the only clock.
- Run only the tests of the unit you changed: `uv run pytest tests/unit -q` or `make test-int`.
- Commit locally per green unit, `type(scope): summary`. Never push; the lead pushes.

## Layout
`src/replay` pipeline core, `src/obskit` observability library, `dq/` data-quality checks (SQL + runner),
`dags/` Airflow DAGs, `sql/` DDL, `tests/` unit + integration, `ledger/` state, trace, governance, lessons.

## Session start
Resume from `ledger/STATE.md`.
