# Brief template (max 12 lines; tracer appends rules learned from mistakes)
Goal: <one sentence>
Root: /home/user/Downloads/Vertical/replay-engine
Owns: <paths you may write>
Check: <command whose exit code proves done>
Context: PLAN.md row <id>; <path:line> quotes
Skills: <from PLAN.md, load each with the Skill tool first>
Return: agent-contract handoff, max 15 lines
Budget: 60 tool calls
TRACE_CONTEXT: run_id=<date-milestone>; parent_agent=lead

## Rules learned (from ledger/lessons.md)
- First Bash call prints `TRACE_CONTEXT agent=<agent-type> run_id=<run_id>` so the trace can name this session (L-012).
- Background work: wait for the completion notification only. Do not `cat` task output files to poll, and do not wait on an id that is not running (L-013).
- Check command names your own test paths, e.g. `uv run pytest tests/unit/test_x.py`. A bare `pytest tests` collects `tests/spark` (L-014).
- Scratch and backup files go in the scratchpad path the harness prints in your system prompt. `/tmp/claude-1000/scratch` and `w.bak` files are not scratchpads (L-015, repeated at trace 494 and 642-648).
- Your milestone is not closed until the PLAN reviewer's verdict is in the ledger; say who reviews you in the handoff (L-011).
- If another code-writing agent runs at the same time, or you run a mutation check on shared `src`, this brief runs with `isolation: worktree`. Do not kill processes you did not start (L-016; trace 529, 562, 589).
- Workflow scripts: put this brief's TRACE_CONTEXT line in every `agent()` prompt, and each agent prints it first. A workflow agent with no trace line cannot be counted (L-017).
- External-provider briefs (antigravity, codex): ask for tool-call count and skills in the handoff; the trace writes no rows for them (L-018).
- Load every skill your agent definition lists in its frontmatter and your PLAN row, even when it is preloaded (L-019).
- Mutation checks: commit the fix first, then mutate, then restore with `git checkout -- <file>` (L-020).
