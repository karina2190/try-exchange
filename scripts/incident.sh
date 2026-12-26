set -euo pipefail

ACTION="${1:-}"
RELEASE_NAME="try-app"
NAMESPACE="try-demo"
CHART_PATH="./helm/try-exchange"

if [ "$ACTION" == "start" ]; then
  echo "=== [INCIDENT] Injecting 1200ms artificial latency via values-incident.yaml ==="
  helm upgrade "${RELEASE_NAME}" "${CHART_PATH}" \
    -n "${NAMESPACE}" \
    -f "${CHART_PATH}/values-incident.yaml"
  echo "Waiting for try-api rollout..."
  kubectl rollout status deployment/try-api -n "${NAMESPACE}"
  echo "=== Incident ACTIVE. Watch Grafana p95 latency and HighOrderLatencySLO alert! ==="

elif [ "$ACTION" == "stop" ]; then
  echo "=== [RECOVERY] Rolling back to previous stable Helm revision ==="
  helm rollback "${RELEASE_NAME}" -n "${NAMESPACE}"
  echo "Waiting for try-api rollback..."
  kubectl rollout status deployment/try-api -n "${NAMESPACE}"
  echo "=== System RECOVERED to stable state! ==="

else
  echo "Usage: ./scripts/incident.sh [start|stop]"
  exit 1
fi