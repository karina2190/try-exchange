#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8080}"
DURATION="${2:-60}"
CONCURRENCY="${3:-25}"

echo "=== Starting load test: ${BASE_URL}/api/orders | duration=${DURATION}s | concurrency=${CONCURRENCY} ==="

python3 - "${BASE_URL}/api/orders" "${DURATION}" "${CONCURRENCY}" << 'PYEOF'
import sys, time, json, random, urllib.request
from concurrent.futures import ThreadPoolExecutor

url = sys.argv[1]
duration = int(sys.argv[2])
concurrency = int(sys.argv[3])
end_time = time.time() + duration

stats = {"ok": 0, "err": 0, "latencies": []}

def worker():
    local_ok = 0
    local_err = 0
    local_lat = []
    while time.time() < end_time:
        payload = json.dumps({
            "order_type": random.choice(["BUY", "SELL"]),
            "amount": random.choice([25, 50, 100, 250])
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
                if 200 <= resp.status < 300:
                    local_ok += 1
                else:
                    local_err += 1
        except Exception:
            local_err += 1
        local_lat.append((time.perf_counter() - t0) * 1000)
    return local_ok, local_err, local_lat

with ThreadPoolExecutor(max_workers=concurrency) as ex:
    futures = [ex.submit(worker) for _ in range(concurrency)]
    for f in futures:
        ok, err, lats = f.result()
        stats["ok"] += ok
        stats["err"] += err
        stats["latencies"].extend(lats)

total = stats["ok"] + stats["err"]
lats = sorted(stats["latencies"])
p95 = lats[int(0.95 * len(lats))] if lats else 0.0
avg = sum(lats) / len(lats) if lats else 0.0

print(f"=== Load test complete ===")
print(f"Total requests: {total} | Success: {stats['ok']} | Errors: {stats['err']}")
print(f"Average latency: {avg:.1f}ms | p95 latency: {p95:.1f}ms")
PYEOF
