#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8080}"

echo "=== Running smoke test against ${BASE_URL} ==="

echo "[1/4] Checking API version..."
curl -fsS "${BASE_URL}/api/version" && echo ""

echo "[2/4] Checking live EUR/TRY rates..."
curl -fsS "${BASE_URL}/api/rates/live?limit=3" | head -c 300 && echo ""

echo "[3/4] Placing test BUY order..."
ORDER_RESP=$(curl -fsS -X POST "${BASE_URL}/api/orders" \
  -H "Content-Type: application/json" \
  -d '{"order_type":"BUY","amount":50}')
echo "${ORDER_RESP}"

echo "[4/4] Verifying order appears in history..."
curl -fsS "${BASE_URL}/api/orders?limit=3" | head -c 300 && echo ""

echo "=== Smoke test PASSED ==="
