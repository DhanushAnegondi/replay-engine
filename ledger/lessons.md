# Lessons

Recurring failure patterns. Newest on top. Each: pattern, why it happened, the check that now catches it.

## replay-engine
- L-001 (2026-12-11, M0.2): pstack `poteto-mode`/`principle-*` are disable-model-invocation; the Skill tool refuses them. Rule: load by Read of SKILL.md (CLAUDE.md updated). Evidence: architect handoff.
- L-002 (2026-12-11, M0.3 verify): Spark JDBC to Postgres fails "No suitable driver" unless `.option("driver","org.postgresql.Driver")` is set, even with the jar on spark.jars. Lead reproduced and fixed by hand; goes into the Spark brief.
- L-003 (2026-12-11, M0.2 review): two vendors (Sol, Neon) each found blocking issues the other missed (Sol: concurrent MERGE, null version sort; Neon: Airflow 3 @daily is point-in-time). Keep two-vendor design review for one-way-door designs only.
- L-004 (2026-12-11, M0.3 build): Rule: probe the base image's package names (`docker run --entrypoint bash <image> -c 'apt-cache policy <pkg>'`) before writing an apt line in a Dockerfile. Evidence: trace line 44 (base-image probe after `make up` log grep) followed by line 46 Dockerfile Edit; root cause inferred, build log not in trace.
- L-005 (2026-12-11, M0 trace): Rule: a trace row with ok:true only means the tool returned; check the command's real output before counting it as passed. Evidence: trace lines 28-47 all ok:true while the `make up` build failed (line 44 log grep); L-002 Spark JDBC failure also logged ok:true.
