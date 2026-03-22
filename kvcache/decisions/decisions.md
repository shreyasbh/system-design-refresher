# Decision: KV Store on Postgres

## What was built
A KV store backed by Postgres with TTL expiry, soft/hard delete, flag-driven consistent reads, and a background cleanup job with runtime-configurable interval.

## Schema decisions

### `expired_at` over `created_at + ttl`
- **What**: Store the computed expiry timestamp at write time rather than recomputing at query time.
- **Why**: `WHERE created_at + ttl < NOW()` is a computed expression — Postgres cannot use an index on it, forcing a full table scan. `WHERE expired_at < NOW()` is a plain column range scan — fully index-supported.
- **Tradeoff**: Slightly more storage, but query and cleanup performance are O(log n) instead of O(n).

### Separate `is_deleted` column
- **What**: Soft delete sets `is_deleted = TRUE` rather than overloading `expired_at`.
- **Why**: Single-responsibility per column. `expired_at` handles TTL, `is_deleted` handles explicit deletes. Overloading with sentinel values (e.g. `-1`) is fragile and type-unsafe in Postgres TIMESTAMPTZ.
- **Tradeoff**: One extra boolean column per row. Negligible cost.

## Cleanup job

### Config table for interval
- **What**: Cleanup interval stored in `kv_config` table, read each cycle.
- **Why**: Allows runtime tuning without redeployment. Ops can update the row and the next cycle picks it up.
- **Tradeoff**: One extra DB read per cleanup cycle. At 5-minute intervals this is negligible.

### Cleanup only deletes TTL-expired, non-soft-deleted rows
- **What**: `WHERE expired_at < NOW() AND is_deleted = FALSE`
- **Why**: Soft-deleted rows are kept for audit. A separate archival/purge job would handle those on a longer schedule.

## Consistency flag
- **What**: `GET /keys/{key}?consistent=true` signals strong consistency (primary read). `consistent=false` allows replica reads.
- **Why**: Not all reads need strong consistency. Letting the caller decide avoids over-engineering the default path.
- **Current state**: Both route to the same pool in this POC. In production, a separate replica pool or a DB proxy (e.g. PgBouncer, RDS Proxy) would handle the routing.

## What this POC does NOT cover
- Actual replica routing (same pool used for both consistency modes)
- Sharding (separate POC)
- Distributed locking for concurrent PUTs on the same key