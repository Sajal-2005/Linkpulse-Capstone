# Security

## Threat model

Assets: link destinations and click analytics, database credentials, image supply chain,
cluster access. Adversaries considered: anonymous internet users submitting links,
a compromised dependency, a leaked screenshot or commit containing secrets, and an
operator error during deployment.

## Controls

### Application

- **URL validation.** Only absolute `http`/`https` URLs; credentials in the URL are
  rejected; loopback hosts are rejected; fragments are stripped. This blocks
  `javascript:`, `data:`, `file:` and open-redirect-to-internal-host patterns.
- **Slug validation.** 3–32 characters from `[A-Za-z0-9_-]`, reserved words blocked
  (`api`, `health`, `metrics`, …) so application routes cannot be shadowed.
- **Input limits.** Request bodies are capped at 64 KiB; titles at 120 characters;
  destinations at 2048 characters; page size at 100.
- **Output encoding.** Jinja autoescaping is on for every template; JSON responses use
  `jsonify`. No user HTML is rendered with `|safe`.
- **Privacy.** The client address is never stored. A salted SHA-256 fingerprint is
  truncated to 32 hex characters; the salt lives in the Secret/`.env`.
- **Headers.** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`.
- **SQL.** Every statement is parameterised; the only dynamic SQL is an allow-listed
  set of column names for PATCH.

### Container

- Multi-stage build; runtime image contains no compiler or test tooling.
- Runs as UID/GID 10001 with `read_only: true`, `/tmp` as a 64 MiB tmpfs,
  `cap_drop: ALL` and `no-new-privileges`.
- Gunicorn binds 8090; Compose publishes it on `127.0.0.1` only.
- Health check uses the liveness endpoint over loopback.

### Kubernetes

- Namespace enforces the `restricted` Pod Security Standard.
- Every container sets `runAsNonRoot`, `allowPrivilegeEscalation: false`,
  `capabilities.drop: [ALL]`, `seccompProfile: RuntimeDefault`, and resource
  requests/limits (also required by the namespace quota).
- Default-deny ingress NetworkPolicy; only ingress-nginx, monitoring and same-namespace
  pods may reach the app; only app pods may reach PostgreSQL.
- Secrets are referenced by key, never templated into manifests. `secret.example.yaml`
  contains obvious placeholders and is excluded from the kustomization.
- Argo CD Application is the only writer of cluster state; Jenkins writes Git.

### Pipeline

- Bandit (`-ll -ii`) fails the build on medium/high confidence issues.
- Ruff enforces lint rules; tests run against a disposable database, not production.
- Trivy blocks unfixed CRITICAL image findings; the full report is archived.
- Images are tagged with the Git SHA, and the deployed tag is recorded in a Git commit.
- Credentials come from Jenkins credential store, not the Jenkinsfile.

## Secret handling

Never commit `.env`, tokens or kubeconfigs. `.gitignore` excludes `.env`, state files,
backups and logs. For a shared cluster, replace the plain Secret with Sealed Secrets or
External Secrets, and rotate `POSTGRES_PASSWORD` and `IP_HASH_SALT` on a schedule.
Rotating `IP_HASH_SALT` invalidates historical fingerprint correlation by design.

## Residual risk

No authentication or rate limiting is implemented on the link API because the capstone
is a single-user demonstration. Public deployment requires an API key or session layer,
per-IP rate limits at the ingress, and abuse reporting. Trivy currently reports
base-image findings inherited from `python:3.12-slim`; the pipeline gates on CRITICAL
only, and the full report is retained for review.
