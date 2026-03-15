"""
SSE POC — Cricket Score Tracker

Server-Sent Events: one persistent HTTP connection, server pushes updates whenever score changes.
Client connects once. Server pushes events as they happen. Connection stays open.

Compare with polling POC:
- Short poll: 30 requests, 60% waste
- Long poll:  14 requests, reconnects on every update
- SSE:         1 request,  no reconnects, server pushes directly

SSE wire format:
    data: {"team_a": 4, "version": 1}\n\n
    data: {"team_a": 8, "version": 2}\n\n

Two newlines = end of one event.
"""

import asyncio
import time
import json
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

score_state = {
    "team_a": 0,
    "team_b": 0,
    "last_updated": time.time(),
    "version": 0,
}

active_connections = 0


async def score_updater():
    while True:
        await asyncio.sleep(5)
        score_state["team_a"] += 4
        score_state["last_updated"] = time.time()
        score_state["version"] += 1
        print(f"[server] Score updated → version={score_state['version']} team_a={score_state['team_a']} | connections={active_connections}")


@app.on_event("startup")
async def startup():
    asyncio.create_task(score_updater())


async def score_event_generator(request: Request, last_version: int):
    global active_connections
    active_connections += 1
    print(f"[server] Client connected | total={active_connections}")

    try:
        # Send current state immediately on connect
        yield f"data: {json.dumps({**score_state, 'event': 'connected'})}\n\n"
        last_version = score_state["version"]

        while True:
            if await request.is_disconnected():
                break

            if score_state["version"] > last_version:
                last_version = score_state["version"]
                payload = {
                    "team_a": score_state["team_a"],
                    "team_b": score_state["team_b"],
                    "version": last_version,
                    "last_updated": score_state["last_updated"],
                    "event": "score_update",
                }
                print(f"[server] Pushing event → version={last_version}")
                yield f"data: {json.dumps(payload)}\n\n"

            await asyncio.sleep(0.5)

    except asyncio.CancelledError:
        pass
    finally:
        active_connections -= 1
        print(f"[server] Client disconnected | total={active_connections}")


@app.get("/score/stream")
async def score_stream(request: Request, version: int = 0):
    return StreamingResponse(
        score_event_generator(request, last_version=version),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.get("/health")
async def health():
    return {"status": "ok", "active_connections": active_connections}