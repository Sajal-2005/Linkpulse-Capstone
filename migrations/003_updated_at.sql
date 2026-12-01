-- 003_updated_at.sql
-- Keep links.updated_at truthful for PATCH operations and manual SQL edits.

CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS links_touch_updated_at ON links;
CREATE TRIGGER links_touch_updated_at
    BEFORE UPDATE ON links
    FOR EACH ROW
    EXECUTE FUNCTION touch_updated_at();

-- 004_daily_clicks.sql
-- One-row-per-day aggregate used by the dashboard and Grafana SQL panels.
CREATE OR REPLACE VIEW daily_clicks AS
SELECT date_trunc('day', clicked_at)::date AS day,
       link_id,
       COUNT(*)::int AS clicks
FROM clicks
GROUP BY 1, 2;
