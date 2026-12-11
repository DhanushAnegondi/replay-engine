#!/usr/bin/env bash
# Recreate the third-party skills and agents that .gitignore keeps out of the repo. Provenance: .claude/SOURCES.md
set -euo pipefail
cd "$(dirname "$0")/.."
UNISHARE=${UNISHARE:-../Unishare_asc}
[ -d "$UNISHARE" ] || git clone -q https://github.com/DhanushAnegondi/Unishare_asc "$UNISHARE"
mkdir -p .claude/skills
for pack in core de design vendor/pstack vendor/ponytail; do
  cp -r "$UNISHARE/$pack/skills/." .claude/skills/
  [ -d "$UNISHARE/$pack/agents" ] && mkdir -p ".claude/agents/uni-$(basename $pack)" \
    && cp -r "$UNISHARE/$pack/agents/." ".claude/agents/uni-$(basename $pack)/"
done
export DISABLE_TELEMETRY=1
for repo in caru-ini/stack-diagram cathrynlavery/diagram-design vercel-labs/agent-browser NVIDIA/auto-ontology DietrichGebert/ponytail; do
  npx -y skills add "$repo" --skill '*' -a claude-code --copy -y
done
npx -y skills add mattpocock/skills -a claude-code --copy -y --skill diagnosing-bugs --skill codebase-design \
  --skill domain-modeling --skill research --skill retro --skill improve-codebase-architecture --skill grill-with-docs
(cd tools/browser && npm ci && npx agent-browser install)
