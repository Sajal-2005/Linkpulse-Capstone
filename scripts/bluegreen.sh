#!/usr/bin/env bash
# Blue-green traffic switch. Usage:
#   scripts/bluegreen.sh status
#   scripts/bluegreen.sh green
#   scripts/bluegreen.sh blue
set -euo pipefail

ACTION="${1:-status}"
NAMESPACE="${NAMESPACE:-linkpulse}"
SERVICE="${SERVICE:-linkpulse-active}"

current_variant() {
  kubectl -n "$NAMESPACE" get service "$SERVICE" \
    -o jsonpath='{.spec.selector.variant}'
}

wait_ready() {
  local variant="$1"
  kubectl -n "$NAMESPACE" rollout status "deployment/linkpulse-${variant}" --timeout=180s
}

verify() {
  local variant="$1"
  local pod
  pod=$(kubectl -n "$NAMESPACE" get pods -l "app=linkpulse,variant=${variant}" \
        -o jsonpath='{.items[0].metadata.name}')
  echo "Sample pod: ${pod}"
  kubectl -n "$NAMESPACE" exec "$pod" -- \
    python -c "import urllib.request,json; print(json.load(urllib.request.urlopen('http://127.0.0.1:8090/api/version')))"
}

case "$ACTION" in
  status)
    echo "active variant: $(current_variant)"
    kubectl -n "$NAMESPACE" get deployment -l app=linkpulse \
      -o custom-columns='NAME:.metadata.name,READY:.status.readyReplicas,IMAGE:.spec.template.spec.containers[0].image'
    ;;
  blue|green)
    echo "Active before switch: $(current_variant)"
    wait_ready "$ACTION"
    kubectl -n "$NAMESPACE" patch service "$SERVICE" \
      -p "{\"spec\":{\"selector\":{\"app\":\"linkpulse\",\"variant\":\"${ACTION}\"}}}"
    echo "Active after switch: $(current_variant)"
    verify "$ACTION"
    ;;
  *)
    echo "usage: $0 {status|blue|green}" >&2
    exit 2
    ;;
esac
