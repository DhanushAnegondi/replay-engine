# Where every skill and agent came from (installed 2026-12-11)

| What | Source | Version | How | Notes |
|---|---|---|---|---|
| core, de, design packs (skills, agents, rules) | github.com/DhanushAnegondi/Unishare_asc | b07240f | copied by `scripts/setup_agents.sh` | real files, not links |
| pstack (60 skills, 2 agents) | Unishare vendor snapshot of cursor/plugins/pstack | 0.15.51 | copied; `blast-radius` added as `pstack-blast-radius`, `docs/harness` added to fix adapter links | same version as upstream |
| ponytail (6 skills) | github.com/DietrichGebert/ponytail | 5.3.3 | `npx skills add --copy` | skills only: no plugin hooks, no ~/.config task board |
| stack-diagram | github.com/caru-ini/stack-diagram | main | `npx skills add --copy` | upstream replaced Unishare copy; kept Unishare `references/render-quality.md`. Never run `share.py submit` (public upload) |
| diagram-design | github.com/cathrynlavery/diagram-design | 2.6.232 | `npx skills add --copy` | no telemetry per PRIVACY.md |
| agent-browser skill + CLI | github.com/vercel-labs/agent-browser | 0.45.0 | skill via `npx skills`; CLI via `npm i -D` in tools/browser + Chrome for Testing | used for dataset research and UI screenshots |
| nvidia-ontology-* (3 skills) | github.com/NVIDIA/auto-ontology | main | `npx skills add --copy` | skills only. The server needs an NVIDIA API key and is not run (not on the critical path) |
| mattpocock engineering (7) | github.com/mattpocock/skills | main | `npx skills add --skill ...` | diagnosing-bugs, codebase-design, domain-modeling, research, retro, improve-codebase-architecture, grill-with-docs. Skipped tdd, prototype, code-review: names collide with pstack/design/built-in. Skipped tracker-posting skills |
| governor, tracer agents | this repo | - | written for this project | `.claude/agents/` |
| trace hook | this repo | - | `.claude/hooks/trace.py` via `.claude/settings.json` | logs every tool call and subagent start/stop to `ledger/trace.jsonl` |

Telemetry: every `npx skills` call ran with `DISABLE_TELEMETRY=1`.
