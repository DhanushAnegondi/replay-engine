# Agent runs

## M0

Source: `ledger/trace.jsonl` lines 1-87 (ts 2026-12-11T22:24:59 to 22:39:54), the rows before the first M1 line (line 88, M1.4 delegate at 22:40:09). M1 sessions (ff9757b3, 4d07a41e, 784e0fa2, ae1b2621) start at 22:40:11 or later and are excluded.

Session map: e3218ba9 = lead (Opus), a1ba8ace = M0.2 data-architect (Opus), 3ad641ca = M0.3 data-engineer (Sonnet). No separate architect revision session exists before M1; the only Read of `data-architect.md` before M1 is the architect's own run (line 4).

| Agent (session) | Rows | Tool calls | Failed (ok:false) | Skills (Skill tool) | Read by hand | Distinct files written | Repeated identical calls (3+) |
|---|---|---|---|---|---|---|---|
| lead (e3218ba9, Opus) | 30 | 30 (Bash 24, delegate_task 4, ToolSearch 1, thread_send 1) | 0 | none | none | CLAUDE.md, ledger/STATE.md, ledger/lessons.md (L-002), docs/review-m0.2.md, docs/design.md (append), sql/migrations/001_init.sql (git mv), .claude/SOURCES.md; Bash-written, not captured as Write | 0 |
| data-architect (a1ba8ace, Opus) | 19 | 19 (Bash 10, Skill 4, Write 3, Read 2) | 0 | de-design-principles, data-modeling, hld-principles, agent-contract | poteto-mode, principle-make-operations-idempotent (SKILL.md) | docs/design.md (written twice, revision of own draft), sql/ddl.sql | 0 |
| data-engineer (3ad641ca, Sonnet) | 37 | 37 (Bash 17, Write 6, Edit 4, background_wait 5, Skill 4, ToolSearch 1) | 0 | orchestration, official-docs-only, ponytail, ponytail-review | none | docker/airflow/Dockerfile, docker/postgres/init.sql, docker-compose.yml, Makefile, pyproject.toml, .env.example | 0 (docker-compose.yml edited twice, not a loop) |
| SubagentStop (general-purpose a99a0596) | 1 | n/a | n/a | n/a | n/a | n/a | n/a |

Totals: 86 tool rows + 1 SubagentStop row = 87 lines. Failed calls by hook: 0. Repeated identical calls: 0. Loops: none.

### Notes

- The `ok` field is always true in this window, so it does not show semantic failures. The data-engineer build failure (line 44 log grep, line 45 grep, line 46 Dockerfile Edit) and the Spark JDBC failure logged as L-002 both appear as ok:true rows. See L-005.
- Engineer build failure (line 44-46): the Dockerfile base-image Java package was checked by a `docker run` probe after the `make up` log grep; root cause inferred (the build log is not in the trace). See L-004.
- Lead rows 25-26 change git identity and `--amend --reset-author` on a commit in the repo history. Recorded as observed; not judged here.
- The architect's Read of two `SKILL.md` files (lines 79-80) is the L-001 workaround working as written.

## M1 to M3.1

Source: `ledger/trace.jsonl` lines 88-475 (ts 2026-12-11T22:40:09 to 2026-12-12T00:59:09). Snapshot taken at 493 lines, sha256 `c87845a07a0384d3a643dd8408d6ed282cdaa53ae547d9d1e86a556e1272e548`; the file grew while this run read it. Lines 476 onward are M3.2 and later and are excluded.

Session map: `agent_type` is `lead` on every T3 delegate child row (L-011), so each session is mapped to its `delegate_task` title row. Subagents spawned by the Agent tool keep their real type (governor, tracer, web-fetch).

