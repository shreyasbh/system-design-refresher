"""
Polling POC — Cricket Score Tracker

Two endpoints demonstrating short polling vs long polling:

/score/short  — Returns current score immediately, every time. 
                Client must call repeatedly to detect changes.
                Analogy: "What's the score?" "Same as before." "What's the score?" ...

/score/long   — Holds the connection open until the score changes (or timeout).
                Server only responds when there's new data.
                Analogy: "Tell me when the score changes." [waits] "It changed! Here it is."

Key thing to observe:
- Short poll: many requests, most returning unchanged data (wasted work)
- Long poll: fewer requests, each one carries actual new data
"""

import asyncio
import time
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

app = FastAPI()

# --- Shared state ---
# In a real system this would be in Redis or a DB.
# Here it's just an in-memory dict to keep the POC simple.
score_state = {
    "team_a": 0,
    "team_b": 0,
    "last_updated": time.time(),
    "version": 0,   # Increments every time score changes — clients use this to detect changes
}

# Background task — simulates score updates every 5 seconds
async def score_updater():
    while True:
        await asyncio.sleep(5)
        score_state["team_a"] += 4
        score_state["last_updated"] = time.time()
        score_state["version"] += 1
        print(f"[server] Score updated → version {score_state['version']}, team_a={score_state['team_a']}")

@app.on_event("startup")
async def startup():
    asyncio.create_task(score_updater())


# --- Short Poll endpoint ---
# Client calls this every N seconds regardless of whether score changed.
# Server responds immediately with current state every time.
# Problem: most responses carry the same data — wasted N/W + server compute.
@app.get("/score/short")
async def short_poll():
    return JSONResponse({
        "mode": "short-poll",
        "team_a": score_state["team_a"],
        "team_b": score_state["team_b"],
        "version": score_state["version"],
        "last_updated": score_state["last_updated"],
    })


# --- Long Poll endpoint ---
# Client sends its current known version.
# Server holds the connection open until version changes or timeout hits.
# Only responds when there is NEW data — no wasted responses.
#
# client_version: the last version the client saw
# timeout: max seconds to wait before giving up (client reconnects immediately after)
@app.get("/score/long")
async def long_poll(
    client_version: int = Query(default=0, description="Last score version client saw"),
    timeout: int = Query(default=30, description="Max seconds to hold connection")
):
    deadline = time.time() + timeout
    poll_interval = 0.5  # Check for updates every 500ms

    # Hold connection open until score changes or timeout
    while time.time() < deadline:
        if score_state["version"] > client_version:
            # Score changed — respond immediately with new data
            return JSONResponse({
                "mode": "long-poll",
                "changed": True,
                "team_a": score_state["team_a"],
                "team_b": score_state["team_b"],
                "version": score_state["version"],
                "last_updated": score_state["last_updated"],
            })
        await asyncio.sleep(poll_interval)

    # Timeout — no change during the wait window, tell client to reconnect
    return JSONResponse({
        "mode": "long-poll",
        "changed": False,
        "team_a": score_state["team_a"],
        "team_b": score_state["team_b"],
        "version": score_state["version"],
        "last_updated": score_state["last_updated"],
    })


@app.get("/health")
async def health():
    return {"status": "ok"}