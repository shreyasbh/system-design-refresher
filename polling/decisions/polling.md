# Decision: Short Polling vs Long Polling

## Context
Real-time data delivery without persistent connections (WebSockets/SSE). Classic tradeoff between simplicity and efficiency.

## What We Built
Cricket score tracker with two endpoints:
- `/score/short` — returns immediately every time, client polls on a fixed interval
- `/score/long` — holds connection until score changes or timeout, client reconnects after each response

## The Core Difference

| | Short Poll | Long Poll |
|--|------------|-----------|
| Connection behavior | Opens, gets response, closes. Repeats. | Opens, waits, gets response, closes. Repeats. |
| When server responds | Immediately, always | Only when data changes (or timeout) |
| Wasted requests | High — most return unchanged data | Low — most responses carry new data |
| Server load | High — many connections per second | Lower — fewer connections, but held longer |
| Latency to detect change | Up to poll interval | Near-instant (bounded by poll_interval inside server) |

## Version-based change detection
Both client and server use a `version` counter instead of comparing full payloads.
- Lightweight — single integer comparison
- Unambiguous — version always increments, no race on identical payloads
- Connects to: **store facts, derive state late** — version is a fact, "has it changed" is derived

## Actual Results (100 concurrent users, 60s run)

| Metric | Short Poll | Long Poll |
|--------|------------|-----------|
| Total requests | 30 | 14 |
| Requests with new data | 12 | 14 |
| Wasted requests | 18 | 0 |
| Efficiency | 40% | 100% |

**Short poll:** 60% of requests returned unchanged data — pure waste.
**Long poll:** 100% of requests carried new data. 2 extra requests beyond 12 score updates due to reconnect boundary race — client caught same update twice across a reconnect. Handled in production by ignoring responses where version matches last known version.

## Tradeoff

| Concern | Short Poll | Long Poll |
|---------|------------|-----------|
| Implementation complexity | Very simple | Moderate (server must hold connections) |
| Server resource usage | High (many short connections) | Medium (fewer but longer connections) |
| Client complexity | Simple timer loop | Must track version, handle timeouts |
| Scalability | Poor at high frequency | Better, but held connections consume threads |

## When to use each

**Short poll:**
- Update frequency is low AND poll interval roughly matches it
- Simplicity is critical
- Example: checking deployment status every 30s

**Long poll:**
- Updates are irregular and infrequent
- Low latency matters but WebSockets are overkill
- Example: chat message notifications, score updates

## Next evolution
Long polling still creates one connection per client per update cycle. At 1M concurrent users this is expensive — connections held open consume server threads/memory. The natural next step is SSE (server-sent events) — persistent connection, server pushes whenever it wants, client never reconnects.