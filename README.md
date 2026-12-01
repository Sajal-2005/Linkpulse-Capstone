# LinkPulse

**A link shortener with live click analytics, delivered by a complete DevOps platform.**

LinkPulse is the application used for the *Capstone — End-to-End DevOps Automation Platform*
(120 marks). The repository is not only the Flask service: it contains the CI/CD pipeline,
container build, Kubernetes blue-green deployment, Terraform and Ansible automation,
Prometheus/Grafana monitoring, ELK logging and the security controls that tie them together.

> **Author:** Sajal · 2301010367
>
> **Repository:** <https://github.com/Sajal-2005/Linkpulse-Capstone>

---

## What the application does

A visitor creates a short link for any `http(s)` destination. Every redirect is recorded
with a device class, a referrer and a salted IP fingerprint, then surfaced on a dashboard:

- create, retarget, pause, resume and delete short links
- custom slugs or generated 7-character slugs
- redirects at `/s/<slug>` (302, so links stay editable and trackable)
- click analytics: 14-day activity chart, per-link device breakdown, recent click stream
- JSON API for every operation, plus a server-rendered dashboard
- health probes, build metadata and a Prometheus metrics endpoint

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Dashboard (links, counts, activity chart) |
| `GET` | `/s/<slug>` | 302 redirect and click capture |
| `GET` | `/l/<slug>` | Per-link analytics page |
| `GET` | `/api/links` | List with `q`, `status`, `limit`, `offset` |
| `POST` | `/api/links` | Create (`target_url`, optional `slug`, `title`) |
| `GET` | `/api/links/<slug>` | One link, recent clicks, device split |
| `PATCH` | `/api/links/<slug>` | Retarget, retitle, pause or resume |
| `DELETE` | `/api/links/<slug>` | Delete a link and its clicks |
| `GET` | `/api/stats` | Summary, 14-day series, top links |
| `GET` | `/health/live` | Process liveness (no database) |
| `GET` | `/health/ready` | Database connectivity + schema |
| `GET` | `/api/version` | Version, Git SHA, build date |
| `GET` | `/metrics` | Prometheus exposition |

## Architecture

```text
 Developer
    │  git push
    ▼
 GitHub ──────────────► Jenkins ──────────────► Docker Hub
   │  source + manifests   test · scan · build      │  image by Git SHA
   │                                                  │
   │  Argo CD watches k8s/                            │
   ▼                                                  ▼
 Argo CD ────────────► Kubernetes (minikube) ────► linkpulse-active Service
                         blue  ● 2 pods              │
                         green ○ 2 pods              ▼
                         PostgreSQL StatefulSet + 2 GiB PVC
                         ConfigMap + Secret + probes + NetworkPolicy

 Prometheus ──scrape──► app:8090/metrics        Grafana dashboards + alerts
 app logs (JSON) ─────► Logstash ──► Elasticsearch ──► Kibana
 Terraform ──► minikube profile        Ansible ──► namespaces, quota, limit range
```

The delivery flow is deliberately GitOps-shaped:

1. A change is pushed to `main` on GitHub.
2. Jenkins checks out the revision, runs 79 tests in an isolated Compose database,
   runs Bandit and Ruff, builds the runtime image tagged with the short Git SHA,
   scans it with Trivy and pushes it to Docker Hub.
3. Jenkins rewrites the image reference in `k8s/deployment-blue.yaml` and pushes
   that commit back to Git.
4. Argo CD reconciles the manifest into the cluster; the blue Deployment rolls out
   with `maxUnavailable: 0`.
5. Traffic is switched with `scripts/bluegreen.sh green` once green is ready, and
   rolled back with `scripts/bluegreen.sh blue`.

## Repository layout

```text
app/                 Flask factory, routes, repository, validation, logging
  routes/            api.py · public.py · health.py · metrics.py
  templates/         Jinja dashboard, detail and error pages
  static/            CSS and vanilla JS (no build step)
migrations/          Numbered SQL migrations (advisory-locked runner)
seeds/               Deterministic demonstration data
tests/               79 pytest cases against a real PostgreSQL database
k8s/                 Namespace, ConfigMap, Secret template, PostgreSQL StatefulSet,
                     blue and green Deployments, Services, PDB, HPA, NetworkPolicy,
                     ServiceMonitor, Argo CD Application
terraform/           Minikube cluster lifecycle (terraform_data, no providers)
ansible/             Namespace, quota and limit range playbook (idempotent)
monitoring/          Prometheus config + alerts, Grafana dashboard, Logstash, Kibana
scripts/             Smoke test, blue-green switch, backup/restore, log shipping
docs/                Architecture, runbook, security, limitations, report generator
Jenkinsfile          8-stage CI/CD pipeline with scan gate and GitOps write-back
Dockerfile           base → test → runtime, UID 10001, read-only friendly
docker-compose.yml   app + PostgreSQL; observability behind a profile
```

## Run it locally

Requirements: Docker with Compose v2.

```bash
cp .env.example .env          # set a password and IP_HASH_SALT
docker compose up -d --build
docker compose ps
scripts/smoke.sh
open http://127.0.0.1:8090
```

Load demonstration data and watch the dashboard update:

```bash
DATABASE_URL=postgresql://linkpulse:linkpulse-local@127.0.0.1:5432/linkpulse scripts/seed.sh
scripts/demo_traffic.sh 200
```

Start the observability stack (Prometheus, Grafana, Elasticsearch, Logstash, Kibana):

