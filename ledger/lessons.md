# Lessons

Recurring failure patterns. Newest on top. Each: pattern, why it happened, the check that now catches it.

## replay-engine
- L-001 (2026-12-11, M0.2): pstack `poteto-mode`/`principle-*` are disable-model-invocation; the Skill tool refuses them. Rule: load by Read of SKILL.md (CLAUDE.md updated). Evidence: architect handoff.
- L-002 (2026-12-11, M0.3 verify): Spark JDBC to Postgres fails "No suitable driver" unless `.option("driver","org.postgresql.Driver")` is set, even with the jar on spark.jars. Lead reproduced and fixed by hand; goes into the Spark brief.
- L-003 (2026-12-11, M0.2 review): two vendors (Sol, Neon) each found blocking issues the other missed (Sol: concurrent MERGE, null version sort; Neon: Airflow 3 @daily is point-in-time). Keep two-vendor design review for one-way-door designs only.
- L-004 (2026-12-11, M0.3 build): Rule: probe the base image's package names (`docker run --entrypoint bash <image> -c 'apt-cache policy <pkg>'`) before writing an apt line in a Dockerfile. Evidence: trace line 44 (base-image probe after `make up` log grep) followed by line 46 Dockerfile Edit; root cause inferred, build log not in trace.
- L-005 (2026-12-11, M0 trace): Rule: a trace row with ok:true only means the tool returned; check the command's real output before counting it as passed. Evidence: trace lines 28-47 all ok:true while the `make up` build failed (line 44 log grep); L-002 Spark JDBC failure also logged ok:true.
- L-006 (2026-12-11, M2.1): `airflow dags test <dag> D` runs the interval ending at D, so it loads ds D-1 with a data-interval timetable. Rule: pass D+1 to test ds D; backfills are unaffected.
- L-007 (2026-12-11, M2.2/M2.1): two agents found the dev warehouse unmigrated and migrated it by hand. Rule: migrations are a deploy step (compose `warehouse-migrate`, 0adecd1), never an agent's manual fix.
- L-008 (2026-12-11, M2.1): `airflow dags unpause` (needed so backfill runs leave queued) also starts the live schedule; with ERA5's 5-day lag the live run fails its audit. Accepted as evidence that the audit gate blocks incomplete data.
- L-009 (2026-12-12, M3.1): a manual `dags test` run occupies its logical date, so a later backfill skips that day. Rule: test on dates outside the backfill range, or delete those runs before backfilling.
- L-010 (2026-12-12, M3.1): after a scheduler kill, Airflow resumes the running backfill by itself; `backfill create` returns AlreadyRunningBackfill until it ends. Rule: resume = wait for the old backfill, then `--reprocess failed` (docs/runbook.md).
- L-011 (2026-12-12, gate M1-M3): the lead skipped PLAN reviewers on 7 milestones after being sent back for the same at M0.3. Rule: a milestone is not closed in STATE.md until its PLAN reviewer's verdict is in the ledger; the lead dispatches the reviewer in the same turn as accepting the handoff.

