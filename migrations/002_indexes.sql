-- 002_indexes.sql
-- Access paths used by the dashboard and analytics endpoints.

CREATE INDEX IF NOT EXISTS idx_clicks_link_time
    ON clicks (link_id, clicked_at DESC);

CREATE INDEX IF NOT EXISTS idx_clicks_time
    ON clicks (clicked_at DESC);

CREATE INDEX IF NOT EXISTS idx_links_created
    ON links (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_links_active
    ON links (is_active) WHERE is_active;