```bash
docker compose --profile observability up -d
open http://127.0.0.1:9090    # Prometheus
open http://127.0.0.1:3000    # Grafana (admin/admin)
monitoring/kibana/setup.sh    # create the linkpulse-* data view
scripts/ship_logs.sh          # copy application JSON logs for ingestion
```

## Test and static analysis

The suite needs a reachable PostgreSQL. Either start Compose and point the tests at it,
or use the containerised runner:

```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test

# or locally
export TEST_DATABASE_ADMIN_URL=postgresql:///postgres
.venv/bin/python -m pytest -q
.venv/bin/ruff check app tests
.venv/bin/bandit -q -r app
```

Every test creates a temporary database, applies the real migrations and drops it
afterwards, so the suite never touches development data.

## Kubernetes

```bash
terraform -chdir=terraform init
terraform -chdir=terraform apply -auto-approve
ansible-playbook -i ansible/inventory.ini ansible/playbook.yml

kubectl -n linkpulse create secret generic linkpulse-secrets \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 16)" \
  --from-literal=DATABASE_URL="postgresql://linkpulse:<password>@linkpulse-db:5432/linkpulse" \
  --from-literal=IP_HASH_SALT="$(openssl rand -hex 16)"

kubectl apply -k k8s/
kubectl -n linkpulse rollout status deployment/linkpulse-blue
kubectl -n linkpulse port-forward svc/linkpulse-active 8091:80
```

Install Argo CD once, then apply the Application manifest:

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl apply -f k8s/argocd-application.yaml
```

Update `repoURL` in `k8s/argocd-application.yaml` if you push to a fork; it currently
points at this repository.

### Blue-green exercise

```bash
scripts/bluegreen.sh status    # active variant, ready replicas, images
scripts/bluegreen.sh green     # wait for green, patch Service selector
curl -s localhost:30090/api/version   # confirm the sampled build
scripts/bluegreen.sh blue      # rollback: patch the selector back
```

Both Deployments stay at two replicas, so the switch is instant and rollback needs no
pod restart. PostgreSQL is independent of the colour and survives pod replacement.

## Monitoring and logging

Prometheus scrapes the Compose app and the Kubernetes NodePort every five seconds.
Six alert rules cover target availability, database readiness, 5xx ratio, p95 latency,
traffic collapse and redirect spikes. Grafana provisions a dashboard with request rate,
p50/p95/p99 latency, error ratio, link/click totals and redirect throughput.

The application emits one JSON object per request to stdout with `request_id`, method,
path, status, duration and remote address. `scripts/ship_logs.sh` copies those lines into
`logs/app.log`, which Logstash tails, parses and indexes into daily `linkpulse-*` indices.

## Security

| Control | Implementation |
| --- | --- |
| Least-privilege runtime | Container runs as UID/GID 10001, read-only root filesystem, `cap_drop: ALL`, `no-new-privileges` |
| Secrets | `.env` outside Git, `Secret` in Kubernetes, `.env.example` holds no real values |
| Input validation | Only `http`/`https`, no credentials in URL, no loopback targets, slug allow-list, body size cap |
| Data minimisation | Client IPs are salted SHA-256 fingerprints truncated to 32 characters |
| Dependencies | Pinned versions; Trivy image scan blocks CRITICAL findings |
| Static analysis | Bandit (`-ll -ii`) and Ruff in the pipeline |
| Network | Default-deny ingress; app→database and monitoring paths explicitly allowed |
| Supply chain | Images tagged by Git SHA, GitOps commit records the deployed digest reference |

## Limitations

The platform targets a local college-lab environment. Before public production use it
needs TLS at the edge, PostgreSQL backups on a schedule, an external secret store,
multi-node storage classes, horizontal scaling of the database or a managed service,
and centralised alert routing. `docs/LIMITATIONS.md` records the full list.

## Verification

The application layer was executed on the build machine against a real PostgreSQL 16
instance. Every result below is captured in [`reports/`](reports/) and reproduced in the
PDF report.

| Check | Command | Result | Evidence |
| --- | --- | --- | --- |
| Test suite | `pytest -q` | 79 passed in 1.42 s | `reports/pytest.txt` |
| Lint | `ruff check app tests scripts` | no findings | `reports/ruff.txt` |
| Static security | `bandit -q -r app -ll -ii` | no findings | `reports/bandit.txt` |
| Service smoke test | `scripts/smoke.sh` | 7/7 assertions | `reports/smoke.txt` |
| Manifest parse | PyYAML over `k8s/` | 13 files, 20 documents | `reports/manifests.txt` |
| Load test | 22 s, 4 threads | 41.6 req/s mean, p95 5 ms | `reports/throughput.json` |
| HTTP contract | `curl` health, version, redirect | 200/302 as expected | `reports/version.json`, `reports/redirect-headers.txt` |

Docker, Jenkins, minikube, Terraform, Ansible and Trivy are not installed on that host,
so those layers are delivered as reviewed configuration and exact commands rather than
claimed runtime screenshots. Section 12 of the report tabulates both groups.

## Documentation

- [`docs/report/LinkPulse_Capstone_Report.pdf`](docs/report/LinkPulse_Capstone_Report.pdf) — capstone report (PDF)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — components, data model, request lifecycle
- [`docs/RUNBOOK.md`](docs/RUNBOOK.md) — operation, deployment and recovery procedures
- [`docs/SECURITY.md`](docs/SECURITY.md) — threat model and controls
- [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) — known gaps and next steps

## Licence

MIT — see [`LICENSE`](LICENSE).