| Agent (milestone, session) | Lines | Rows | Tool calls | Failed (ok:false) | Skills loaded (Skill tool) | SKILL.md read by Bash or Read | Repeated identical 3+ | Distinct files written (Write/Edit tool) | Duration (first to last row) |
|---|---|---|---|---|---|---|---|---|---|
| db-developer (M1.4, ff9757b3, Sonnet) | 89-161 | 23 | 23 | 0 | db-development, sql-standards, python-standards, ponytail, ponytail-review | none | 0 | 5: tests/unit/test_db.py (123), tests/integration/test_migrate.py (129), src/replay/config.py (133), src/replay/db.py (135), src/replay/migrate.py (138) | 22:40:11 to 22:41:59 (1m48s) |
| etl-developer (M1.1a, 4d07a41e, Sonnet) | 98-209 | 21 | 21 | 0 | pipeline-design-patterns, python-standards, design-patterns, ponytail, ponytail-review | tdd (Bash cat, 102) | 0 | 1: tests/unit/test_parse.py (Write 182, Edit 186). Source files written by Bash, not captured | 22:40:22 to 22:45:04 (4m42s) |
| python-agent (M1.2, 784e0fa2, Sonnet) | 107-191 | 19 | 19 | 1 (177, pytest FAILURES, exit 1) | python-standards, lld-principles, ponytail, ponytail-review | none | 0 | 0 Write/Edit. Bash heredoc writes tests/unit/test_obskit.py (157) and tests/integration/test_obskit.py (165); sed/python edits 173, 178, 184 | 22:40:31 to 22:42:57 (2m26s) |
| data-quality-checker (M1.3, ae1b2621, Sonnet) | 113-192 | 17 | 17 | 0 | data-quality, sql-standards, ponytail, ponytail-review | none | 0 | 1: tests/integration/test_dq.py (164) | 22:40:40 to 22:43:08 (2m28s) |
| etl-developer (M1.1b, dbcdc8ee, Opus) | 217-346 | 39 | 39 | 2 (286 pytest collection error on tests/spark; 290 ruff format exit 1) | pipeline-design-patterns, python-standards, design-patterns, ponytail, ponytail-review | tdd (Bash 222, Read 227), principle-make-operations-idempotent (Bash 222, Read 228) | 0 identical; 4 test runs share the `set -a; . ./.env` prefix (275, 285, 288, 289) | 4: tests/integration/test_jobs.py (271), tests/unit/test_jobs.py (272), src/replay/jobs.py (284, Write); tests/unit/test_sources.py (274, Edit) | 22:46:04 to 22:55:53 (9m49s) |
| etl-developer (M2.2, b29c8100, Sonnet) | 229-281 | 23 | 23 | 0 | spark-engineering, python-standards, ponytail, ponytail-review | none | 0 | 0 Write/Edit (Bash-written, not captured) | 22:46:14 to 22:50:45 (4m31s) |
| cicd-engineer (M2.4, 1e5bde9e, Sonnet) | 254-263 | 10 | 10 | 1 (257, exit 127 command not found) | cicd-data, ponytail, ponytail-review | none | 0 | 0 Write/Edit | 22:47:18 to 22:48:00 (42s) |
| data-engineer (M2.1, 3d4f8c74, Opus) | 300-375 | 36 | 36 | 0 | orchestration, de-design-principles, official-docs-only, ponytail, ponytail-review | principle-make-operations-idempotent (Read 311) | 0 | 1: scripts/backfill.py (355). Also Bash cp to /tmp root (352, L-014) | 22:54:30 to 23:03:16 (8m46s) |
| web-fetch child of M2.1 (3d4f8c74:web-fetch) | 326-341 | 9 | 9 | 0 | n/a | n/a | 0 | 0 | 22:55:14 to 22:55:38 (24s) |
| pipeline-maintainer (M3.1, ce5c2515, Opus) | 407-472 | 55 | 55 | 1 (457, background_wait task_not_found) | pipeline-operations, verification-gate, ponytail | principle-prove-it-works (Bash 414), poteto-mode (Bash 415) | 0 identical; polling: `cat tasks/<id>.output` 6x (433, 436, 453, 459, 464, 468) and background_wait 7x (431, 435, 441, 457, 458, 463, 467) (L-012) | 4: docs/evidence/M3.1/01-baseline.md (427), 02-backfill.md (432), 03-rerun.md (439), docs/runbook.md (442, Write; 446 and 470 Edit) | 23:07:24 to 00:58:01 (1h50m37s) |
| lead, M3.1 verify (96350299) | 448-452 | 5 | 5 | 0 | none | none | 0 | 0 | 23:57:44 to 23:57:57 (13s) |
| lead orchestrator (e3218ba9) | 88-475, lead rows | 77 | 76 (+1 SubagentStop at 384) | 2 (175 ruff I001 exit 1; 245 `gh repo create` permission denied, external block) | none | none | 0 | 4: docker/postgres/init.sh (195), .env.example (196), scratchpad fix_creds.py (198), docs/style/figure-style.md (310, M4 prep) | 22:40:09 to 00:59:09 (2h19m) |

