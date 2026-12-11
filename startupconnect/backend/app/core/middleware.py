"""Rate limiting, security headers and request-latency metrics."""
from __future__ import annotations

import hashlib
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window limiter: per signed-in session (or per IP when anonymous), a per-IP
    ceiling, and a strict per-IP limit on auth endpoints. Idle keys are pruned every minute.

    Suitable for a single-process pilot. For multi-process deployments put a
    reverse-proxy limiter (nginx ``limit_req``) or a Redis-backed limiter in front.
    """

    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque] = defaultdict(deque)
        self._last_sweep = time.monotonic()

    def _sweep(self, now: float) -> None:
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        for key in [k for k, q in self.hits.items() if not q or now - q[-1] > 60]:
            del self.hits[key]

    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        if s.environment == "test" or not request.url.path.startswith("/api"):
            return await call_next(request)
        ip = request.client.host if request.client else "unknown"
        is_auth = request.url.path.startswith("/api/auth/") and request.method == "POST"
        now = time.monotonic()
        self._sweep(now)
        if is_auth:
            checks = [(f"{ip}:auth", s.auth_rate_limit_per_minute)]
        else:
            authz = request.headers.get("authorization", "")
            ident = "tok:" + hashlib.sha256(authz.encode()).hexdigest()[:16] if authz else f"ip:{ip}"
            # Per-session limit, plus a per-IP ceiling so rotating fake tokens cannot bypass limiting.
            checks = [(f"{ident}:api", s.rate_limit_per_minute), (f"{ip}:ipcap", s.ip_rate_limit_per_minute)]
        for key, limit in checks:
            q = self.hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                return JSONResponse({"detail": "Too many requests. Please slow down."}, status_code=429,
                                    headers={"Retry-After": "60"})
        for key, _ in checks:
            self.hits[key].append(now)
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if not request.url.path.startswith(("/docs", "/redoc")):
            resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if get_settings().environment == "production":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp


class MetricsMiddleware(BaseHTTPMiddleware):
    """Keeps recent latencies per route group for the admin performance view."""

    samples: dict[str, deque] = defaultdict(lambda: deque(maxlen=500))
    errors: dict[str, int] = defaultdict(int)

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        resp = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        parts = request.url.path.split("/")
        group = "/".join(parts[:3]) if len(parts) > 2 else request.url.path
        self.samples[group].append(ms)
        if resp.status_code >= 500:
            self.errors[group] += 1
        resp.headers["X-Response-Time-ms"] = f"{ms:.1f}"
        return resp

    @classmethod
    def summary(cls) -> dict:
        out = {}
        for group, q in cls.samples.items():
            vals = sorted(q)
            if not vals:
                continue
            out[group] = {
                "count": len(vals),
                "p50_ms": round(vals[len(vals) // 2], 1),
                "p95_ms": round(vals[min(len(vals) - 1, int(len(vals) * 0.95))], 1),
                "max_ms": round(vals[-1], 1),
                "errors_5xx": cls.errors.get(group, 0),
            }
        return out
