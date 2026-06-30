# MarketMind — Multi-Agent Investment Research Prototype

A working prototype of the system described in the brief: a LangGraph multi-agent
pipeline (news / fundamentals / technicals / compiler) behind a FastAPI backend,
streamed live into a Bloomberg-style terminal UI.

This prototype uses **mocked financial data** (see `backend/mock_data.py`) so it
runs with zero API keys. Swap those functions for real calls (NewsAPI, Alpha
Vantage, Polygon.io, SEC EDGAR, etc.) when you're ready to go live — the agent
graph and API layer don't need to change.

## Architecture

```
frontend/index.html  ──HTTP/WS──▶  backend/main.py (FastAPI)
                                          │
                                          ▼
                                  backend/agents.py (LangGraph)
                                   news → fundamentals → technical → compiler
                                          │
                                          ▼
                                  backend/mock_data.py
```

- **Agents** (`agents.py`): four LangGraph nodes sharing a typed state dict.
  Each node calls a `log_fn` callback after each step of work, which is how
  progress gets streamed to the UI in real time.
- **Backend** (`main.py`): `POST /api/research` kicks off a run in a background
  thread and returns a `run_id` immediately. `GET /api/research/{run_id}` polls
  status/report. `WS /ws/research/{run_id}` streams each agent's log lines as
  they happen (replays history if you reconnect mid-run).
- **Storage**: an in-memory dict (`RUNS`) stands in for MongoDB in this
  prototype. Each run record is already shaped like the document you'd persist
  — swap in `motor`/`pymongo` and write the same dict to a `runs` collection
  when you're ready.
- **Frontend** (`index.html`): a single-file terminal UI — ticker input, live
  agent activity log on the left, rendered Markdown brief on the right.

## Running it

### 1. Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 2. Frontend

Just open `frontend/index.html` directly in a browser (it talks to
`http://localhost:8000` / `ws://localhost:8000`). For best results serve it
over HTTP instead of `file://`, e.g.:

```bash
cd frontend
python3 -m http.server 5500
# then visit http://localhost:5500
```

### 3. Use it

Type a ticker (e.g. `NVDA`, `TSLA`, any symbol — it's mocked, so anything
works), hit **RUN**, and watch the agent log pane fill in live as the news,
fundamentals, and technical agents complete, followed by the compiled
Markdown brief on the right.

## Next steps toward production

1. **Real data**: replace each function in `mock_data.py` with real API calls.
   Keep the same return shapes and the agents need no changes.
2. **MongoDB**: persist `RUNS[run_id]` documents to Mongo on completion, and
   add a hybrid (vector + keyword) search index over `report_markdown` for
   "find similar past briefs" functionality.
3. **Parallel agents**: the three research agents currently run sequentially
   for simplicity. LangGraph supports true fan-out/fan-in — give each agent
   its own state key and add edges from a single entry node to all three in
   parallel, then converge on `compiler_agent`.
4. **Auth & rate limiting** for the API if exposed beyond local use.
5. **Multi-symbol panes**: the UI is built to support more panes — extend it
   to track several tickers side by side, like a real terminal's watchlist.
