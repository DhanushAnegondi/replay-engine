# M5 audit findings (workflow wf_0cccafa8-b4f, 5 lenses, 2 skeptics per finding)

## Survived

| lens | id | claimed | skeptic severities | title |
|---|---|---|---|---|
| api-practices | validate-before-land | medium | low, low | Response body is landed without any validation; bad 200 bodies stick to the day |
| nondeterminism-live | om-generationtime-bytes | medium | low, low | Open-Meteo bytes differ on every call (generationtime_ms), so every refetch lands a new raw file |
| nondeterminism-live | usgs-generated-bytes | medium | low, low | USGS metadata.generated makes byte-identical content hash differently once the upstream cache turns over |
| data-loss | quake-parse-reject-silent | high | medium, low | A quake feature that fails parsing is dropped, and the day still publishes with no alert |
| data-loss | no-lookback-recent-days-frozen-automatic | high | medium, low | Each quake day is pulled once, just after midnight, and never re-pulled; revisions and late events are lost |
| data-loss | usgs-deletions-never-applied | medium | low, low | A deleted USGS event stays in core.quake_event and the marts forever |
| data-loss | endtime-inclusive-boundary | low | low, low | USGS endtime is inclusive but the code treats [ds, ds+1) as exclusive |
| data-loss | usgs-20000-cap-is-loud-not-silent | low | none, none | The 20000 result cap fails the request, it does not truncate |
| data-loss | weather-null-days-stuck-no-auto-retry | medium | medium, low | Recent weather days fail audit on ERA5 lag nulls and have no scheduled refetch |
| data-loss | city-added-after-load | low | low, low | A city added to core.city breaks reruns and replays of already-loaded weather days loudly, but never back-fills them |
| data-loss | stage-not-inspectable | low | low, low | Counted rejects have no per-row evidence |
| break-it | bad-body-landed-before-validation | high | high, medium | A 200 with HTML, truncated JSON or a changed top-level shape is written to the raw store before any parse, and then poisons the day |
| break-it | all-features-rejected-publishes-empty-day | medium | medium, medium | Feature-level schema drift in the quake feed rejects every feature and still publishes an empty, 'successful' day |
| break-it | quake-endtime-is-inclusive | medium | low, low | fetch_quakes sends endtime=ds+1 but USGS endtime is inclusive, and the in_window audit is end-exclusive |
| break-it | raw-file-missing-or-corrupt-has-no-recovery-path | medium | low, low | Deleted raw file with a surviving landed_file row, and corrupt files seen by adopt(), are unhandled or untested |
| break-it | adopt-rebuild-reorders-weather-latest | low | low, low | After raw.landed_file is rebuilt by adopt(), weather 'latest file' is the highest sha8 name, not the real latest fetch |
| break-it | failure-handler-masks-on-dead-connection | low | low, low | Postgres restart mid-run: the except handler in PartitionJob.run writes to the dead connection, so the 'failed' run_log row and run_failed alert are lost |
| break-it | decoding-error-not-retried | low | low, low | httpx.DecodingError (bad Content-Encoding) is not retried, and a 429 storm costs 15 calls |
| replay-from-raw | replay-no-adopt | high | medium, medium | --replay cannot rebuild raw.landed_file from disk, so the wipe-and-replay case fails |
| replay-from-raw | empty-core-replay-not-evidenced | medium | low, medium | Replay from an emptied core/ops is documented but never run |
| replay-from-raw | raw-not-enforced-immutable | medium | low, low | Raw immutability is by convention only; no manifest, checksum list or permission guard |
| replay-from-raw | adopt-loses-order-r18 | low | low, low | Rebuilding raw.landed_file by adopt loses landed_at order and the original ledger |
| replay-from-raw | backfill-default-calls-api | low | low, low | Plain backfill of a fresh day calls the API; the runbook does not say how to avoid it |

## Refuted

| lens | id | title |
|---|---|---|
| api-practices | no-pacing-backfill | No client-side pacing; backfill concurrency rests only on max_active_runs |
| api-practices | no-client-reuse-no-count-check | New httpx.Client per call; no truncation check on USGS (both acceptable) |
| nondeterminism-live | no-canonical-envelope-gap | No envelope-stripping or canonicalisation layer exists between fetch and RawStore.land |
| nondeterminism-live | usgs-no-change-observed | No USGS revisions or deletions observed for 2024-01-15 (only a single sample, deletes remain unhandled) |
| data-loss | origin-time-move-leaves-event-in-old-day | A revision that moves origin time across midnight produces a transient audit hold or a stale old-day mart |
| replay-from-raw | no-strict-offline | No fail-closed offline mode; a missing raw file leads to a silent API fetch on rerun and backfill |
| replay-from-raw | zero-api-calls-unproven | Zero-API-calls claim is inferred, not measured |

Full findings with evidence, impact and skeptic reasons: audit.json in this folder.
