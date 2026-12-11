"""Rate limiter: per-session buckets, a per-IP ceiling, and a strict auth limit."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import middleware
from app.core.config import get_settings


def _client(monkeypatch, **limits):
    s = get_settings().model_copy(update={"environment": "development", **limits})
    monkeypatch.setattr(middleware, "get_settings", lambda: s)
    app = FastAPI()
    app.add_middleware(middleware.RateLimitMiddleware)

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    @app.post("/api/auth/login")
    def login():
        return {"ok": True}

    return TestClient(app)


def test_sessions_behind_one_ip_have_separate_buckets(monkeypatch):
    c = _client(monkeypatch, rate_limit_per_minute=3, ip_rate_limit_per_minute=100)
    for _ in range(3):
        assert c.get("/api/ping", headers={"Authorization": "Bearer a"}).status_code == 200
    assert c.get("/api/ping", headers={"Authorization": "Bearer a"}).status_code == 429
    # another student on the same campus NAT is unaffected
    assert c.get("/api/ping", headers={"Authorization": "Bearer b"}).status_code == 200


def test_ip_ceiling_stops_token_rotation(monkeypatch):
    c = _client(monkeypatch, rate_limit_per_minute=100, ip_rate_limit_per_minute=5)
    codes = [c.get("/api/ping", headers={"Authorization": f"Bearer fake{i}"}).status_code for i in range(7)]
    assert codes[:5] == [200] * 5 and codes[5:] == [429, 429]


def test_auth_endpoints_are_strict(monkeypatch):
    c = _client(monkeypatch, auth_rate_limit_per_minute=2)
    codes = [c.post("/api/auth/login").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_idle_keys_are_pruned():
    m = middleware.RateLimitMiddleware(FastAPI())
    m.hits["tok:old:api"].append(0.0)
    m.hits["tok:new:api"].append(m._last_sweep + 100)
    m._sweep(m._last_sweep + 120)
    assert "tok:old:api" not in m.hits and "tok:new:api" in m.hits
