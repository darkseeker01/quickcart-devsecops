from prometheus_client import Counter

USERS_REGISTERED = Counter("users_registered_total", "Users successfully registered")
LOGINS = Counter("user_logins_total", "Login attempts", ["result"])
