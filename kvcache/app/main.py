import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import asyncpg
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://kvuser:kvpass@localhost:5432/kvstore")

pool: asyncpg.Pool = None


# --------------------------------------------------------------------------- #
# Lifespan - startup / shutdown
# --------------------------------------------------------------------------- #

@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool
    pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
    logger.info("DB pool created")

    # Start background cleanup task
    cleanup_task = asyncio.create_task(cleanup_loop())
    yield

    cleanup_task.cancel()
    await pool.close()
    logger.info("DB pool closed")


app = FastAPI(title="KV Store", lifespan=lifespan)


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #

class PutRequest(BaseModel):
    value: str
    ttl_seconds: int = 3600  # default 1 hour


class GetResponse(BaseModel):
    key: str
    value: str
    expired_at: datetime


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

async def get_config(key: str, default: int) -> int:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM kv_config WHERE key = $1", key
        )
        return int(row["value"]) if row else default


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #

@app.put("/keys/{key}", status_code=200)
async def put_key(key: str, body: PutRequest):
    """
    Upsert a key. If key exists (even if soft-deleted), overwrite it.
    expired_at is computed once at write time — no expression at read time.
    """
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO kv_store (key, value, expired_at, is_deleted)
            VALUES ($1, $2, NOW() + ($3 * INTERVAL '1 second'), FALSE)
            ON CONFLICT (key) DO UPDATE
                SET value      = EXCLUDED.value,
                    expired_at = EXCLUDED.expired_at,
                    is_deleted = FALSE
            """,
            key, body.value, body.ttl_seconds,
        )
    return {"key": key, "status": "ok"}


@app.get("/keys/{key}", response_model=GetResponse)
async def get_key(key: str, consistent: bool = Query(default=False)):
    """
    Fetch a live key.
    consistent=True: read from primary (forces primary pool in real topology).
    consistent=False: can be served from replica (same pool here, illustrative).
    
    A live key satisfies:
      - is_deleted = FALSE
      - expired_at > NOW()
    """
    # In a real system: route to replica pool if consistent=False
    # For this POC both use the same pool — the flag is wired but not routed
    logger.info("GET key=%s consistent=%s", key, consistent)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT key, value, expired_at
            FROM kv_store
            WHERE key = $1
              AND is_deleted = FALSE
              AND expired_at > NOW()
            """,
            key,
        )

    if not row:
        raise HTTPException(status_code=404, detail="Key not found or expired")

    return GetResponse(key=row["key"], value=row["value"], expired_at=row["expired_at"])


@app.delete("/keys/{key}", status_code=200)
async def delete_key(key: str, hard: bool = Query(default=False)):
    """
    hard=False (default): soft delete — sets is_deleted=TRUE, row stays for audit.
    hard=True: hard delete — row is gone immediately.
    """
    async with pool.acquire() as conn:
        if hard:
            result = await conn.execute(
                "DELETE FROM kv_store WHERE key = $1", key
            )
        else:
            result = await conn.execute(
                "UPDATE kv_store SET is_deleted = TRUE WHERE key = $1", key
            )

    affected = int(result.split()[-1])
    if affected == 0:
        raise HTTPException(status_code=404, detail="Key not found")

    return {"key": key, "deleted": True, "hard": hard}


# --------------------------------------------------------------------------- #
# Background cleanup job
# --------------------------------------------------------------------------- #

async def cleanup_loop():
    """
    Runs in the background. Deletes hard-expired rows (TTL elapsed).
    Soft-deleted rows are left for audit — a separate archival job would handle those.
    Interval is read from kv_config each cycle — runtime configurable, no restart needed.
    """
    while True:
        try:
            interval = await get_config("cleanup_interval_seconds", default=300)
            logger.info("Cleanup sleeping for %ds", interval)
            await asyncio.sleep(interval)

            async with pool.acquire() as conn:
                result = await conn.execute(
                    """
                    DELETE FROM kv_store
                    WHERE expired_at < NOW()
                      AND is_deleted = FALSE
                    """
                )
            deleted = int(result.split()[-1])
            logger.info("Cleanup: removed %d expired keys", deleted)

        except asyncio.CancelledError:
            logger.info("Cleanup task cancelled")
            break
        except Exception as e:
            logger.error("Cleanup error: %s", e)
            await asyncio.sleep(10)  # back off on error, don't tight-loop


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #

@app.get("/health")
async def health():
    return {"status": "ok", "time": datetime.now(timezone.utc)}