# Connection Pooling POC

Demonstrates the difference between creating a new DB connection per request vs using a shared connection pool.

## Setup

```bash
# Start Postgres + FastAPI
docker-compose up --build

# Verify it's running
curl http://localhost:8000/health
curl http://localhost:8000/pool-stats
```

## Run the load test

```bash
# Install k6: https://k6.io/docs/get-started/installation/
k6 run k6/load_test.js
```

## Observe Postgres connections in real time

Open a separate terminal while the load test runs:

```bash
docker exec -it $(docker ps -qf "name=db") psql -U postgres -d pooling_demo \
  -c "SELECT count(*), state FROM pg_stat_activity WHERE datname='pooling_demo' GROUP BY state;"
```

Run this every few seconds during the no-pool test vs the with-pool test. Watch the connection count.

## Tune pool size

Edit `docker-compose.yml`:
```yaml
POOL_MIN_SIZE: 2
POOL_MAX_SIZE: 10
```

Experiment:
- Set `POOL_MAX_SIZE: 2` with 100 concurrent users → observe queuing
- Set `POOL_MAX_SIZE: 50` → observe DB connection count
- Find the sweet spot

## What to compare

| Metric | No Pool | With Pool |
|--------|---------|-----------|
| p50 latency | 1.31s | 3.99ms |
| p95 latency | 1.98s | 52.52ms |
| avg latency | 1.2s | 15.45ms |
| Error rate | 0% | 0% |
| Requests served | 3,494 | 38,855 |

**Result: 38x faster at p95 with connection pooling.**

No errors in either case at 100 concurrent users — Postgres `max_connections=100` was never exceeded. To observe hard failures, set `POOL_MAX_SIZE: 100` and run with 200 concurrent users.

### Next experiment
```yaml
# docker-compose.yml
POOL_MAX_SIZE: 100
```
```js
// k6/load_test.js — change both stages
{ duration: "15s", target: 200 },
{ duration: "30s", target: 200 },
```
Expected: `too many connections` errors on no-pool, stable on with-pool.