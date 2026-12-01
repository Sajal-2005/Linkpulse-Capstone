-- Deterministic demonstration data. Applied only by scripts/seed.sh.
BEGIN;

INSERT INTO links (slug, target_url, title, is_active, created_at)
VALUES
    ('launch-notes',  'https://example.com/blog/linkpulse-launch',   'LinkPulse launch notes', TRUE,  now() - interval '9 days'),
    ('platform-docs', 'https://example.com/docs/delivery-platform',  'Delivery platform docs', TRUE,  now() - interval '7 days'),
    ('demo-video',    'https://example.com/watch/capstone-demo',     'Capstone demo recording', TRUE, now() - interval '5 days'),
    ('status-page',   'https://example.com/status',                  'Public status page',     TRUE,  now() - interval '3 days'),
    ('feedback',      'https://example.com/forms/platform-feedback', 'Feedback form',          FALSE, now() - interval '1 day')
ON CONFLICT (slug) DO NOTHING;

-- Spread synthetic clicks across the last ten days.
INSERT INTO clicks (link_id, clicked_at, referrer, user_agent, device, ip_hash)
SELECT l.id,
       now() - (g * interval '19 hours'),
       (ARRAY['https://news.ycombinator.com/', '', 'https://example.com/blog', 'https://mail.google.com/'])[1 + (g % 4)],
       'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
       (ARRAY['desktop', 'desktop', 'mobile', 'tablet', 'automation'])[1 + (g % 5)],
       md5('demo-seed-' || g)
FROM links l
CROSS JOIN generate_series(0, 11) AS g
WHERE l.slug = 'launch-notes';

INSERT INTO clicks (link_id, clicked_at, referrer, user_agent, device, ip_hash)
SELECT l.id,
       now() - (g * interval '31 hours'),
       '',
       'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)',
       'mobile',
       md5('demo-mobile-' || g)
FROM links l
CROSS JOIN generate_series(0, 6) AS g
WHERE l.slug = 'platform-docs';

INSERT INTO clicks (link_id, clicked_at, referrer, user_agent, device, ip_hash)
SELECT l.id,
       now() - (g * interval '41 hours'),
       'https://example.com/dashboard',
       'Mozilla/5.0 (X11; Linux x86_64)',
       'desktop',
       md5('demo-video-' || g)
FROM links l
CROSS JOIN generate_series(0, 3) AS g
WHERE l.slug = 'demo-video';

UPDATE links l
SET created_at = now() - interval '9 days'
WHERE l.slug = 'launch-notes';

COMMIT;
