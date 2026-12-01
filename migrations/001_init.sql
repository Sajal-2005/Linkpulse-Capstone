-- 001_init.sql
-- Core schema for LinkPulse.

CREATE TABLE IF NOT EXISTS links (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug        VARCHAR(32)  NOT NULL UNIQUE,
    target_url  VARCHAR(2048) NOT NULL,
    title       VARCHAR(120),
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS clicks (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    link_id     BIGINT NOT NULL REFERENCES links(id) ON DELETE CASCADE,
    clicked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    referrer    VARCHAR(512) NOT NULL DEFAULT '',
    user_agent  VARCHAR(512) NOT NULL DEFAULT '',
    device      VARCHAR(16)  NOT NULL DEFAULT 'unknown',
    ip_hash     CHAR(32)     NOT NULL
);
