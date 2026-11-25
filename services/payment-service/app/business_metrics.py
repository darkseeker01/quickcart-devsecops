from prometheus_client import Counter, Histogram

PAYMENTS_PROCESSED = Counter("payments_processed_total", "Payments processed", ["status"])
PAYMENT_AMOUNT = Histogram(
    "payment_amount", "Payment amounts", ["status"], buckets=(10, 25, 50, 100, 250, 500, 1000, 2500, 5000)
)
