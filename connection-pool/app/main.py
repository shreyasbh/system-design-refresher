import os
import asyncpg
from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/pooling_demo")

# Global connection pool
pool = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool
    # Create pool on startup
    pool = await asyncpg.create_pool(
        DATABASE_URL,
        min_size=int(os.getenv("POOL_MIN_SIZE", "2")),
        max_size=int(os.getenv("POOL_MAX_SIZE", "10")),
    )
    print(f"Pool created: min={os.getenv('POOL_MIN_SIZE', '2')}, max={os.getenv('POOL_MAX_SIZE', '10')}")
    yield
    # Close pool on shutdown
    await pool.close()

app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/no-pool")
async def query_no_pool():
    """
    Creates a brand new DB connection for every single request.
    Observe: high latency, connection errors under load, pg_stat_activity spikes.
    """
    try:
        conn = await asyncpg.connect(DATABASE_URL)
        try:
            rows = await conn.fetch("SELECT id, name FROM users ORDER BY RANDOM() LIMIT 5")
            return {"users": [dict(r) for r in rows], "mode": "no-pool"}
        finally:
            await conn.close()  # Always close — but creating it was expensive
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/with-pool")
async def query_with_pool():
    """
    Borrows a connection from the shared pool.
    Observe: low latency, no connection errors, stable pg_stat_activity.
    """
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT id, name FROM users ORDER BY RANDOM() LIMIT 5")
            return {"users": [dict(r) for r in rows], "mode": "with-pool"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/pool-stats")
async def pool_stats():
    """
    Inspect pool state in real time.
    """
    return {
        "pool_size": pool.get_size(),
        "idle_connections": pool.get_idle_size(),
        "min_size": pool.get_min_size(),
        "max_size": pool.get_max_size(),
    }