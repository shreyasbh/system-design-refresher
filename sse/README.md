# SSE POC — Server-Sent Events

Cricket score tracker using SSE. Compare with polling POC — same use case, one persistent connection instead of repeated requests.

## Structure

```
sse/
├── app/
│   ├── main.py          # FastAPI server — /score/stream SSE endpoint
│   ├── requirements.txt
│   └── Dockerfile
├── client/
│   └── sse_client.py    # Connects once, receives all events over single connection
├── decisions/
│   └── sse.md           # Tradeoff analysis vs polling
├── docker-compose.yml
└── README.md
```

## How it works

**Server (`main.py`):**
- Background task updates score every 5 seconds
- `/score/stream` returns a `StreamingResponse` wrapping an async generator
- Generator yields `data: <json>\n\n` whenever score changes
- Connection stays open until client disconnects

**Client (`sse_client.py`):**
- Opens one streaming HTTP connection
- Reads lines as they arrive — parses `data:` prefixed lines as SSE events
- Tracks total connections (should be 1) and events received

## Setup & Run

```bash
# Terminal 1 — start server
docker compose up --build

# Terminal 2 — run SSE client
cd client
pip install httpx
python sse_client.py
```

## What to observe

After 60 seconds:
- Total connections: **1** (vs 30 for short poll, 14 for long poll)
- Events received: ~12 (one per score update)
- Zero wasted requests

## Experiment: open multiple clients

```bash
# Terminal 2
python sse_client.py

# Terminal 3
python sse_client.py

# Terminal 4
python sse_client.py
```

Watch `active_connections` in server logs — should show 3.
Check `/health` endpoint:
```bash
curl http://localhost:8000/health
```

## Tune and experiment

**Change score update frequency** in `main.py`:
```python
await asyncio.sleep(2)   # Faster updates
await asyncio.sleep(30)  # Slower updates
```

**Simulate disconnect and resume:**
Kill the client mid-run, restart with last known version:
```bash
python sse_client.py  # note the last version printed
# Ctrl+C
# Edit sse_client.py — change BASE_URL to include ?version=<last_version>
python sse_client.py
```