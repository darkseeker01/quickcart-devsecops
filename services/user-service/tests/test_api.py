def _register_and_login(client, email="eve@example.com", password="password123"):
    r = client.post("/auth/register", json={"email": email, "password": password, "full_name": "Eve"})
    assert r.status_code == 201, r.text
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_register_login_me_flow(client):
    token = _register_and_login(client)
    r = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "eve@example.com"
    assert "password_hash" not in body


def test_duplicate_registration_returns_409(client):
    _register_and_login(client)
    r = client.post("/auth/register", json={"email": "eve@example.com", "password": "password123"})
    assert r.status_code == 409


def test_short_password_is_rejected(client):
    r = client.post("/auth/register", json={"email": "x@example.com", "password": "short"})
    assert r.status_code == 422


def test_me_requires_token(client):
    assert client.get("/users/me").status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_ops_endpoints_and_correlation_id(client):
    r = client.get("/health", headers={"X-Correlation-ID": "abc-123"})
    assert r.status_code == 200
    assert r.headers["x-correlation-id"] == "abc-123"
    assert client.get("/ready").status_code == 200
    metrics = client.get("/metrics").text
    assert "http_requests_total" in metrics
    assert "users_registered_total" in metrics
