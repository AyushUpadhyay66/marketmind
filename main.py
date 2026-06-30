"""
MarketMind backend.

Run with:
    uvicorn main:app --reload --port 8000

In-memory store is used in place of MongoDB for this prototype.
Swap `RUNS` for a Mongo collection (motor / pymongo) when going to production —
the shape of each run record is already the document you'd store.
"""
import asyncio
import time
import uuid
from typing import Dict

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agents import RESEARCH_GRAPH
import data_provider

app = FastAPI(title="MarketMind API")

_live = data_provider.using_live_data()
print(f"[MarketMind] News/Fundamentals live: {_live['news_and_fundamentals']} | "
      f"Technicals live (yfinance): {_live['technicals']}")
if not _live["news_and_fundamentals"]:
    print("[MarketMind] Set ALPHAVANTAGE_API_KEY in backend/.env to enable live news & fundamentals.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# run_id -> {"status": ..., "symbol": ..., "logs": [...], "report": ..., "queue": asyncio.Queue}
RUNS: Dict[str, dict] = {}


class ResearchRequest(BaseModel):
    symbol: str


def run_pipeline_sync(run_id: str, symbol: str, loop: asyncio.AbstractEventLoop):
    """Runs the LangGraph pipeline in a worker thread, pushing log events
    onto the run's asyncio.Queue via the event loop."""
    queue: asyncio.Queue = RUNS[run_id]["queue"]

    def log_fn(agent: str, message: str):
        entry = {"agent": agent, "message": message, "ts": time.time()}
        RUNS[run_id]["logs"].append(entry)
        asyncio.run_coroutine_threadsafe(queue.put(entry), loop)
        time.sleep(0.6)  # simulate realistic agent latency for the demo UI

    try:
        result = RESEARCH_GRAPH.invoke({"symbol": symbol, "log_fn": log_fn})
        RUNS[run_id]["report"] = result.get("report_markdown", "")
        RUNS[run_id]["status"] = "done"
        RUNS[run_id]["data"] = {
            "news": result.get("news"),
            "fundamentals": result.get("fundamentals"),
            "technicals": result.get("technicals"),
            "prices": result.get("prices"),
        }
    except Exception as e:  # pragma: no cover
        RUNS[run_id]["status"] = "error"
        RUNS[run_id]["error"] = str(e)
    finally:
        asyncio.run_coroutine_threadsafe(queue.put({"agent": "system", "message": "__DONE__"}), loop)


@app.post("/api/research")
async def start_research(req: ResearchRequest):
    run_id = str(uuid.uuid4())
    RUNS[run_id] = {
        "status": "running",
        "symbol": req.symbol.upper(),
        "logs": [],
        "report": None,
        "queue": asyncio.Queue(),
    }
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, run_pipeline_sync, run_id, req.symbol.upper(), loop)
    return {"run_id": run_id, "symbol": req.symbol.upper()}


@app.get("/api/research/{run_id}")
async def get_research(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        return {"error": "run not found"}
    return {
        "status": run["status"],
        "symbol": run["symbol"],
        "logs": run["logs"],
        "report": run["report"],
        "data": run.get("data"),
    }


@app.websocket("/ws/research/{run_id}")
async def research_ws(websocket: WebSocket, run_id: str):
    await websocket.accept()
    run = RUNS.get(run_id)
    if not run:
        await websocket.send_json({"agent": "system", "message": "__NOT_FOUND__"})
        await websocket.close()
        return

    # replay any logs that already happened before the socket connected
    for entry in run["logs"]:
        await websocket.send_json(entry)
    if run["status"] in ("done", "error"):
        await websocket.send_json({"agent": "system", "message": "__DONE__"})
        await websocket.close()
        return

    queue: asyncio.Queue = run["queue"]
    try:
        while True:
            entry = await queue.get()
            await websocket.send_json(entry)
            if entry.get("message") == "__DONE__":
                break
    except WebSocketDisconnect:
        pass
    finally:
        await websocket.close()


@app.get("/")
async def health():
    return {"status": "ok", "service": "MarketMind"}


@app.get("/api/status")
async def status():
    return data_provider.using_live_data()
