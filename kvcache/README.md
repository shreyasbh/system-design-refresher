# KV Store on Postgres

POC from Arpit's course Week 2, Session 1.

## What it demonstrates
- TTL expiry using `expired_at` (index-friendly) vs `created_at + ttl` (full scan)
- Soft delete vs hard delete — separate concerns, separate columns
- Background cleanup job with runtime-configurable interval via config table
- Flag-driven consistent reads (`consistent=true` routes to primary)
- Upsert using `INSERT ... ON CONFLICT DO UPDATE`

## Run it

```bash
docker compose up --build
```

API available at `http://localhost:8000`
Swagger docs at `http://localhost:8000/docs`

## Try it manually

```bash
# PUT a key with 60s TTL
curl -X PUT http://localhost:8000/keys/mykey \
  -H "Content-Type: application/json" \
  -d '{"value": "hello", "ttl_seconds": 60}'

# GET (eventual consistent)
curl http://localhost:8000/keys/mykey?consistent=false

# GET (strong consistent)
curl http://localhost:8000/keys/mykey?consistent=true

# Soft delete
curl -X DELETE http://localhost:8000/keys/mykey?hard=false

# GET after delete — should 404
curl http://localhost:8000/keys/mykey

# Hard delete
curl -X DELETE http://localhost:8000/keys/mykey?hard=true
```

## Load test

```bash
k6 run load_test.js
```

## Change cleanup interval at runtime

```sql
UPDATE kv_config SET value = '60' WHERE key = 'cleanup_interval_seconds';
```

No restart needed. Next cleanup cycle picks it up.

## Project structure

```
kv-store/
├── app/
│   └── main.py          # FastAPI app + cleanup job
├── decisions/
│   └── kv-store-postgres.md  # Tradeoff documentation
├── init.sql             # Schema + indexes + config seed
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── load_test.js         # k6 load test
```