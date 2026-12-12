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
- Background work: wait for the completion notification only. Do not `cat` or `python` task output files, do not poll with `until ...; do sleep` loops, do not use `Monitor` (not in workflow agents' tools), and do not wait on an id that is not running (L-013; M5: 8 polls or reads, 2 Monitor failures).
- Check command names your own test paths, e.g. `uv run pytest tests/unit/test_x.py`. A bare `pytest tests` collects `tests/spark` (L-014).
- Scratch and backup files go in the scratchpad path the harness prints in your system prompt. `/tmp/claude-1000/scratch` and `w.bak` files are not scratchpads (L-015, repeated at trace 494 and 642-648).
- Your milestone is not closed until the PLAN reviewer's verdict is in the ledger; say who reviews you in the handoff. Each code review verdict goes to `ledger/reviews/` too: M5 had 7 reviews and no verdict file (L-011).
- No spawn until PLAN.md has this task's row (owner, skills, model, reviewer, check); an audit or plan file is not the row (L-021).
- Start every Bash command with `cd <repo> &&`: each call begins in the default directory (L-022).
- Before StructuredOutput, check the root keys against the schema in your prompt; a root missing a required key is rejected (L-023).
- If another code-writing agent runs at the same time, or you run a mutation check on shared `src`, this brief runs with `isolation: worktree`. Do not kill processes you did not start (L-016; trace 529, 562, 589).
- Workflow scripts: put this brief's TRACE_CONTEXT line in every `agent()` prompt, and each agent prints it first. Grep the script for `TRACE_CONTEXT` before launch. M5 audit, build and drill runs launched 91 of 92 agents without it; the final run did 11 of 11 (L-017).
- External-provider briefs (antigravity, codex): ask for tool-call count and skills in the handoff; the trace writes no rows for them (L-018).
- Load every skill your agent definition lists in its frontmatter and your PLAN row, even when it is preloaded (L-019). Naming skills in the brief is not enough: the handoff lists each Skill call. With no Skill tool (governor, tracer), Read each SKILL.md and list the paths. M5: 7 reviewers named two skills and loaded 0; a third occurrence is SEND-BACK. A skill the harness already injected as a loaded command block counts; name it in the handoff (L-019 amended).
- Mutation checks: commit the fix first, then mutate, then restore with `git checkout -- <file>` (L-020).
