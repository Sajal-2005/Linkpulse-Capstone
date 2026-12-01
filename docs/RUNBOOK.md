# Runbook

Operational procedures for the LinkPulse delivery platform.

## Local stack

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
scripts/smoke.sh
```

Stop without deleting data: `docker compose down`.
Delete everything, including volumes: `docker compose down -v`.

## Health model

| Probe | Meaning | Expected failure action |
| --- | --- | --- |
| `/health/live` | Gunicorn process answers | Restart the container/pod |
| `/health/ready` | Database reachable and `links` table present | Check PostgreSQL, credentials, migrations |
| Docker `HEALTHCHECK` | Liveness via loopback | Compose replaces the container with `restart: unless-stopped` |
| Kubernetes readiness | Gates Service endpoints | Rollout pauses; old pods keep serving |

## Deploy a new image

1. Push to `main`. Jenkins produces `docker.io/<user>/linkpulse:<sha>`.
2. Jenkins commits the new image reference to `k8s/deployment-blue.yaml`.
3. Argo CD syncs; watch with:
   `kubectl -n linkpulse rollout status deployment/linkpulse-blue`.
4. If blue is the live colour, the rollout is already progressive
   (`maxUnavailable: 0`, `maxSurge: 1`) and readiness protects traffic.

## Blue-green switch

```bash
scripts/bluegreen.sh status
scripts/bluegreen.sh green     # deploy candidate, wait, patch Service
scripts/bluegreen.sh blue      # rollback in seconds
```

Verify the active build:

```bash
curl -s localhost:30090/api/version
kubectl -n linkpulse get endpoints linkpulse-active
```

## Database operations

```bash
# migrations (idempotent, advisory-locked)
DATABASE_URL=postgresql://linkpulse:<pw>@127.0.0.1:5432/linkpulse scripts/migrate.sh

# backup
scripts/backup.sh compose
scripts/backup.sh kubernetes linkpulse-db-0

# restore
scripts/restore.sh backups/linkpulse-<stamp>.sql.gz compose
```

Persistence check: create a short link, delete the PostgreSQL pod, wait for the
StatefulSet to recreate it, then confirm the link and its click count are unchanged:

```bash
kubectl -n linkpulse delete pod linkpulse-db-0
kubectl -n linkpulse rollout status statefulset/linkpulse-db
curl -s localhost:30090/api/links/<slug>
```

## Scale and recover

```bash
kubectl -n linkpulse scale deployment/linkpulse-blue --replicas=4
kubectl -n linkpulse delete pod -l app=linkpulse,variant=blue --field-selector=status.phase=Running
kubectl -n linkpulse scale deployment/linkpulse-blue --replicas=2
```

The HPA can also scale the active Deployment between 2 and 4 replicas at 65% CPU.

## Observability

```bash
docker compose --profile observability up -d
open http://127.0.0.1:9090/targets    # scrape health
open http://127.0.0.1:3000           # Grafana dashboard
scripts/demo_traffic.sh 300          # generate redirect traffic
scripts/ship_logs.sh                 # copy JSON logs for Logstash
monitoring/kibana/setup.sh           # create the linkpulse-* data view
```

If Grafana shows no data, check `up{job=~"linkpulse-.*"}` in Prometheus and confirm
the app is reachable at `app:8090` (Compose) or `host.docker.internal:30090` (cluster).

If Kibana shows no indices, confirm `logs/app.log` exists, that Logstash is healthy
(`docker compose logs logstash`), and that Elasticsearch reports yellow or green.

## Common failures

| Symptom | Check | Fix |
| --- | --- | --- |
| `database did not become ready` | `docker compose ps db`, logs | Correct password/DSN, wait for healthcheck |
| `503` on readiness | `kubectl logs`, `psql -c '\dt'` | Run migrations, fix Secret |
| `ImagePullBackOff` | `kubectl describe pod` | Push image, correct registry path, imagePullSecret |
| Argo CD `OutOfSync` | `kubectl -n argocd get app linkpulse -o yaml` | Fix manifest, sync, check ignored differences |
| Trivy gate fails | `reports/trivy.txt` | Update base image or pin fixed package |
| Click counts not rising | `curl -I /s/<slug>` | Link paused (410), bot filtering, DB write errors in logs |
