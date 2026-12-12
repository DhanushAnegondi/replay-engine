# Governance ledger

| Date | Milestone | Agent | Verdict | Violations | Evidence command |
|---|---|---|---|---|---|
| 2026-12-11 | M0.2 | data-architect (Opus, a1ba8ace) | ACCEPT (conditions) | 5/5 skills in trace (Skill L6-8; Read L79-80), but poteto-mode and principle-make-operations-idempotent were read at 22:37:24, after the first design (L51) and the DDL revision (L77). Sol and Neon dispatched (L55-56), results untraced, rulings in docs/review-m0.2.md. Revised design and lead-appended R16 (L86) not re-reviewed. Datestyle-hash claim unproven (L78 ran, no output kept). No verbatim handoff on file. | `uv run pytest tests/integration/test_schema.py -q` -> 2 passed, exit 0 |
| 2026-12-11 | M0.3 | data-engineer (Sonnet, 3ad641ca) | SEND-BACK | Required reviewer `code-reviewer` (Sol) never ran: no delegate_task for it among the 8 in trace. JDBC jar path not verified by the agent (L-002, lead L69-71). `sleep 1` poll at L40. 3/3 skills invoked (L14-16), ponytail-review L61. No verbatim handoff on file. | `docker compose ps` -> 4 services Up (healthy), exit 0 |
| 2026-12-12 | M1.1 (1.1a + 1.1b) | etl-developer (Sonnet 4d07a41e; Opus dbcdc8ee) | SEND-BACK | Reviewer `code-reviewer` never ran: no delegate_task/Agent for it after L156 (M0.3). 1.1a loaded `tdd` by `cat ... | head -60` (L102), not the Read tool and not the whole file; 1.1b read it properly (L227). 1.1b ran on Opus, PLAN says Sonnet (lead deviation, unrecorded until now). R17 edits (L323-346) came after the only ponytail-review (L292). RED L275 before GREEN L288; skills before first write (L182, L271). Lead reran 119 passed. Fix (lead): dispatch code-reviewer on 23d90c2, 0868f14, 464e3c1. | `uv run pytest tests/unit -q` -> 60 passed, exit 0 |
| 2026-12-12 | M1.2 | python-agent (Sonnet, 784e0fa2) | SEND-BACK | Reviewer `code-reviewer` never ran. 3/3 skills at L107-109 before writes. RED was staged by moving a finished core.py aside (L180 restores /tmp/claude-1000/core.py.bak), so implementation existed before the tests failed; its write is not in the trace. Mutation L184. No "Lead verify" line; lead full-suite rerun at L203-215. Fix (lead): dispatch code-reviewer on ec9e01c. | same |
| 2026-12-12 | M1.3 | data-quality-checker (Sonnet, ae1b2621) | SEND-BACK | Reviewer `data-reviewer` never ran. 2/2 skills L114-115 before first write L164. No RED test run in trace: the claimed ModuleNotFoundError is an import probe (L146) before the tests existed; first pytest (L179) is GREEN. Mutations L183-187. Fix (lead): dispatch data-reviewer on 33c4498. | same |
| 2026-12-12 | M1.4 | db-developer (Sonnet, ff9757b3) | SEND-BACK | Reviewer `data-reviewer` never ran. Otherwise clean: 2/2 skills L90-91 before L123, RED L131, GREEN L140, mutations L147-153, ponytail-review L154. Fix (lead): dispatch data-reviewer on 3ce56e3. | same |
| 2026-12-12 | M2.1 | data-engineer (Opus, 3d4f8c74) | SEND-BACK | Reviewer `data-reviewer` (Neon) never ran. 3/3 skills (L300-301, Read L311) before first write L349; RED L350, mutation L352. No "Lead verify" line and the lead never reran tests/dags (L347 ignores it). Fix (lead): dispatch data-reviewer on 12749af and rerun tests/dags once. | same |
| 2026-12-12 | M2.2 | etl-developer (Sonnet, b29c8100) | SEND-BACK | Reviewer `code-reviewer` never ran. Test-first broken: spark_marts.py written at L243, test at L247, no RED anywhere (handoff claims none either). 2/2 skills L229-231; mutation L277; lead reran make test-spark (L283). Fix (lead): dispatch code-reviewer on aa61096; etl-developer shows one failing-test run (mutation output counts) in the handoff. | same |
| 2026-12-12 | M2.4 | cicd-engineer (Sonnet, 1e5bde9e) | SEND-BACK | Reviewer `code-reviewer` never ran. "actionlint exit 0" unproven: no actionlint call visible in trace (inputs cut at 240 chars) and the binary is absent (`actionlint` -> exit 127). PLAN result 6 (CI runs on GitHub) unmet: repo 404, no origin/main (blocked on user). Agent handed over 3 unformatted files. Fix (cicd-engineer): quote the actionlint command and output; (lead) dispatch code-reviewer on 0969256; (user) create repo so one real run exists. | `actionlint .github/workflows/ci.yml` -> exit 127 |
| 2026-12-12 | M2.3 fold (deviation) | lead | NOT ACCEPTED as ruled | No `pipeline-tester` run; `pipeline-testing`, `software-testing`, `principle-test-behavior-not-implementation` never loaded; no ponytail-review on tests. Four of five PLAN-4 drills exist as tests in tests/integration/test_jobs.py (rerun x3 L82, audit failure L96, revision L185, empty quake day L254). "Killed backfill resumes only unfinished days" is not an automated test anywhere (grep kill/resume in tests: 0 hits); M3.1 drill is a one-off manual script. Empty source day is tested for quakes only. Fix (pipeline-tester): add the killed-backfill test and an empty weather day test with the listed skills, ponytail-review on tests. | `grep -rn "kill\|resume" tests` -> no output |
| 2026-12-12 | M3.1 (Fable gate) | pipeline-maintainer (Opus, ce5c2515) | ACCEPT (conditions) | Reran snapshot.sql and checks.sql, exit 0: all 06-final.md numbers match (21,840 / 6,328 / 910 / 91; four snapshot hashes; mismatch 0; passes 5-6 and 2-3; run_log 466/183/3; 91 days published). Skills L407-408 via Skill; principle-prove-it-works via `sed` (L414), not the Read tool, before first write L427. ponytail-review skip upheld: diff 9f33983..e08a687 is docs/evidence + runbook only. Proven: identical hashes over 3 weather reruns + replay, hash sensitivity (0.1 mutation). Bounded: (1) "zero API calls" is inferred from land skipped 91/91 and no new raw rows, not measured on the network, and reruns also read the existing raw file (land refetch=False), so replay and rerun exercise the same load path; (2) replay ran for weather+marts only, into a populated core, never from an empty one; (3) hash = sha256 of canonical business-column text, not table bytes; (4) quake rerun_hash_mismatch compares only same-digest passes (disclosed); (5) crash: drill A had no load in flight, recovery was Airflow auto-resume, `--reprocess failed` was first refused (exit 3) then found nothing; drill B covers marts only, one run. Conditions: M4.2 wording must carry these bounds; crash drill becomes a test under M2.3. | `psql ... -f - < docs/evidence/M3.1/checks.sql` -> exit 0, numbers equal |
| 2026-12-12 | Gate M1-M3 | lead | ESCALATE | Same violation as the M0.3 send-back, repeated on seven milestones: the PLAN reviewer was never dispatched (trace has review delegations only at L55, L56, L156). Self-run ponytail-review is not the PLAN reviewer. | trace.jsonl delegate_task list |

