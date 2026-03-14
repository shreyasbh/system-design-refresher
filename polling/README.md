# Polling POC — Short Poll vs Long Poll

Cricket score tracker demonstrating the efficiency difference between short and long polling.

## Structure

```
polling/
├── app/
│   ├── main.py          # FastAPI server — /score/short and /score/long endpoints
│   ├── requirements.txt
│   └── Dockerfile
├── client/
│   ├── short_poll.py    # Calls /score/short every 2s, tracks wasted requests
│   └── long_poll.py     # Calls /score/long with version, holds until change
├── decisions/
│   └── polling.md       # Tradeoff analysis + results
├── docker-compose.yml
└── README.md
```

## How it works

**Server (`main.py`):**
- Maintains a score state with a `version` counter
- Background task increments score every 5 seconds
- `/score/short` — responds immediately with current state
- `/score/long` — loops internally every 500ms checking if version changed, responds only when it does or timeout hits

**Short poll client (`short_poll.py`):**
- Calls `/score/short` every 2 seconds
- Tracks how many responses had new data vs same data
- Shows waste percentage at the end

**Long poll client (`long_poll.py`):**
- Calls `/score/long` with its last known version
- Server holds connection until score changes
- Reconnects immediately after each response
- Tracks efficiency — what % of requests carried new data

## Setup & Run

```bash
# Terminal 1 — start server
docker compose up --build

# Terminal 2 — run short poll client
cd client
pip install httpx
python short_poll.py

# Terminal 3 — run long poll client (simultaneously)
python long_poll.py
```

Run both clients at the same time and compare the output side by side.

## What to observe

Watch the request counts after 60 seconds:

| Metric | Short Poll | Long Poll |
|--------|------------|-----------|
| Total requests | ~30 | ~4-6 |
| Requests with new data | ~12 | ~12 |
| Wasted requests | ~18 | ~0 |
| Waste % | ~60% | ~0% |

## Tune and experiment

**Change poll interval** in `short_poll.py`:
```python
POLL_INTERVAL = 1  # More waste
POLL_INTERVAL = 5  # Less waste, but slower to detect changes
```

**Change score update frequency** in `main.py`:
```python
await asyncio.sleep(2)   # Faster updates — short poll waste decreases
await asyncio.sleep(30)  # Slower updates — short poll waste increases dramatically
```