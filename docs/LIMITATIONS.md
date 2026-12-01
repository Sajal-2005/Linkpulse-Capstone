# Limitations and next steps

The platform is a complete local-lab implementation of the capstone brief. It is
reproducible on one machine and demonstrates every required capability, but it is not
a public production service. The gaps below are deliberate scope decisions.

## Application

- No user accounts, authentication or authorisation. Anyone who can reach the API can
  create or delete links.
- No rate limiting or abuse detection on the redirect path.
- Slug allocation retries six times; a coordinated attacker could still race the
  uniqueness constraint (handled with a 409, but noisy).
- Analytics are synchronous inserts; a queue would isolate the redirect from database
  latency at high volume.
- No spam/malware screening of destination URLs.

## Data

- Single PostgreSQL instance; no streaming replica or failover.
- Backups are manual scripts, not scheduled jobs with retention and off-host copies.
- Click rows grow without partitioning or retention policy.
- `ip_hash` is salted but linkable within one salt; not anonymous in a formal sense.

## Platform

- Minikube is single-node. Pod anti-affinity and topology spread constraints are
  expressed but cannot demonstrate true node failure tolerance.
- The HPA depends on metrics-server; no cluster autoscaler.
- Argo CD runs in the same cluster it manages; a production setup separates them.
- No ingress TLS or DNS: access is via NodePort/port-forward and HTTP.
- Jenkins is a single controller with no agents; a shared deployment needs ephemeral
  agents and a durable artifact store.

## Observability

- Prometheus uses local storage with 7-day retention; no Thanos/Longhorn.
- Alertmanager is not configured, so alerts are visible in Prometheus but not routed.
- Logs are batch-shipped from the host rather than collected by a DaemonSet.
- Dashboards cover the golden signals but not per-slug business metrics.

## Supply chain

- Docker Hub tags are mutable (`latest` also pushed); production should deploy by digest.
- No image signing (cosign) or SBOM attestation.
- Trivy gates on CRITICAL only; the HIGH backlog is reported but not blocking.

## Prioritised next steps

1. Add authentication and per-IP rate limiting at the ingress.
2. Replace manual backups with a CronJob and off-cluster object storage.
3. Add image signing and deploy by digest; retain SBOMs.
4. Introduce a managed PostgreSQL or an operator with replicas and PITR.
5. Route alerts through Alertmanager to a real destination.
6. Add a queue for click ingestion and partition/retain click data.
