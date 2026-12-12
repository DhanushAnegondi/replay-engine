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

## M3.2 to M4 and final gate

Source: `ledger/trace.jsonl` lines 476-2129 (ts 2026-12-12T00:59:22 to 01:54:55). Snapshot taken at 2129 lines, sha256 `6de624a3a7284ea1564f117bedd124aab02262cf9c8148ca7a09560b6bd41228`; the file kept growing while this run read it, so rows after 2129 are excluded. Lines 476-493 were in no earlier table (the M1 to M3.1 section stopped at 475), so they are included here. This tracer run's own rows (session 5325c831, lines 2122-2129) are partial and excluded from the totals.

Native delegate children (session map by `delegate_task` title, same order as L-012 asks):

| Agent (delegate title, session) | Lines | Rows | Failed | Skills loaded | Writes (Write/Edit) | First Bash prints TRACE_CONTEXT | Notes |
|---|---|---|---|---|---|---|---|
| governor, M1-M3 gate (a6456823, Fable) | 479-518 | 11 | 0 | 0 (frontmatter lists verification-gate, agent-contract) | none | no | L-019 |
| tracer, M1-M3 (8a8792e9, Haiku) | 481-547 | 22 | 0 | 0 (frontmatter lists run-trace, project-notebook) | none | no | L-019; scratch in `/tmp/claude-1000/scratch` (494), L-015 |
| diagram-maker, M4.1b fig-5 (d302660f, Sonnet) | 484-521 | 14 | 0 | 3 (diagram-design, verification-gate, ponytail) | none (Bash only) | no | |
| pipeline-tester, M2.3 (eb3ab9e1, Sonnet) | 530-626 | 29 | 2 (589 exit 1, 602 exit 144) | 3 (pipeline-testing, software-testing, ponytail-review) | 1: tests/integration/test_drills.py (561) | no | no isolation, ran beside R18 (L-016); `sleep 1` (589); reads `tasks/*.output` (593, L-013) |
| etl-developer, R18 weather refetch (20f897d2, Opus) | 563-599 | 27 | 0 | 4 (pipeline-design-patterns, python-standards, ponytail, ponytail-review) | 1: tests/integration/test_jobs.py (578, Edit) | no | no isolation (L-016); `git add` (599) in shared checkout |
| data-quality-checker, M1.3 fix (f9134ded, Sonnet) | 606-650 | 23 | 2 (617 exit 127, 643 exit 2) | 4 (data-quality, sql-standards, ponytail, ponytail-review) | none (Bash only) | yes | worktree; scratch in `/tmp/claude-1000/w.bak` and `/tmp/claude-1000/scratch` (642-648, L-015); 643 is `$TMPDIR` unset; commit (650) |
| data-engineer, M2.1 fix (7fd76618, Opus) | 620-665 | 25 | 0 | 5 (orchestration, pipeline-operations, python-standards, ponytail, ponytail-review) | 2: scripts/backfill.py (655 Write, 657 Edit) | yes | worktree |
| results-capturer, M4.2 README (7f4bc57c, Sonnet) | 677-785 | 71 | 1 (677 exit 1) | 3 (results-capture, whiteboard, verification-gate) | 3: scripts/demo.sh (708, 712), README.md (779) | yes | largest native child |
| diagram-maker, M4.1 fig fixes (b00d4509, Sonnet) | 720-773 | 31 | 1 (749 AssertionError, figure layout check) | 3 (stack-diagram, diagram-design, verification-gate) | none (Bash only) | yes | 749 is a real check that failed, then fixed |
| governor, final gate (2c00f053, Fable) | 2118-2129 | 8 | 0 | 2 (verification-gate, agent-contract) | none | yes | |

Native rows: 10 delegate_task children with a trace session in the table above, plus this tracer run (partial, excluded). External-provider delegates with no trace rows at all (lines 476, 527, 528, 675, 787: antigravity and codex targets) are not counted; see L-018.

Lead orchestrator (session e3218ba9, lines 476-2121): 85 rows (Bash 61, delegate_task 16, Read 4, Workflow 2, ToolSearch 1, t3_background_wait 1). Failed 0 at lead level. Skill calls 0. Write/Edit calls 0; its file changes were Bash git commits and sed edits. Reads a background task output file at 1608 (and 1609), the L-013 pattern by the orchestrator itself.

Workflow agents (agent_type `workflow-subagent`, session e3218ba9; launched by the two Workflow calls at 788 and 1619):

| Workflow run | Launch line | Agents (journal) | Unique tool calls | Tool errors (transcripts) | Skills | Write/Edit | TRACE_CONTEXT in brief | Identical Bash 3+ |
|---|---|---|---|---|---|---|---|---|
| wf_e7e0c844-04e, readme-adversarial-factcheck (Find 6, Verify 98, Synthesize 1) | 788 (01:34:24) | 105 | 607 (Bash 435, WebFetch 38, Read 14, ToolSearch 12, WebSearch 3, StructuredOutput 105) | 4 | 0 | 0 | 0 of 105 | 0 |
| wf_d7acbc48-cf3, readme-fix-verify (Verify 54, Report 1) | 1619 (01:47:16) | 55 | 379 (Bash 301, WebFetch 15, ToolSearch 7, Read 1, StructuredOutput 55) | 4 | 0 | 0 | 0 of 55 | 0 |

