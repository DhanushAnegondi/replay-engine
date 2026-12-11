# Governance ledger

| Date | Milestone | Agent | Verdict | Violations | Evidence command |
|---|---|---|---|---|---|
| 2026-12-11 | M0.2 | data-architect (Opus, a1ba8ace) | ACCEPT (conditions) | 5/5 skills in trace (Skill L6-8; Read L79-80), but poteto-mode and principle-make-operations-idempotent were read at 22:37:24, after the first design (L51) and the DDL revision (L77). Sol and Neon dispatched (L55-56), results untraced, rulings in docs/review-m0.2.md. Revised design and lead-appended R16 (L86) not re-reviewed. Datestyle-hash claim unproven (L78 ran, no output kept). No verbatim handoff on file. | `uv run pytest tests/integration/test_schema.py -q` -> 2 passed, exit 0 |
| 2026-12-11 | M0.3 | data-engineer (Sonnet, 3ad641ca) | SEND-BACK | Required reviewer `code-reviewer` (Sol) never ran: no delegate_task for it among the 8 in trace. JDBC jar path not verified by the agent (L-002, lead L69-71). `sleep 1` poll at L40. 3/3 skills invoked (L14-16), ponytail-review L61. No verbatim handoff on file. | `docker compose ps` -> 4 services Up (healthy), exit 0 |
