# Retro code review M1.1/M1.2/M2.2/M2.4 (code-reviewer, Sol)

Verbatim completion report as returned to the lead (T3 delegate_task), copied from the session transcript on 2026-12-12. Rulings: ledger/governance.md.

Reviewed all four units against the brief, design rulings, and 91-day backfill evidence. No `done.md` was present.

- **M1.1 — Fix first. BLOCKING** [raw.py:32](/home/user/Downloads/Vertical/replay-engine/src/replay/raw.py:32) Two landing tasks receiving identical bytes share a temp path. One can rename it while the other is still writing, exposing an incomplete gzip or causing the second rename to fail. Use a unique temp file and install it atomically without overwriting.
- **M1.1 — BLOCKING** [jobs.py:129](/home/user/Downloads/Vertical/replay-engine/src/replay/jobs.py:129) If ERA5 returns null-filled data before the archive is ready, every weather rerun reuses that file and fails audit after the source has recovered. Add a weather refresh path that selects a replacement while preserving the original raw file.
- **M1.1 — BLOCKING** [jobs.py:325](/home/user/Downloads/Vertical/replay-engine/src/replay/jobs.py:325) A database error during the volume query fails the Airflow task after the quake publish and its success log have committed. Isolate that monitor failure so a successful publish stays successful.
- **M1.1 — LATER** [test_jobs.py:220](/home/user/Downloads/Vertical/replay-engine/tests/integration/test_jobs.py:220) The lock test checks contention during publish. It would pass if stage and audit ran unlocked and the lock was acquired just before publish.
- **M1.2 — Fix first. BLOCKING** [core.py:74](/home/user/Downloads/Vertical/replay-engine/src/obskit/core.py:74) A failed webhook logs the full URL, exposing tokens embedded in its path. Log the status or exception type and test that the token stays out of logs.
- **M1.2 — LATER** [core.py:100](/home/user/Downloads/Vertical/replay-engine/src/obskit/core.py:100) `where` accepts raw SQL. Current callers use trusted predicates. Document that contract on the public methods.
- **M2.2 — Ship. LATER** [spark_marts.py:90](/home/user/Downloads/Vertical/replay-engine/src/replay/spark_marts.py:90) A quake write failure can leave weather rows in stage. The job clears them on retry under the lock. Add a real Spark test that fails the second write and verifies one clean publish on retry.
- **M2.4 — Fix first. BLOCKING** [ci.yml:48](/home/user/Downloads/Vertical/replay-engine/.github/workflows/ci.yml:48) A clean checkout lacks `logs/` and `data/`. The workflow bypasses `make up`, so Docker creates the bind-mount directories as root and the configured Airflow UID cannot write logs. Create the directories as the runner before Compose starts.

Unit checks passed with exit 0 and 60 tests. GitHub Actions and Spark were not rerun.