## Lead response to gate M1-M3 (2026-12-12)
- Accepted: PLAN reviewers were skipped on M1.1-M2.4 (repeat of M0.3). Dispatched batched: code-reviewer (Sol) on
  23d90c2, 0868f14, 464e3c1, ec9e01c, aa61096, 0969256; data-reviewer (Neon) on 33c4498, 3ce56e3, 12749af.
- Retroactive RED (M1.2, M1.3, M2.2): waived, logged as deviation. Staging RED after the code exists proves nothing; each
  suite already has a mutation that failed it (handoffs M1.md, M2.md). Rule going forward: RED run in the trace before code.
- M1.1b on Opus instead of Sonnet: lead's call for the critical WAP core; deviation.
- M2.1 lead verify, done 2026-12-12: tests/dags in container 9 passed exit 0.
- M2.4 lead verify, done 2026-12-12: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest -color` exit 0,
  no output. GitHub run waits on the user creating the repo.
- M2.3 fold rejected: pipeline-tester dispatched for crash-resume and empty-weather-day tests (tests/integration/test_drills.py).
- M3.1 conditions accepted: README states "byte-identical" = equal sha256 over business-column text; replay "zero API calls"
  = inferred from land skipped 91/91 and no new raw files; crash recovery = Airflow auto-resume + one manual mart drill.

## Code review M1.1/M1.2/M2.2/M2.4 (code-reviewer, Sol, 2026-12-12) - lead rulings
- raw.py:32 shared temp path: FIXED b6ffcb0 (mkstemp per landing).
- jobs.py:129 null weather file never refetched: ACCEPTED as R18, etl-developer (Opus) dispatched.
- jobs.py:325 quake volume monitor error after publish fails the task: DOWNGRADED to LATER. The Airflow retry republishes
  identically (newer-wins MERGE is idempotent), so no data harm; a spurious failed try only. Known issue in README.
- obskit core.py:74 webhook URL (token) in logs: FIXED b6ffcb0, RED 2 failed -> GREEN, tests assert token absent.
- ci.yml:48 bind-mount dirs created as root: FIXED b6ffcb0 (`make up` creates logs/ data/ first); actionlint exit 0.
- LATER, not scheduled: lock test does not prove stage+audit are locked; obskit `where` is trusted SQL; Spark partial-write retry test.
- Verdicts: M1.2, M2.4 ship after b6ffcb0; M2.2 ship; M1.1 ship after R18.

## Data review M1.3/M1.4/M2.1 (data-reviewer, Neon, 2026-12-12) - lead rulings
- M1.3 reconcile checks compare only counts/sums: ACCEPTED. Symmetric-difference reconciliation vs SQL recomputed from
  core; completeness from 24 x city count; empty checks folder raises. data-quality-checker (Sonnet, worktree).
- M1.3 `-- why:` comments in SQL checks: OVERRULED. They state the rule's intent, not the code (CLAUDE.md bans restating).
- M1.4: SHIP. LATER: migrate.apply without an advisory lock (compose runs one migrate service; acceptable), stage daily
  indexes, unlock masking errors on a dropped connection.
- M2.1 planner runs marts without the other upstream: ACCEPTED, upstream gate in backfill.py (fail fast, names days).
- M2.1 day_states counts non-backfill runs; AlreadyRunningBackfill exits 3; `--reprocess failed` leaves marts stale:
  ACCEPTED. Filter run_type backfill, wait for the active backfill, downstream steps always reprocess completed.
- M2.1 default --max-active-runs 4 overrides marts' 2: ACCEPTED, default 2. data-engineer (Opus, worktree).
- LATER: unpause starts the live schedule (documented L-008); exit 3 on a transient scheduler restart while polling.

## Design review M4.1 figures (design-reviewer, Neon, 2026-12-12) - lead rulings
- FAIL 4 FIX / 2 PASS. All fixes ACCEPTED, diagram-maker (Sonnet) dispatched; filenames kept for the README.
- Honesty fixes (priority): fig-5 implied quake had rerun x3 + replay (it had rerun x1, no replay); stack: dq path,
  Spark reads core, CI pytest uses its own postgres service; fig-4 source line + post-9cb774d upstream gate.
- Style fixes: stack text >= 13 px, fig-1 black arrows (style spec), check chips >= 17 px, fig-4 bar moire, purple pill
  2px black border, red dashed #7a1f1f, sentence-case captions.

## README fact-check M4.2 (2026-12-12) - lead rulings
- fact-checker (Neon): FIX, 11 findings. Claude workflow wf_e7e0c844-04e (6 finders, 2 skeptics each, 105 agents):
  49 findings, 32 confirmed by both skeptics, 7 split, 10 refuted -> 26 deduplicated fixes, 5 dropped with reasons.
- Applied: all 26 workflow fixes (exact-match, 0 misses) + Neon-only: fig-5 alt text per table, Open-Meteo pricing
  citation, CI suites line, M4.1 commit list. CI gap fixed in code, not prose: a149df3 adds `make test-dags` to CI.
- design.md lacked R17 (README had to call it stale): R17 paragraph added to design.md.
- Edited hunks re-verified by workflow wf_d7acbc48-cf3 (reproduce + refute per hunk) before commit.
- Re-verify wf_d7acbc48-cf3 (55 agents): 15 residual errors in the new text, all applied (exact-match); mart timing now cites committed evidence 08-mart-task-durations.md. Lead final: links 0 missing; unit 78, integration 82, dags 11, spark 3; ruff, actionlint clean.

## Final gate (governor, Fable, 2026-12-12, run_id 2026-12-12-final-gate, at e2228c1)
Verdict: **ACCEPT WITH CONDITIONS**. Skills: verification-gate, agent-contract via Skill (trace L2119-2120).

| Date | Milestone | Agent | Verdict | Violations | Evidence command |
|---|---|---|---|---|---|
| 2026-12-12 | Final gate | governor | ACCEPT WITH CONDITIONS | PLAN 6 not met (no GitHub run, user action); PLAN 4 partly (killed-backfill test is job level, Airflow `--reprocess failed` selection untested); reviewer reports from Sol/Neon filed as lead rulings only, not verbatim; M4.2 ran three verify rounds against PLAN's "one verify round per milestone". | `psql ... -f - < docs/evidence/M3.1/checks.sql` exit 0; unit 78, integration 82, dags 11, spark 3 passed; ruff + actionlint exit 0 |

PLAN expected results (each rerun by the governor at this revision):
1. MET. `docker compose ps`: postgres:17.12 + 3 Airflow 3.4.1 services healthy (plus one-shot init and migrate); container reports pyspark 4.3.0, airflow 3.4.1; LocalExecutor (docker-compose.yml:5). Not re-proven: a cold `docker compose up` from nothing.
2. MET. Airflow `dag_run`: 91 backfill runs in state success for each of the three DAGs.
3. MET, bounded. checks.sql: mismatch 0, 91/91 days one hash in all four tables, weather passes 5-11, quake 2-3; snapshot.sql: 21,840 / 6,328 / 910 / 91 and the four hashes equal 03-rerun.md:26-28 and README:63. Bounds stand as ruled at M3.1 (hash of business-column text; replay "zero API calls" inferred; replay into a populated core, weather + marts only; oracle is a sample of 6/910 city-days and 3/91 quake days, oracle.md:4-7,46). README:18-33 carries all of them.
4. PARTLY. Five drills are tests and pass (test_jobs.py:82, :96, :240, :309; test_drills.py:108, :139, :173). "Killed backfill resumes only unfinished days" is proven at job level only; the test picks the unfinished day itself, Airflow's own selection has no automated test (README:235 says so).
5. MET. All three DAGs set `task_failure_alert` (dags/*.py:20-21); jobs.py:11-12, :228, :335 use dqkit and obskit; DQ_CHECKS_PATH from env (config.py:25); ops.alert holds 16 rows; webhook optional (obskit/core.py:85).
6. NOT MET. No origin/main, the repo does not exist. Local stand-in only: actionlint exit 0, and the four suites the workflow runs pass locally. This cannot be closed by any agent; it stays NOT MET until one green run on GitHub. README:34, :207 state it plainly.
7. MET. README has the stack diagram, five figures, evidence links, demo transcript, whiteboard page and two screenshots. Stale after this gate: README:454 says the final gate is pending.

Send-backs from gate M1-M3: all closed. Reviewer dispatches in trace L527 (Sol code review), L528 (Neon data review), L529 (pipeline-tester, skills L530-533); M0.3 review at L156. Fixes b6ffcb0, 0f37108, b3bce38, b5074ec, 9cb774d are in main and the suites pass on them. RED waivers for M1.2, M1.3, M2.2 stay recorded deviations, disclosed at README:264. Weakness: Sol and Neon ran outside the trace, so "the reviewer ran" rests on the dispatch row plus the lead's rulings; no verbatim reviewer report is filed (agent-contract rule 16).

M3.2 / M4: oracle dispatched L476, oracle.py imports stdlib only, PASS. M4.1: stack-diagram + diagram-design loaded L314-315 and again for the fixes L721-722 (fig-5: diagram-design only, L484); design-reviewer Neon L675; fixes 63217ab. M4.2: results-capture, whiteboard, verification-gate L678-680; technical-writing, show-me-your-work by Read L691-692; fact-checker Neon L787; workflows L788 and L1619.

Non-goals: no Iceberg, dbt, Kafka, K8s, Terraform, Celery, GE or Soda in code, compose or dependencies (grep empty). Over-engineering: none in code (about 4,000 lines with tests). Process: 160 workflow agents on one README broke "one verify round per milestone"; do not repeat. README could lose the "How it was built" audit narrative and shorten the postmortem; optional.

README spot-check, 8 of 8 match: snapshot hash d747c0ff... and 21,840 rows; 6,328 events at 40-176 a day; raw.landed_file 186; demo passes 11/10/10 with one hash; 482 mart task instances, 2 failed, mean 19.7 s, 10.4-24.8 s; 93 runs per DAG (91 backfill + 2 scheduled); 174 tests (78+82+11+3); module line counts and 8 dq files, 002 migration 5 lines. Note: "466 published rows" is true of 06-final.md; the live count is now 481 after the smoke and the demo.

Open items: (user) create the GitHub repo so the lead can push and one CI run exists; (lead) after the push record the run URL and flip README:34, :207, :454; (lead) file the Sol and Neon reports verbatim, or mark them unavailable; (lead, later) a test for Airflow `--reprocess failed` selection, and the quake volume monitor raising after publish.

## Lead response to the final gate (2026-12-12)
- Sol and Neon reports: filed verbatim in ledger/reviews/ (8 files, copied from the session transcript).
- Quake volume monitor raising after publish: FIXED e88c144 (logged, not raised), RED OperationalError -> GREEN;
  known-issue row removed from the README, failure-mode row added with the test.
- README final-gate line updated; test counts regenerated from a real run at e88c144 (unit 78, integration 83, dags 11,
  spark 3 = 175; make check passed), docs/demo/test-output.md replaced.
- Still open: user creates the GitHub repo -> lead pushes, records the CI run URL, updates README lines on CI (result 6);
  automated test of Airflow's own `--reprocess failed` selection (result 4 stays PARTLY).
- Noted: the 160 workflow agents on the README exceeded PLAN's "one verify round per milestone"; it was the user-enabled
  ultracode mode. Logged, not repeated without it.

## M5 API hardening: lead rulings (2026-12-12)

Trigger: user review ("good API practice, do not avoid data, keep raw, backfill from stored data, the API returns
different data each run, break the code"). Audit workflow wf_0cccafa8-b4f: 30 findings, 23 survived 2 skeptics,
plan in docs/evidence/M5/00-audit-plan.md.

- R19 (reverses design "cast failures counted as rejected"): any quake feature that fails parsing fails the day
  through the existing failure path (run_failed alert, failed run_log row, core held). The rejected id is logged.
  Reason: the user's rule "we should not avoid data"; live cost is nil (0 rejects in 185 published quake runs).
- R20 (reverses "USGS deletions not applied", if the live check confirms the API shape): fetch with
  includedeleted=true; a deleted event arrives as a newer revision with status "deleted", newer-wins MERGE applies
  it, marts and checks count only non-deleted events. If the live check shows deleted events do not carry a
  newer `updated`, fall back to docs only and say so.
- R21: raw keeps the exact API bytes. No canonicalisation. Determinism is proven on core rows and partition
  hashes (Open-Meteo differs per call only in generationtime_ms, shown live; USGS bodies were byte-identical across two calls 3 s apart, D3a, so metadata.generated differing is not shown for USGS).
- R22: a replay run lands from disk only (adopt) and fails if a raw file is missing; it never fetches.
- Accepted as planned: T1 body check before land, T4 adopt integrity error, T5 inclusive-endtime filter,
  T6 envelope determinism tests. Dropped with reasons in the plan table.

## M5 governor gate (governor, Fable, 2026-12-12, run_id 2026-12-12-M5, at 9a68bc7)

Verdict: ACCEPT WITH CONDITIONS. ESCALATE on L-019 (second occurrence).

Re-run by the governor at 9a68bc7, clean tree:
- `uv run pytest tests/unit -q`: 90 passed, exit 0 (the gate brief said 84; 84 + 6 from T9, README says 90).
- `make -s test-int` (scratch database `warehouse_test_<pid>`): 99 passed, exit 0.
- `uv run ruff check .` clean; `ruff format --check`: 77 files already formatted.
- Warehouse, read-only transaction, 3 README numbers: `core.quake_event` Q1 = 6366 rows, 6328 live + 38 deleted,
  91 days (README 159, 252); `core.weather_hourly` Q1 = 21840 rows, 91 days (README 68, 230); `raw.landed_file` =
  280, usgs 184 + open_meteo 96 (README 88, 255). All three match. All 3 DAGs paused.
- Not re-run by the governor: dags 11, spark 5 (lead-verified only), and no drill was repeated.

Objective (STATE.md "M5 API hardening"), by expected result:
1. Audit verified by 2 skeptics: met (audit.json 30 findings, 23 survived; trace 2204-2572).
2. Fixes test-first: met for T1, T2, T3, T5, T8, T9 (saved RED with assertion failures, GREEN, mutation killed).
   T4 RED is prose in T4.md with no saved output. T6 has no RED by nature (tests of existing behaviour) and a
   sensitivity check in its place, one surviving mutant explained. Acceptable.
3. Drills: met. D1 real network cut, 12 of 12 hashes equal, missing raw file fails closed; D2/D5 fault injection;
   D7b refetch: 91 files all differ in bytes, 6328 shared features property-identical, gone_ids 0, weather and mart
   hashes equal. `core.quake_event` hash moved only by the 38 tombstones (R20), stated in the README.
4. README and design from evidence: met; 3 fact-checkers ran and 9a68bc7 fixed their findings.
5. Governor gate on Fable: this entry.
User request: validate-before-land, fail on any reject, raw bytes kept, replay never fetches, per-call byte
differences proven harmless, canonicalisation and lookback dropped as over-engineering. Met.

Violations (trace.jsonl line ranges):
- V1, L-019 repeated, ESCALATE. 7 code-reviewer runs (2600-2771) loaded 0 skills (frontmatter: agent-contract,
  ponytail-review). pipeline-tester T6 (2695-2707) loaded 0 of pipeline-testing, official-docs-only. 4 of 6
  pipeline-maintainer runs (2779, 2803, 2876, 2910, 2962 ranges; only 2830 and 3075 loaded any) loaded 0 and none
  loaded pipeline-operations. python-agent T4 skipped python-standards; etl-developer T1 skipped
  pipeline-design-patterns; data-quality-checker T2 skipped data-quality. No M5 agent loaded agent-contract.
- V2, reviewer verdicts not in the ledger (L-011, agent-contract rule 16). The T1-T8 code-reviewer runs exist in the
  trace but no verdict is persisted: `ledger/reviews/` has no M5 file. T9 (71d4f5a, `scripts/backfill.py`) has no
  reviewer run at all: the only trace rows naming it are the builder (3063) and the lead (3040).
- V3, no `ponytail-review` Skill call anywhere after line 2203 (agent-contract rule 13; builders and reviewers).
- V4, PLAN.md has no M5 row (owner, skills, model, reviewer); the audit plan's "Agent/Skills" lines stood in for it.
  No `ledger/handoffs/M5.md`; STATE.md M5 not closed; `ledger/agent-runs.md` has no M5 section (tracer did not run).
- V5, L-012/L-017 repeated by the lead: every build, review and drill agent from 2579 to 3033 printed no
  TRACE_CONTEXT. Already recorded in d8553c0 and fixed from 3041 on. L-020 (mutation on an uncommitted fix, T1, T3,
  T4, T5) recorded and obeyed by T9. No further action beyond the record.
- V6, governor self-report: this run had no Skill tool; verification-gate and agent-contract arrived as preloaded
  skill text, so the trace shows 0 Skill calls for this session too.

Conditions (lead owns; none blocks the code on main):
- C1: an independent code-reviewer (Sol, Astra or Fable) reviews 71d4f5a, and the T1-T8 reviewer verdicts are
  written verbatim to `ledger/reviews/m5-code.md`. Until then M5 code review is unproven, not passed.
- C2: add the M5 rows to PLAN.md, write `ledger/handoffs/M5.md`, close M5 in STATE.md, run the tracer for
  lines 2203 onward.
- C3: for L-019, the lead changes the brief so the skill list is named in each brief and the handoff lists skills
  loaded; a third occurrence is SEND-BACK.
- C4: save T4's RED output next to T4.md or mark it "not saved" there.

Evidence command: `uv run pytest tests/unit -q` -> 90 passed; `make -s test-int` -> 99 passed.

## R23 (lead, 2026-12-12, after the M5 ponytail-review, finding F1)
A quake body with any feature that fails parsing is refused at land (nothing lands; the Airflow retry or a later
refetch fetches again), because R19 plus append-only raw otherwise sticks the day forever: a refetched good body lands
beside the bad one and stage still reads both (reproduced by the reviewer and the fixer on a scratch DB). The R19 guard
in QuakeJob.stage stays for files already on disk. Cost, accepted: a fresh bad body fails the `land` task with the
Airflow task_failed alert and the rejected id in the task log, and leaves no `failed` run_log row. Option (b), keep
landing and drill a manual delete, was rejected: it keeps a known stuck-day path for a manual step.

## M5 conditions check (governor, Fable, 2026-12-12, run_id 2026-12-12-M5, at 7760a4e)

Verdict: C1, C2, C4 CLOSED. C3 OPEN (L-019 third occurrence, on the T10 run). R23/T10 code accepted on evidence.

Re-run by the governor at 7760a4e, clean tree: `uv run pytest tests/unit -q` -> 90 passed, exit 0;
`make test-dags` -> 15 passed, exit 0. Not re-run: integration (handoff says 100), spark 5, T10 mutation, any drill.
Skills: no Skill tool in this run; verification-gate and agent-contract arrived as preloaded skill text (as V6).

- C1 closed: `ledger/reviews/m5-code.md` holds T1-T6, T8 verdicts (91e15a0) and the ponytail-review code/tests/
  recheck verdicts (c12f8d0). T9 71d4f5a reviewed by the Fable code pass (trace 3305-3312, ponytail-review and
  verification-gate loaded): no finding, `--help` and exit-2 smoke.
- C2 closed: PLAN.md rows M5.0-M5.5 (lines 52-57), `ledger/handoffs/M5.md`, STATE.md "M5 CLOSED", agent-runs.md
  "M5 API hardening (tracer close)" for trace 2203-3267 (309c6de). Residual: trace 3268-3511 (ponytail-review,
  T10, demo, fig-6) is not in the run table; handoffs/M5.md is a 32-line summary, not the agent-contract labels.
- C4 closed: docs/evidence/M5/tdd/T4.md marks the RED output "NOT SAVED".
- C3 open: the brief template now has a `Skills:` line and the L-019 rule (309c6de), but the first runs after it
  repeated the miss. T10 code-reviewer a8ac67a0 (trace 3384-3392) made 1 Skill call, verification-gate, and 0 of its
  2 frontmatter skills (agent-contract, ponytail-review); its persisted verdict lists no skills loaded. T10 builder
  a26ffffd (3366-3382) loaded ponytail, pipeline-testing, python-standards; not pipeline-design-patterns (PLAN M5.1)
  and no ponytail-review on its own diff (agent-contract rule 13). Per C3 this is SEND-BACK for the T10 review only.
- R23/T10: ruling recorded with its cost and the rejected option. 308bf2f is 6 lines in jobs.py (`_refuse_rejects`),
  R19 stage guard kept; RED saved (`DID NOT RAISE ValueError`, test_jobs.py:227), mutation after commit killed
  (1 failed, 27 passed), L-020 obeyed. 19adb95 trigger_rule removal has RED 2 failed and GREEN 15, reproduced here.
  4439b03 updates design and runbook. Reviewer PASS on Fable with reruns; its README:71/:98 note is fixed
  (README 91, 99 after 19854aa/463647a). Unproven: that the 5-bullet T10 entry is the reviewer's verbatim return.

One change to close C3: a code-reviewer (not the builder) re-reviews 308bf2f + 19adb95 with ponytail-review and
agent-contract loaded by Skill call, and the verdict with its skills-loaded line is appended to m5-code.md.

Evidence command: `uv run pytest tests/unit -q` -> 90 passed; `make test-dags` -> 15 passed.

## Lead response to the M5 conditions check (2026-12-12)
- C3: T10 re-reviewed by a code-reviewer (Fable) with all three skills present: verification-gate by Skill call,
  agent-contract and ponytail-review preloaded as command blocks that the Skill tool will not load twice. PASS,
  mutation killed (ledger/reviews/m5-code.md). Ruling: a skill injected as a loaded command block counts as loaded
  when the handoff names it; L-019 is amended to say so, because the harness, not the agent, decides that path.
- R23 wording: the ValueError carries the reject count; the feature id is in parse.py's warning (None when the
  feature has no id). "rejected id in the task log" above means that warning line.
- Fact-check of the post-9a68bc7 docs (11 errors) fixed in 011b163: links 195/0 missing, test anchors 16/0 bad,
  number-trace 132 rows/0 failures at b702817.

## PLAN result 6 closed (lead, 2026-12-12)
Repository created and main pushed at f1ffa83. First GitHub Actions run 48937291234
(https://github.com/DhanushAnegondi/replay-engine/actions/runs/48937291234): both jobs success; log lines
"All checks passed!", "79 files already formatted", "190 passed" (unit + integration), "5 passed" (spark), "15 passed"
(dags). Final-gate condition "one green CI run on GitHub" is met. Remaining condition: an automated test of Airflow's
own --reprocess failed selection (result 4 PARTLY).

## PLAN result 4 (pipeline-maintainer, 2026-12-12, run 2026-12-12-M6)
Result 4 ("failure drills are automated tests") is MET. The open condition from the final gate, an automated test of
Airflow's own `--reprocess failed` selection, is closed by T1, commit 07c9c13:
`tests/dags/test_reprocess_selection.py`, 3 cases (none, failed, completed) on the real metadata DB through Airflow's
private `_do_dry_run`. Expected sets were derived by hand from the official rule: none {8}, failed {2,4,5,8},
completed {1,2,3,4,5,8}. RED was a mutation (state ignored): 2 failed, 16 passed; GREEN 18 passed
(docs/evidence/M6/tdd/T1.md; evidence commit 87de437).
- Counts on main at 4b176a1, from my own run: unit 94, integration 100, dags 26, spark 5 = 225, all exit 0
  (docs/demo/test-output.md regenerated). The 26 dags tests are 15 old, 3 from T1 and 8 from T3 (f8b8f59).
- Drill D (docs/evidence/M6/drill-reprocess-failed.md, 2026-12-12 06:31 to 06:32Z, weather_hourly 2024-02-21..23,
  `--replay`): one of 3 success runs was marked failed; the dry-run listed only 2024-02-22; the script printed
  `3 success, 0 failed []`, exit 0; one new `published` run_log row (ds 2024-02-22); the other two days kept their
  start_date; the partition_hash diff was empty; `rerun_hash_mismatch` 0; all 3 DAGs paused at the end (T2, b76bbc7).
- Bounds: the test pins a private Airflow function, so an upgrade that renames it turns the test red on purpose. Drill D
  is one day, offline. The latest-run-per-date rule is from the Airflow source, not tested. Crash recovery remains
  partly manual (drills A and B).
- Reviewer for this docs unit: fact-checker (PLAN M6.5), not yet run.

## M6 governor gate (governor, 2026-12-12, run 2026-12-12-M6)
Goal (user): "fix the airflow part as well, use pstack skills". Audited at 18b7587: PLAN M6.1-M6.5, STATE "M6 Airflow
hardening", trace.jsonl 3814-4739, git log c99a7c2..HEAD (9 commits), docs/evidence/M6/.

Verdict: ACCEPT WITH CONDITIONS. ESCALATE on L-011 (lead, second occurrence). PLAN result 4 is MET.

Reruns by the governor at 18b7587, clean tree:
- `uv run pytest tests/unit -q`: 94 passed, exit 0.
- `make test-dags`: 26 passed, exit 0 (15 old, 3 from T1, 8 from T3), in the scheduler container on the real metadata DB.
- `airflow dags list -o json`: daily_marts, quake_events, weather_hourly all `is_paused` True.

Expected result against evidence:
- (1) MET. `tests/dags/test_reprocess_selection.py` (07c9c13), 3 cases, collected by `make test-dags` (Makefile:30,
  ci.yml:50). Seen failing: T1-red.txt, 2 failed 16 passed under a state-ignoring mutant. Bound: it has not run on
  GitHub at this head, because HEAD is ahead of origin/main (a4f041c).
- (2) MET. T2 b76bbc7: tests edited before the script (trace 4165, 4171, then 4175); RED 2 failed 21 passed; fix
  committed (4182) before the mutation (4186, 1 failed 22 passed), restored (4188), so L-020 held. T3 f8b8f59: RED 4
  failed 22 passed, GREEN 26, mutation shown in T3.md. Reviews: data-reviewer PASS on T1, T2, T3 (trace 4238, 4253, 4284).
- (3) MET on the record. drill-reprocess-failed.md, independent check PASS (governor a5c43866, trace 4507). The drill
  was not rerun here; the pause state was read live.
- (4) PARTLY. Docs and this gate are done. Push and green CI at this head are open.

Skills against the trace (Skill call, or Read of SKILL.md): M6.1 pipeline-tester (4138-4210), M6.2 data-engineer
(4139-4199), M6.3 etl-developer (4240-4268) and M6.5 pipeline-maintainer (4509-4646) loaded every listed skill.
Every M6 workflow agent read poteto-mode/worker.md and printed TRACE_CONTEXT.

Violations and conditions:
- V1, L-011 repeated, ESCALATE (lead). `ledger/reviews/` has no M6 file; the 4 PASS verdicts exist only as
  StructuredOutput rows (trace 4238, 4253, 4284, 4507). Change: the lead writes them verbatim to `ledger/reviews/m6-code.md`.
- V2, fact-checker returned FIX (trace 4714) and no re-check ran after 18b7587. The governor confirmed two fixes:
  `git merge-base --is-ancestor b76bbc7 HEAD` exit 0, and T2.md:3 cites b76bbc7. The line "fact-checker, not yet run"
  in the result 4 section above is stale. Change: persist the fact-checker verdict with V1 and rerun it on 18b7587.
- V3, M6.4 pipeline-maintainer (4296-4403) made no Skill call for `pipeline-operations`. It is a frontmatter preload
  (`.claude/agents/uni-de/pipeline-maintainer.md:8`), which counts under L-019 amended only when the handoff names it.
  The handoff is not in the ledger, so this is unproven, not a send-back.
- V4, T3 RED and GREEN are prose in T3.md with no saved raw output (T1 and T2 have .txt files). The fix and its tests
  share one commit, so the order is unproven from git.
- V5, models are unproven. PLAN says Sonnet, 00-audit-plan.md says claude-opus-5-5-high-fast, and trace rows carry
  no model field. Change: the tracer records the model per agent in agent-runs.md from the workflow transcript.
- Condition to close M6: push when the user asks, then one green GitHub run that shows 26 passed in the dags job.

Governor skills: poteto-mode worker.md and SKILL.md (Read), principle-prove-it-works SKILL.md (Read),
pipeline-operations SKILL.md (Read), verification-gate and agent-contract (injected command blocks).
principle-prove-it-works changed one choice: the two suites and the pause state were rerun at this head, not taken
from the handoffs.

## Lead response to the M6 governor gate (2026-12-12)
- V1: the four PASS verdicts, the drill check and the fact-check are now verbatim in ledger/reviews/m6-code.md.
- V2: fact-checker re-run on the final head follows (below, when recorded).
- V3: pipeline-operations arrived as an injected command block for the drill agent (L-019 amended); accepted.
- V4: T3's fix and tests share commit f8b8f59, so test-first order is not provable from git; T3.md's RED is the
  builder's summary. Recorded as a deviation, not re-run.
- V5: models. The workflow script set model "sonnet" on every builder and drill agent and "fable" on every reviewer,
  gate and drill check (wf_df411a9d-329 script). The plan's "claude-opus-5-5-high-fast" was pstack's default,
  overridden by the user's model policy (Sonnet builds, Fable gates). Trace rows carry no model field.
- Format: tests/dags/test_reprocess_selection.py was not ruff-formatted (CI would fail); formatted by the lead.
- The drill's "2 distinct hashes" on core.quake_event 2024-02-23 is the M5 D7b tombstone refetch (new input), noted
  in the drill file with the partition_hash rows.
- V2 closed: fact-checker re-run at 7c5f3d1 found 4 wording errors (unpause gating wording, exit 3 cause, drill
  count 51->60 and `1f`, list-runs filter) plus one stale exit-3 line; all fixed in d0ead44.
- Last condition closed: CI run 48942988410 on 7c5f3d1 (https://github.com/DhanushAnegondi/replay-engine/actions/runs/48942988410) green: ruff clean, 81 files formatted, unit+integration
  194 passed, spark 5 passed, dags 26 passed (the Airflow reprocess-selection test ran against CI's fresh metadata DB).
  PLAN result 4 MET. M6 closed.
