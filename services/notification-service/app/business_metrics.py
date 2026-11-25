from prometheus_client import Counter

NOTIFICATIONS_SENT = Counter("notifications_sent_total", "Mock notifications sent", ["event_type"])
NOTIFICATIONS_DUPLICATE = Counter("notifications_duplicate_total", "Duplicate events skipped")
