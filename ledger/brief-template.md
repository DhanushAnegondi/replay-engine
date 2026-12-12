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
- Scratch and backup files go in your scratchpad directory, never the `/tmp` root (L-015).
- Your milestone is not closed until the PLAN reviewer's verdict is in the ledger; say who reviews you in the handoff (L-011).
