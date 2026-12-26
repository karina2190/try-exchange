from prometheus_client import Counter, Histogram, Gauge

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"]
)

ORDER_PROCESSING_DURATION = Histogram(
    "order_processing_duration_seconds",
    "Time spent processing an exchange order",
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0]
)

ORDERS_PLACED_TOTAL = Counter(
    "orders_placed_total",
    "Total number of currency exchange orders placed",
    ["order_type"]
)

CURRENT_TRY_RATE = Gauge(
    "current_try_rate",
    "Latest EUR/TRY exchange rate"
)