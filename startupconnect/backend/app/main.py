"""StartupConnect API – modular monolith entry point."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import activity, admin, assistant, auth, institution, meta, opportunities, profile
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.core.middleware import MetricsMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("startupconnect")


async def _scheduler_loop():
    """Optional in-process scheduler (no Redis/Celery needed on a laptop)."""
    from app.services.ingestion.pipeline import due_sources, run_source
    from app.services.notifications.service import run_cycle

    s = get_settings()
    while True:
        await asyncio.sleep(s.scheduler_interval_minutes * 60)
        db = SessionLocal()
        try:
            log.info("Scheduled cycle: %s", run_cycle(db))
            for src in due_sources(db):
                log.info("Collect %s: %s", src.url, run_source(db, src).get("status"))
        except Exception:  # noqa: BLE001
            log.exception("Scheduled cycle failed")
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.environment != "production":
        init_db()  # dev convenience; production uses Alembic migrations
    task = asyncio.create_task(_scheduler_loop()) if s.enable_inprocess_scheduler else None
    yield
    if task:
        task.cancel()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="StartupConnect API",
        version="1.0.0",
        description="Discover → Qualify → Apply → Grow. StartupConnect provides preliminary eligibility guidance; "
                    "the respective funding authority makes the final eligibility and funding decision.",
        lifespan=lifespan,
    )
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.frontend_origin.split(",")],
                       allow_credentials=False, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        errs = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse({"detail": "Invalid input", "errors": errs}, status_code=422)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    for r in (auth, meta, profile, opportunities, activity, assistant, institution, admin):
        app.include_router(r.router)

    @app.get("/")
    def root():
        return {"name": "StartupConnect API", "docs": "/docs", "health": "/api/meta/health"}

    return app


app = create_app()
