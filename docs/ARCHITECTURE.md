# Architecture

## 1. Components

| Component | Technology | Responsibility |
| --- | --- | --- |
| Application | Flask 3.1, Gunicorn, psycopg 3 | HTTP API, dashboard, redirects, metrics |
| Database | PostgreSQL 16 | Links, clicks, migrations, aggregates |
| Container runtime | Docker / Compose | Local parity stack, test runner, observability |
| CI | Jenkins (8 stages) | Test, scan, build, publish, GitOps commit |
| Registry | Docker Hub | Immutable per-SHA images |
| Orchestration | Kubernetes (minikube) | Blue-green Deployments, StatefulSet, probes |
| GitOps | Argo CD | Watches `k8s/`, reconciles desired state |
| Infrastructure | Terraform + Ansible | Cluster lifecycle, namespace policies |
| Metrics | Prometheus + Grafana | Scrape, alerts, dashboards |
| Logs | Logstash + Elasticsearch + Kibana | JSON ingestion and search |

## 2. Data model

```text
links                              clicks
─────                              ──────
id           bigint identity  ┌──► id          bigint identity
slug         varchar(32) uniq │    link_id     bigint fk → links(id) ON DELETE CASCADE
target_url   varchar(2048)    │    clicked_at  timestamptz
title        varchar(120)     │    referrer    varchar(512)
is_active    boolean          │    user_agent  varchar(512)
created_at   timestamptz      │    device      varchar(16)
updated_at   timestamptz ─────┘    ip_hash     char(32)  (salted SHA-256, truncated)
```

Indexes cover the three access paths: redirect lookup (`slug` unique), click history
(`link_id, clicked_at DESC`), and dashboard ordering (`links.created_at DESC`,
partial index on active links). The `daily_clicks` view pre-aggregates clicks by day
and link for SQL reporting and Grafana SQL panels.

A trigger (`links_touch_updated_at`) maintains `updated_at` for API and manual updates.

## 3. Request lifecycle

1. Gunicorn accepts the connection and picks a worker process.
2. Flask assigns `X-Request-ID` (or reuses an inbound one) and starts a timer.
3. The route borrows a pooled psycopg connection (`DB_POOL_MIN..MAX`).
4. For `/s/<slug>` the repository resolves the slug, rejects paused links with 410,
   inserts a click row, then returns a 302 to the stored destination.
5. `after_request` records `linkpulse_http_requests_total` and the latency histogram,
   emits one JSON access line, and adds security headers.
6. The connection returns to the pool; the response carries `X-Request-ID`.

Analytics writes are best-effort: if the click insert fails, the redirect still
completes and the error is logged. This keeps navigation independent of analytics.

## 4. Migration strategy

`app/db.py` reads `migrations/*.sql` in name order, records applied files in
`schema_migrations`, and wraps the whole batch in `pg_advisory_lock(730114)`.
Two replicas starting simultaneously therefore serialise the migration; the second
replica finds every file already recorded and does nothing. `AUTO_MIGRATE=false`
lets an operator run migrations as a separate job instead.

## 5. Delivery pipeline

| Stage | Command | Gate |
| --- | --- | --- |
| Checkout | `checkout scm` | — |
| Test | `docker compose -f docker-compose.test.yml up` | 79 tests pass |
| Static analysis | `bandit -ll -ii`, `ruff check` | no high findings |
| Build | `docker build --target runtime` | image builds |
| Scan | `trivy image` | no unfixed CRITICAL |
| Publish | `docker push` two tags | `main` only |
| GitOps | `scripts/update_image.py` + commit | `main` only |
| Verify | Argo CD status query | reported, non-blocking |

The pipeline writes the image tag back to Git instead of running `kubectl` itself, so
the cluster state is always reconstructible from the repository.

## 6. Blue-green model

Two Deployments (`linkpulse-blue`, `linkpulse-green`) share the label `app=linkpulse`
and differ by `variant`. A single stable Service (`linkpulse-active`) selects one
variant. Switching traffic is a one-line patch of `.spec.selector.variant`; pods are
never restarted and rollback is the inverse patch. PostgreSQL is a separate
StatefulSet, so both colours share the same data and either can serve after a switch.

`scripts/bluegreen.sh` waits for rollout completion, patches the selector, then reads
`/api/version` from a pod in the newly active variant to prove which build is serving.

## 7. Observability contracts

- Every HTTP request increments a counter labelled by method, endpoint and status.
- The latency histogram uses ten buckets from 5 ms to 5 s.
- `linkpulse_links{state}` and `linkpulse_clicks` are refreshed on scrape.
- `linkpulse_database_up` is set by the readiness probe and the scrape.
- `linkpulse_build_info{version,git_sha}` ties a running process to a commit.
- Logs are single-line JSON with `log_type` (`access` or `application`), so Logstash
  needs no grok pattern and Kibana can filter on structured fields.

## 8. Failure domains

| Failure | Behaviour |
| --- | --- |
| App pod dies | ReplicaSet replaces it; Service removes it via readiness |
| Database pod dies | StatefulSet recreates it; PVC retains data; app retries |
| Migration interrupted | Transaction rolls back; advisory lock released |
| Bad release | Blue-green selector rolls back instantly |
| Analytics insert fails | Redirect still succeeds; error logged |
| Prometheus target down | `LinkPulseDown` alert after one minute |
