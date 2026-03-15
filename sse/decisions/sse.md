# Decision: Server-Sent Events

## Context
Real-time score updates to clients. Evaluated short poll, long poll, and SSE.

## What We Built
Cricket score tracker using SSE — one persistent connection per client, server pushes events as score changes.

## How SSE Works

1. Client opens `GET /score/stream` — normal HTTP request
2. Server responds with `Content-Type: text/event-stream` — connection stays open
3. Server yields `data: <json>\n\n` chunks whenever score changes
4. Client receives events in real time without polling or reconnecting
5. On disconnect — client reconnects with `?version=<last_known>`, server resumes

## SSE Wire Format
```
data: {"team_a": 4, "version": 1}

data: {"team_a": 8, "version": 2}

```
Two newlines between events — that's the SSE protocol. Simple text over HTTP.

## Comparison

| | Short Poll | Long Poll | SSE |
|--|------------|-----------|-----|
| Connections per client | Many | One per update | One total |
| Wasted requests | High | None | None |
| Server push | No | No | Yes |
| Client→Server | Yes (each request) | Yes (each request) | Separate HTTP POST |
| Reconnect on update | N/A | Yes | No |
| Implementation complexity | Low | Medium | Medium |
| Bi-directional | No | No | No (use WebSockets) |

## Key implementation detail: StreamingResponse + async generator
- `async def score_event_generator()` — yields SSE chunks over time
- `await asyncio.sleep(0.5)` — yields control to event loop between checks (critical)
- `request.is_disconnected()` — detects client disconnect cleanly
- `active_connections` counter — observability, shows persistent connection count

## Critical headers
- `Cache-Control: no-cache` — proxies must not cache SSE
- `X-Accel-Buffering: no` — disables Nginx buffering (events arrive in batches without this)
- `Connection: keep-alive` — keep TCP connection open

## When to use SSE vs WebSockets
- SSE: server pushes only (dashboards, feeds, score trackers, deployment logs)
- WebSockets: bi-directional real-time (chat, collaborative editing, multiplayer games)

## Scale consideration
At 1M concurrent clients = 1M open connections. Requires:
- Horizontally scaled SSE servers
- Pub/sub (Kafka/Redis) to fan out events across servers
- Load balancer with sticky sessions or connection-aware routing

## Actual Results
| Metric | Short Poll | Long Poll | SSE |
|--------|------------|-----------|-----|
| Total connections | 30 | 14 | **1** |
| Wasted requests | 18 (60%) | 0 | **0** |
| Events received | 12 | 14 | **13** |
| Duration | 60s | 60s | 62s |

**SSE: 1 connection for 13 events over 62 seconds.**

## Bug fixed during POC
Initial implementation sent duplicate event on connect — `last_version` defaulted to 0 while server was already at a higher version, causing the loop to immediately fire a `score_update` for the same version as the `connected` event.

Fix: set `last_version = score_state["version"]` after the initial yield so the loop starts from current state.