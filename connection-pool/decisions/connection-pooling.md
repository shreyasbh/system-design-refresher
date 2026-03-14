# Decision: Connection Pooling Strategy

## Context
The redirector service (and any high-throughput FastAPI service) needs to handle thousands of concurrent DB requests. Each request needs a Postgres connection. Without pooling, every request creates and tears down a TCP connection — expensive at scale.

## What We Built
Two endpoints:
- `/no-pool` — creates a fresh `asyncpg` connection per request, closes it after
- `/with-pool` — borrows from a shared `asyncpg` pool, returns it after

## Decision: Use asyncpg connection pool with tuned min/max size

### Pool Size Reasoning

**`max_size` formula (starting point):**
```
max_size = (number of uvicorn workers) × (expected concurrent requests per worker)
```
For a single worker handling ~10 concurrent async requests → `max_size = 10`

**`min_size`:**
Keep warm connections ready. Set to 20-30% of max_size to avoid cold start on traffic spikes.
For max=10 → `min_size = 2`

### What happens at the extremes

| Scenario | Behavior |
|----------|----------|
| `max_size` too small | Requests queue waiting for a free connection → latency spikes |
| `max_size` too large | Postgres gets overwhelmed (default max_connections=100) → DB crashes |
| `min_size = 0` | Cold start latency on first requests after idle period |
| `min_size = max_size` | Connections held open always → wasted DB resources at low traffic |

### Postgres connection limit awareness
Postgres default `max_connections = 100`. If you have 10 API servers each with `max_size = 20` → 200 connections → Postgres rejects connections. Always size pools with the full fleet in mind:

```
max_pool_size_per_server = postgres_max_connections / number_of_api_servers
```

## Tradeoff

| Approach | Latency | DB Load | Complexity |
|----------|---------|---------|------------|
| No pool | High (TCP handshake per request) | High (connection churn) | Low |
| Small pool | Low | Low | Medium |
| Large pool | Low | High (idle connections held) | Medium |
| PgBouncer proxy | Lowest | Lowest | High (ops overhead) |

## Load Test Results

### Run 1 — 100 concurrent users, POOL_MAX_SIZE=10
| Metric | No Pool | With Pool |
|--------|---------|-----------|
| p50 latency | 1.31s | 3.99ms |
| p95 latency | 1.98s | 52.52ms |
| avg latency | 1.2s | 15.45ms |
| Error rate | 0% | 0% |
| Requests served | 3,494 | 38,855 |

No errors at 100 VUs — Postgres `max_connections=100` was never exceeded. Latency difference alone proved pooling value: **38x faster at p95.**

### Run 2 — 200 concurrent users, POOL_MAX_SIZE=100
| Metric | No Pool | With Pool |
|--------|---------|-----------|
| p95 latency | 605ms | 112ms |
| Error rate | **94.12%** | **0%** |
| Requests served | 1,551 | 63,777 |

At 200 VUs, no-pool exhausted Postgres `max_connections=100` — `pg_stat_activity` itself failed to connect. With-pool queued excess requests and served them with zero errors.

**Conclusion: Without connection pooling, exceeding Postgres `max_connections` causes 94% request failure. With pooling, the same load sees 0% errors — the pool queues excess requests rather than rejecting them.**

## Query to watch Postgres connections in real time
```sql
SELECT count(*), state 
FROM pg_stat_activity 
WHERE datname = 'pooling_demo'
GROUP BY state;
```

## Next Evolution
When a single asyncpg pool isn't enough (multiple services, multiple servers hitting same DB), move to **PgBouncer** — a dedicated connection pooling proxy that sits between all API servers and Postgres. This connects to the proxy pattern discussed in the DB scaling session.