Totals for workflows: 160 agents, 986 unique tool calls in transcripts. Trace cross-check: 985 tool rows (978 PostToolUse, 7 PostToolUseFailure) carry 160 distinct `agent_id`s; one agent differs by one call, and the transcripts show 8 tool errors against the trace's 7 failure rows. The earlier raw counts (1052 and 669 tool uses) double-counted repeated assistant rows; the deduplicated counts above are the ones to use.

Failed calls in range (13): 589 eb3ab9e1 exit 1 (`kill` of two PIDs, then `cp`; cause not in trace); 602 eb3ab9e1 exit 144 (`pkill -f`); 617 f9134ded exit 127 (`ugrep` on a missing `sql/*.sql`); 643 f9134ded exit 2 (`$TMPDIR` unset); 677 results-capturer exit 1; 749 diagram-maker AssertionError (layout check); workflow rows 888, 964 (`origin/main` unknown, the repo has no origin remote), 1193, 1833, 1960, 1981, 2099. Tool output is not in the trace (L-005 caveat), so exit codes without error text are not diagnosed.

Repeats of existing lessons:
- L-012: 5 of 10 traced native children did not print TRACE_CONTEXT first: governor M1-M3 (477), tracer M1-M3 (478), diagram-maker M4.1b (483), pipeline-tester M2.3 (529), R18 (562). All 160 workflow agents also lacked it (new form, L-017).
- L-013: 593 (eb3ab9e1 `tail` of `tasks/bufdp1x0h.output`) and 1608-1609 (orchestrator reads `tasks/wlgswkh1i.output`).
- L-015: 494 (tracer `mkdir -p /tmp/claude-1000/scratch`), 642-648 (f9134ded `/tmp/claude-1000/w.bak`, `/tmp/claude-1000/scratch`).
- L-016: 529 (M2.3) and 562 (R18) ran in the same checkout with no isolation, overlapping 01:05:05 to 01:08:17. The kill at 589 falls inside that window.

Not repeats: L-014 (0 bare `pytest tests` calls), L-001 (0 `SKILL.md` reads via Bash in range), L-004 (no apt calls).

Loops: no identical Bash command 3 or more times in any transcript (workflow agents checked on full input). In the lead-level trace, the `SCR=` prefix repeats are a 240-character truncation artifact, not a loop.

Skipped skills (frontmatter preloads): governor M1-M3 loaded 0 of 2 listed skills; tracer M1-M3 loaded 0 of 2. Workflow agents loaded 0 skills and their briefs named none; logged as a brief gap under L-017, not as a skipped skill, because no PLAN row names skills for them.

### Project totals (trace lines 1-2129, frozen snapshot)

- Trace rows: 2129. Tool rows: 1803 (failed 22: lead-level 15, workflow 7).
- Agents: 26 lead-type sessions (orchestrator, delegate children, M0 and M1 sessions); 2 Agent-tool subagents (governor, tracer); 160 workflow agents. 5 further external-provider delegates have no trace rows.
- Skill calls: 76. Most used: ponytail 14, ponytail-review 12, python-standards 7, verification-gate 5.
- Identical Bash 3+ loops: 0 new in lines 476-2129; none in lines 1-475 (the M1 to M3.1 section recorded L-012 as a near-loop).
- Skipped skills: governor M1-M3 and tracer M1-M3 (frontmatter preloads); workflow agents, brief gap.

### Hotspots

- eb3ab9e1 (M2.3 pipeline-tester): 2 failed calls, kill/pkill of processes in a shared checkout, polling of a task output file, no isolation.
- f9134ded (M1.3 fix): 2 failed calls and scratch outside the scratchpad (L-015).
- Workflow runs: 7 failed rows, 0 TRACE_CONTEXT in 160 briefs (L-017).
- External-provider delegates: 5 of 16 `delegate_task` calls are untraceable (L-018).
- R18 and M2.3 concurrent without isolation (L-016): the same incident class as the lessons record, repeated in the brief template only as an unapplied rule.

## M5 API hardening (tracer close, run_id 2026-12-12-M5)

