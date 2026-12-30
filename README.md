# LangGraph multi-agent system with human-in-the-loop

## Run
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m unittest discover -s tests -t .
    python run_local.py          (then open http://localhost:8000)

## How it works
START -> supervisor -> math / research / action / help -> supervisor -> END

- State schema (`agents.py`): tasks, route, records, log.
- Supervisor: picks one agent per step, using fixed rules (no language model).
- Checkpointing: `SqliteSaver` stores state per thread_id in `checkpoints.db`.
- Approval: the action agent calls `interrupt()`; `Command(resume=...)` continues.

## Restart demo (viva)
1. Run `delete record 2`. It pauses.
2. Stop the server with Ctrl+C and start it again.
3. Reload the page. The approval is still waiting. Approve it.

## Limitations
- Email and deletion are simulated; records are sample data for each run.
- On Vercel the database is in `/tmp`, which is temporary, so a paused task can be
  lost. Persistent checkpointing is demonstrated locally.
- No login: anyone holding a thread_id can approve it.
