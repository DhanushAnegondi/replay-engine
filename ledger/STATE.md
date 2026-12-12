# STATE
- 2026-12-11 M0.1 done: skills/agents installed and recorded in .claude/SOURCES.md; trace hook live.
- M0.2 design (data-architect, Opus) and M0.3 runtime (data-engineer, Sonnet) running.
- M0.2 design returned (docs/design.md, sql/ddl.sql; DDL loads on pg17). Lead accepted per-day publish as a
  documented deviation. Review round running: data-reviewer on Sol, second opinion on Neon. L-001 logged.
- BLOCKED (user action): GitHub App token cannot create repos (403 "Resource not accessible by integration", same as
  lakehouse E-005). Remote origin set; push main once the user creates DhanushAnegondi/replay-engine and grants access.
- Private spec docs/spec/de-04.json removed from unpushed history (filter-branch) and gitignored.
- M1 done (config/db/migrate, obskit, dqkit, sources/raw/parse, jobs.py). R17: quake digest over ops.applied_file.
- M2.2 Spark marts done (9.5 s cold/day). M2.4 CI done (actionlint clean). Running: jobs R17 fix, M2.1 DAGs+planner (Opus), M4.1 figures.
- R17 runbook note: a replay from empty core must also truncate ops.applied_file (else digest names files core lacks).
- M2 done: DAGs + planner (12749af), Spark marts, CI. Migrations now a compose deploy step (0adecd1). M2.3 folded into
  M1.1b tests + M3.1 drills (deviation, see handoffs/M2.md). M4.1 figures returned to docs/figures (lead review pending).
- Next: M3.1 backfill 2024-01-01..03-31 (91 days, 21,840 weather rows), 3 reruns + 1 replay, scheduler-kill drill.
- M3.1 done and lead-verified (21,840 rows, mismatch 0, 1 hash/day). DAGs paused. Next: M3.2 Neon oracle, governor gate
  M1-M3 (Fable), tracer M1-M3, fig-5; then M4.2 README.
- 2026-12-12: gate M1-M3 (governor/Fable) sent back 7 milestones for skipped reviewers; all reviews now run and ruled
  (code-reviewer/Sol, data-reviewer/Neon), fixes merged: b6ffcb0, 0f37108 (R18), b3bce38 (M2.3 drills), b5074ec (dq
  reconcile), 9cb774d (backfill). Lead verified: unit 78, integration 82, dags 11; 3-day real smoke hashes unchanged.
- M3.2 oracle PASS (900bfa0). Running: M4.1 design-reviewer (Neon), M4.2 README (results-capturer). Then fact-checker
  (Neon) on README, final governor gate (Fable), push once the user creates the GitHub repo.

- 2026-12-12 FINAL: governor gate ACCEPT WITH CONDITIONS; follow-ups done (verbatim reviews, monitor fix e88c144, tracer final 99b3cf7). Open: user creates GitHub repo -> push + CI URL (PLAN result 6); Airflow --reprocess failed test (result 4 PARTLY). DAGs paused.

## M5 API hardening (opened 2026-12-12, after user review)
Objective: ingestion that follows good API practice, never silently drops data, keeps raw immutable and replays
offline from it, and gives the same core/mart hashes even though the APIs return different bytes per call.
Expected result: (1) audit findings verified by 2 skeptics each; (2) each surviving fix lands test-first (RED then
GREEN) by its assigned agent; (3) break-it drills on the real stack (fault injection, API refetch, offline replay
with the network cut) show identical hashes and zero lost events; (4) README and design updated from evidence;
(5) governor gate on Fable.
- 2026-12-12 M5 CLOSED: audit -> R19-R23 -> T1-T10 test-first -> drills D1-D7b PASS -> docs, fig-6, demo re-run.
  Governor ACCEPT WITH CONDITIONS (5f508f8); C1 reviews verbatim (91e15a0, c12f8d0), C2 this line + PLAN M5 rows +
  handoffs/M5.md, C4 T4 RED marked not saved. Suites 90/100/15/5 = 210. DAGs paused. Open: GitHub repo (user).
- 2026-12-12 PUSHED: repo github.com/DhanushAnegondi/replay-engine created (user's fine-grained token; the session's
  GitHub App token gets 403 on repo creation), main pushed at f1ffa83. First CI run 48937291234 green: test 35 s
  (ruff, 190 passed), spark 2m42s (spark 5, dags 15). PLAN result 6 MET. Open: Airflow --reprocess failed test (result 4).

## M6 Airflow hardening (opened 2026-12-12, user: "fix the airflow part as well, use pstack skills")
Objective: Airflow's side proven and fixed with the pstack process (poteto-mode worker.md + principle leaves).
Expected result: (1) an automated test, run in CI, of Airflow 3.4.1's own reprocess selection (none / failed /
completed) against the real metadata DB, closing PLAN result 4; (2) the flagged Airflow behaviours fixed test-first
(live run started by unpause, L-008; pointless retries on replay with a missing file), each reviewed; (3) a live
drill where only a failed day reruns under --reprocess failed, hashes unchanged, DAGs paused; (4) docs, governor gate,
push, green CI.
- 2026-12-12 M6 CLOSED: T1 reprocess-selection test (07c9c13), T2 re-pause (b76bbc7), T3 no-retry on missing/corrupt
  raw (f8b8f59), drill D PASS (4b176a1), governor ACCEPT WITH CONDITIONS (83b7ded), conditions closed (7c5f3d1,
  d0ead44), CI 48942988410 green with dags 26. Suites 94/100/26/5 = 225. PLAN results all MET. DAGs paused.