Lead tool mix (76 calls): Bash 51, delegate_task 11, Read 6, Write 4, Agent 2 (M0-close governor at 119 and tracer at 121), t3_thread_send 1, ToolSearch 1.

Not counted in the M1-M3.1 rows:

| Run | Lines | Rows | Calls | Failed | Note |
|---|---|---|---|---|---|
| governor, M0 close (acc7af87) | 120-148 | 7 | 5 | 0 | Bash only; M0 gate, run after the M0 table was written |
| tracer, M0 close (a33a4b26) | 122-155 | 10 | 8 | 0 | wrote the M0 section (150) and L-004, L-005 (152); a prior run, not this one |
| 't' probe (session t) | 169 | 1 | 1 | 1 (exit 2, `ls nope`) | hook self-test, kept in the M1-M3.1 count of 335 but not a work failure |
| design-review child, M4.1 (d7a6575e, diagram-maker) | 314-403 | 36 | 36 | 1 (331, exit 1) | M4.1 is out of scope; kept out of the table |

Line check: 388 rows in lines 88-475 = 334 (M1-M3.1 rows above) + 1 (probe, line 169) + 36 (M4.1, line 314-403) + 17 (M0-close governor and tracer). Tool calls: 370 = 334 + 36 (governor, tracer and SubagentStop rows excluded, as they carry no call).

### Notes

- Failure hotspots: 286 and 290 (M1.1b), 177 (M1.2 obskit pytest FAILURES), 175 (lead, ruff I001 on conftest), 257 (M2.4 command not found), 457 (M3.1 wait on finished task). External blocks: 245 (GitHub repo create permission, same as E-005).
- Loops: none with identical arguments 3+ times. The M3.1 polling pattern (L-012) is the one near-loop. The M1.1b test reruns (275, 285, 288, 289) are the fix-and-rerun cycle after 286 and are not a loop.
- Skipped skills: none. Each PLAN.md skill for M1.1, M1.2, M1.3, M1.4, M2.1, M2.2, M2.4 and M3.1 was loaded by Skill, Read or Bash cat. principle-prove-it-works is read by Bash because it is disable-model-invocation (L-001).
- Skipped agents: M2.3 pipeline-tester has no session (folded into M1.1b and M3.1 per M2 handoff, a documented deviation).
- Unverified: PLAN.md names code-reviewer and data-reviewer gates for M1.1 to M2.4. No reviewer session appears in lines 88-475. Either they ran outside the trace or they did not run; the trace cannot say which.
- Brief text is cut to 240 characters in the trace (delegate `input`), so whether briefs carried TRACE_CONTEXT cannot be verified here.
- `ok:true` caveat (L-005): the trace stores no command output, so an ok:true row that hid a failure cannot be ruled out from the trace. The 9 failure rows in the snapshot each carry an error field.
