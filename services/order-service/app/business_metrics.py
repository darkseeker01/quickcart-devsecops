from prometheus_client import Counter, Histogram

ORDERS_CREATED = Counter("orders_created_total", "Orders created (status PENDING)")
ORDER_CREATE_FAILURES = Counter("order_create_failures_total", "Orders rejected at creation", ["reason"])
ORDER_STATUS_TRANSITIONS = Counter("order_status_transitions_total", "Order status changes", ["status"])
ORDER_VALUE = Histogram(
    "order_value_amount", "Order total amount", buckets=(10, 25, 50, 100, 250, 500, 1000, 2500, 5000)
)
