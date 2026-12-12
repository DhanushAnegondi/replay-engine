# PLAN: DE-04 Idempotent backfill and replay engine

## Objective
Prove, on real public data, that any day of history can be **backfilled, replayed or rerun any number of
times and give byte-identical tables**, with every write audited before readers see it.

## Expected result (the definition of done)
1. `docker compose up` starts Postgres 17 + Airflow 3.4.1 (LocalExecutor) + PySpark 4 locally, nothing else.
2. Three Airflow DAGs with different purposes run on real data:
   | DAG | Purpose | Source | Write pattern |
   |---|---|---|---|
   | `weather_hourly` | time-partitioned ingest (**the backfilled one**) | Open-Meteo archive API, 10 cities | write-audit-publish, delete+insert of one day in one transaction |
   | `quake_events` | revision-aware entity upsert | USGS FDSN event API | `MERGE` by event id, newer `updated` wins, older revision ignored |
   | `daily_marts` | derived aggregates | Postgres tables above | Spark job, overwrite of one day per mart |
3. `weather_hourly` backfilled for 2024-01-01..2024-03-31 with `airflow backfill create`; then:
   - every day has exactly 24 x 10 rows (completeness query),
   - an independent oracle (Neon, own code, straight from the API) matches the warehouse values,
   - rerunning the backfill 3 times gives identical per-partition hashes (`rerun_hash_mismatch = 0`),
   - replay from landed raw files (no API calls) gives the same hashes.
4. Failure drills are automated tests: duplicate run, empty source day, audit failure blocks publish,
   revised quake event, killed backfill resumes only unfinished days.
5. `obskit` (observability library, importable) and `dq` (SQL + Python checks, located via env vars) are used by
   every DAG; failures write to `ops.alert` and an optional webhook.
6. CI on GitHub runs lint, unit tests and the integration suite against a Postgres service.
7. README in the `lakehouse-from-scratch` pattern with stack diagram, internal figures, evidence and demo.

## Non-goals (keep it 100x simple)
No Iceberg, dbt, Kafka, Kubernetes, Terraform or Celery. No Great Expectations or Soda. Spark runs in local mode
inside the Airflow image. One verify round per milestone (lakehouse lesson: 11 h lost in verify loops).

## Milestones, owners, skills, models
Governor (Fable) audits every handoff against this table; tracer (Haiku) keeps `ledger/agent-runs.md` from
`ledger/trace.jsonl`. A handoff that skipped its listed skills is sent back.

