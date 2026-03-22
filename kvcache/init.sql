-- KV Store table
CREATE TABLE IF NOT EXISTS kv_store (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    expired_at  TIMESTAMPTZ NOT NULL,
    is_deleted  BOOLEAN NOT NULL DEFAULT FALSE
);

-- Index for cleanup job - range scan on expired_at
CREATE INDEX IF NOT EXISTS idx_expired_at ON kv_store (expired_at);

-- Index for GET - filter live keys efficiently
CREATE INDEX IF NOT EXISTS idx_live_keys ON kv_store (key, is_deleted, expired_at);

-- Config table - runtime configurable, no redeployment needed
CREATE TABLE IF NOT EXISTS kv_config (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);

-- Default cleanup interval: 300 seconds (5 minutes)
INSERT INTO kv_config (key, value)
VALUES ('cleanup_interval_seconds', '300')
ON CONFLICT (key) DO NOTHING;