Source: `ledger/trace.jsonl` lines 2203-3267 (ts 03:25:40 to 05:03:10; the governor's M5 start). Lines 2130-2202 are the M4 close and are not M5. Workflow transcripts: `wf_0cccafa8-b4f` (audit), `wf_05566575-e62` (build and review), `wf_8f6e01d5-ce1` (drills), `wf_f2e7aca9-c41` (docs, figures, fact-check, gate). Counts are from the transcripts (deduplicated by tool_use id); the trace has 14 failure rows in range against 13 failed tool results in the transcripts (L-005: trace `ok` is not the exit code).

| Agent (run, label) | Model | Task | Tool calls | Failed | Skills loaded (listed) | Outcome |
|---|---|---|---|---|---|---|
| audit `wf_0cccafa8-b4f`, 66 workflow agents (probe, verify:*) | sonnet-5-5 | API audit: 30 findings, 2 skeptics each | 254 (Bash 184, StructuredOutput 66) | 3 | 0 (briefs named none) | 23 findings survived; `audit.json`; 0 writes. Fails: StructuredOutput reject (a35fc3ac, trace 2231, root keys `findings`/`covered_ok` missing), grep exit 2 (a7e9c5db), grep exit 1 = no match (aa83f8e0, not a fault) |
| build `wf_05566575-e62`, builders T1, T2, T3, T4, T5, T6, T8 (7) | sonnet-5-5 | Test-first fixes, RED/GREEN, mutation checks | 130 | 1 | 20 (T6 0 of pipeline-testing, verification-gate) | Committed; governor: test-first met for T1, T2, T3, T5, T8; T4 RED prose only; T6 no RED by nature. Fail: T8 `Monitor` not available |
| review `wf_05566575-e62`, code-reviewer review:T1 to T8 without T7 (7) | sonnet (opus effort per meta) | Independent review, reruns | 36 | 0 | 0 of 2 each (briefs named ponytail-review, verification-gate) | No verdict file in `ledger/reviews/` (V2). T9 had no reviewer |
| drills `wf_8f6e01d5-ce1`, drill D1, D2, D4, D6, D7a, D7b (6) and check (6) | sonnet-5-5 (fable-5-2 on 48 entries) | Real-network and fault drills, checks | 220 | 6 | 6; 9 of 12 loaded none | D1 12/12 hashes equal; D2/D5 fault injection; D7b 91 files refetched, 6328 shared features identical. Fails: D7a exit 127 (cause not in output), D4 exit 128 (own command: `-o` and `-a` together), D2 exit 144 (not in output), D7b 3 (Monitor not available; own Python TypeError; one unresolved) |
| docs, figures, fact-check, gate `wf_f2e7aca9-c41`, 11 agents (docs:T7, docs:README, docs:fixes, fact:0-2, design:fig-6, build:fig-6, build:T9, gate:governor, gate:tracer) | sonnet-5-5; fable-5-2 (governor); haiku-5-5 (tracer) | Docs pass, figures, 3 fact-checks, final gate | 208 | 3 | 13 (verification-gate 5, diagram-design 2); zero: docs:fixes, governor, tracer | Governor ACCEPT WITH CONDITIONS (5f508f8). Fails: fact:0 exit 1 (psql line, cause not shown), docs:fixes exit 1 (Playwright script, not shown), governor exit 2 (`sed` on `tests/integration/conftest.py` with no `cd`; L-022) |
| lead `e3218ba9` (M5 orchestration, Bash and workflow calls) | opus (lead) | Spawns, reads, commits | 51 tool rows | 3 | 0 Skill calls | Fails: `t3_background_wait` task_not_found (trace 2206, L-013); read of `tasks/*.output` (2573, exit 1; L-013); `t3_background_wait` failure (3224) |
| tracer, this run (`gate:tracer`, abfe2f87; this close) | claude-haiku-5-5 | Close M5 run table, lessons, brief template | counted at end of run | 0 | 0 Skill calls (no Skill tool here); `run-trace`, `project-notebook` read by Read of SKILL.md | This section; L-021 to L-023; brief template edits; local commit |

Totals (M5 range): 103 workflow agents (66 + 14 + 12 + 11); 848 transcript tool calls; 39 Skill calls; 13 failed tool results in workflows, 3 at lead level. Brief TRACE_CONTEXT in the first prompt: audit 0 of 66, build 0 of 14, drills 1 of 12, final 11 of 11 (the lead fixed it from trace 3041; the governor's V5 counted the same gap). Identical Bash 3 or more times: none in any transcript. Loops: 4 `until grep ... ; do sleep` polls on run output files (trace 2933, 2986, 2987, 3113) and 4 reads of `tasks/*.output` (2573, 2574, 2744, 2772) = L-013 again.

Repeats of existing lessons: L-011 (no verdict in ledger for code reviews, and no reviewer for T9); L-013 (polls, output reads, `Monitor` and `t3_background_wait` misuse); L-017 (91 of 92 audit, build and drill workflow agents launched with no TRACE_CONTEXT in their prompt); L-019 (7 of 7 reviewers, 9 of 12 drill agents, governor and tracer loaded 0 skills while their briefs or frontmatter listed them). L-015 not repeated: the `/tmp` hits in range are harness task reads or scratchpad paths. L-020 obeyed from T9 on (trace 3063: commit, then mutate, then `git checkout --`).

New lessons: L-021 (PLAN row missing), L-022 (Bash cwd), L-023 (StructuredOutput keys). Brief template edited: lines for L-011, L-013, L-017, L-019 sharpened; lines for L-021 to L-023 added.