| # | Task | Agent | Skills (must load) | Model | Reviewer |
|---|---|---|---|---|---|
| M0.1 | Install ponytail, pstack, stack-diagram, diagram-design, agent-browser, auto-ontology, mattpocock engineering skills; record provenance | lead | `stack-selection`, `security-and-hardening` | Opus | - |
| M0.2 | Design doc: grain, keys, write paths, interval mapping, failure table | `data-architect` | `de-design-principles`, `data-modeling`, `hld-principles`, `poteto-mode`, `principle-make-operations-idempotent` | Opus | `data-reviewer` (Sol) + Neon |
| M0.3 | Compose, Airflow image, env layout | `data-engineer` | `orchestration`, `official-docs-only`, `ponytail` | Sonnet | `code-reviewer` (Sol) |
| M1.1 | `replay` core: sources, raw landing, partition writer (WAP) | `etl-developer` | `pipeline-design-patterns`, `python-standards`, `design-patterns`, `ponytail`, `tdd` | Sonnet | `code-reviewer` + `ponytail-review` |
| M1.2 | `obskit` observability library | `python-agent` | `python-standards`, `lld-principles`, `ponytail` | Sonnet | `code-reviewer` |
| M1.3 | `dq` SQL checks + runner | `data-quality-checker` | `data-quality`, `sql-standards` | Sonnet | `data-reviewer` |
| M1.4 | DDL + migrations | `db-developer` | `db-development`, `sql-standards` | Sonnet | `data-reviewer` |
| M2.1 | Three DAGs + backfill planner | `data-engineer` | `orchestration`, `de-design-principles`, `principle-make-operations-idempotent` | Opus | `data-reviewer` (Neon) |
| M2.2 | Spark mart job | `etl-developer` | `spark-engineering`, `ponytail` | Sonnet | `code-reviewer` |
| M2.3 | Pipeline tests + failure drills | `pipeline-tester` | `pipeline-testing`, `software-testing`, `principle-test-behavior-not-implementation` | Sonnet | `ponytail-review` on tests |
| M2.4 | CI workflow | `cicd-engineer` | `cicd-data` | Sonnet | `code-reviewer` |
| M3.1 | Backfill run, determinism + replay proof | `pipeline-maintainer` | `pipeline-operations`, `verification-gate`, `principle-prove-it-works` | Opus | Fable gate |
| M3.2 | Independent reconciliation oracle | Neon (`gemini-4-neon`) | `fact-checker` brief | Neon | - |
| M4.1 | Stack diagram + internal figures (agent-harness article style) | `diagram-maker` | `stack-diagram`, `diagram-design` | Sonnet | `design-reviewer` (Neon) |
| M4.2 | README, evidence, demo | `results-capturer` | `results-capture`, `technical-writing`, `show-me-your-work` | Sonnet | `fact-checker` (Neon) |
| M5.0 | API ingestion audit: 5 lenses, 2 skeptics per finding, fix plan (after user review) | lead (Workflow) | `official-docs-only`, `pipeline-design-patterns`, `debugging` | Sonnet | Opus synthesis |
| M5.1 | T1 body check, T3 replay never fetches, T5 endtime, T8 deletions, T10 R23 | `etl-developer` | `pipeline-design-patterns`, `python-standards`, `pipeline-testing`, `ponytail` | Sonnet | `code-reviewer` + `ponytail-review` (Fable) |
| M5.2 | T2 reject fails the day (R19) | `data-quality-checker` | `data-quality`, `pipeline-testing`, `ponytail` | Sonnet | `code-reviewer` |
| M5.3 | T4 adopt integrity, T6 envelope determinism tests, T9 backfill flags | `python-agent`, `pipeline-tester`, `etl-developer` | `python-standards`, `pipeline-testing`, `orchestration` | Sonnet | `code-reviewer`, `ponytail-review` on tests |
| M5.4 | Drills D1-D7b on the real stack (offline replay, faults, live API, refetch) | `pipeline-maintainer` | `pipeline-operations`, `pipeline-change`, `verification-gate` | Sonnet | independent check (Sonnet; Fable for D7) |
| M5.5 | fig-6, design/runbook, README, demo re-run | `diagram-maker`, `pipeline-maintainer`, `results-capturer` | `diagram-design`, `pipeline-operations`, `results-capture`, `whiteboard`, `agent-browser` | Sonnet | `fact-checker` x3 + `design-reviewer` |
| M6.1 | T1 test of Airflow's reprocess selection (none/failed/completed) on the real metadata DB | `pipeline-tester` | poteto-mode (worker.md), `principle-test-behavior-not-implementation`, `principle-laziness-protocol`, `pipeline-testing`, `orchestration`, `ponytail` | Sonnet | `data-reviewer` + `ponytail-review` on tests (Fable) |
| M6.2 | T2 backfill.py re-pauses a DAG it found paused (L-008) | `data-engineer` | poteto-mode, `principle-fix-root-causes`, `principle-laziness-protocol`, `orchestration`, `pipeline-testing`, `ponytail` | Sonnet | `data-reviewer` + `ponytail-review` (Fable) |
| M6.3 | T3 replay missing/corrupt raw file fails without retry (AirflowFailException in the DAG) | `etl-developer` | poteto-mode, `principle-boundary-discipline`, `principle-test-behavior-not-implementation`, `orchestration`, `pipeline-testing`, `ponytail` | Sonnet | `data-reviewer` + `ponytail-review` (Fable) |
| M6.4 | Live drill: only the failed day reruns under --reprocess failed | `pipeline-maintainer` | poteto-mode, `principle-prove-it-works`, `pipeline-operations`, `verification-gate`, `results-capture` | Sonnet | independent check (Fable) |
| M6.5 | Docs, lessons, governance; governor gate | `pipeline-maintainer`, `governor` | poteto-mode, `pipeline-operations`, `verification-gate`, `agent-contract` | Sonnet, Fable | `fact-checker` |
| Gate | Final acceptance | `governor` | `verification-gate`, `agent-contract` | Fable | - |

Reviewers: Astra (`gpt-6.3-astra`, Codex) and Fable (`claude-fable-5-2`) are approved for any review or gate, alone
or as a pair, in place of Sol or Neon.
Fallback: if Neon, Sol, Astra or Fable is unavailable or out of quota, the same brief runs on Sonnet (review) or Opus
(critical).

## Commit policy
One commit per green unit (`type(scope): summary`). Push to `github.com/DhanushAnegondi/replay-engine` only after
`make check` passes; GitHub holds working code only.
