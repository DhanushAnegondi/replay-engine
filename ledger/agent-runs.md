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
