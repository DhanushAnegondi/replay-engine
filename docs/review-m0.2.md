# M0.2 design review: rulings (lead, 2026-12-11)
Reviewers: data-reviewer on Sol (gpt-6.2-sol), second opinion on Neon (gemini-4-neon). One round.
Lead spot-checked: Open-Meteo multi-location returns a JSON array; 2024-01-01..03-31 = 91 days; Airflow 3.4.1
`create_cron_data_intervals` default makes `@daily` a point-in-time timetable.

| # | Finding (who) | Ruling: the simplest fix that closes it |
|---|---|---|
| R1 | Stage race between audit and publish (both) | One `load` task does stage -> audit -> publish on one connection holding the advisory lock. `land` stays a separate, lock-free, idempotent task. Spark mart writes also happen inside the lock-holding task. |
| R2 | `@daily` is point-in-time in Airflow 3 (Neon) | `CronDataIntervalTimetable("0 0 * * *", timezone="UTC")`; ds = data_interval_start date. |
| R3 | Backfill flags (Neon) | Reruns: `--reprocess-behavior completed`; resume: `failed`; pass `--max-active-runs`; planner waits for each backfill to finish before the next. |
| R4 | Hash depends on DateStyle, collation, numeric scale, bytea_output (both) | Every numeric column gets a fixed scale in DDL; hash rows with explicit formatting (`to_char` UTC ISO, numerics as-is at fixed scale) and `order by <key> collate "C"`; no `t::text`. |
| R5 | Quake replay of an older file logs a second hash for the same input (both) | Quake input digest = sha256 over the sorted shas of ALL landed files for ds; replay always applies all of them. |
| R6 | Raw rename is not crash safe (both) | Content-addressed files only: `<ds>.<sha8>.json.gz`, tmp + rename, register; a retry registers an unregistered file. Never rename. |
| R7 | run_log equation fails for dedup and aggregation (both) | Add `rows_collapsed`; constraint `rows_read = rows_written + rows_rejected + rows_collapsed`. |
| R8 | Concurrent quake MERGE across midnight (Sol) | Quake writers take one global lock; after MERGE, recompute partition hashes for every ds whose rows changed (old and new origin day). |
| R9 | Null version fields sort first (Sol) | `updated_ms`, `row_sha256` NOT NULL; rows missing them are rejected before dedup. `row_sha256` = sha256 of the canonical persisted fields, defined once. |
| R10 | Mart readiness and reconcile vs live table (Sol) | daily_marts holds the weather lock for ds and the quake lock while it reads, writes stage, audits stage against core, publishes; records input hashes. |
| R11 | 91 days, empty mismatch view passes (both) | 91 days, 21,840 rows. Verification requires a hash for every expected day for every run, not just an empty view. |
| R12 | Volume audit order dependent (both) | Volume is monitor-only (obskit alert), not a publish gate; a zero-event quake day publishes. |
| R13 | Open-Meteo model and coordinates (Neon) | Pin `models=era5`; map array items to cities by request order (`order by city_id`). |
| R14 | Spark global orderBy (Sol) | Drop it. |
| R15 | Per-day vs whole-backfill publish (Sol) | Agreed scope: per-day atomicity, recorded in design "What we did not build". PLAN.md precedes the spec. |
