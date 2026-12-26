set -euo pipefail

VERSION="${1:-v1.0.0}"
CLUSTER_NAME="${2:-try-cluster}"

echo "=== Building Docker images for version: ${VERSION} ==="

docker build -t "try-api:${VERSION}" ./services/api

if [ -f "./services/worker/Dockerfile" ]; then
  docker build -t "try-worker:${VERSION}" ./services/worker
fi

if [ -f "./services/frontend/Dockerfile" ]; then
  docker build -t "try-frontend:${VERSION}" ./services/frontend
fi

if kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
  echo "=== Loading images into kind cluster: ${CLUSTER_NAME} ==="
  kind load docker-image "try-api:${VERSION}" --name "${CLUSTER_NAME}"
  [ -f "./services/worker/Dockerfile" ] && kind load docker-image "try-worker:${VERSION}" --name "${CLUSTER_NAME}"
  [ -f "./services/frontend/Dockerfile" ] && kind load docker-image "try-frontend:${VERSION}" --name "${CLUSTER_NAME}"
else
  echo "Note: kind cluster '${CLUSTER_NAME}' not found. Images built locally only."
fi

echo "=== Build complete for ${VERSION} ==="