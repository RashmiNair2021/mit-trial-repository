"""Vocabularies, health and public statistics."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.vocab import (
    APPLICANT_TYPES,
    CATEGORIES,
    DOCUMENT_TYPES,
    FACT_FIELDS,
    FUNDING_TYPES,
    INDIAN_STATES,
    SECTORS,
    STAGES,
    SUPPORT_TYPES,
    TRACKER_STATUSES,
)
from app.models import FundingOrganisation, Institution, Scheme
from app.services.eligibility.engine import DISCLAIMER, ENGINE_VERSION
from app.services.llm.provider import get_embedder, get_llm
from app.services.schemes import visible_schemes_stmt

router = APIRouter(prefix="/api/meta", tags=["meta"])


@router.get("/vocab")
def vocab(db: Session = Depends(get_db)):
    return {
        "applicant_types": [{"code": k, "label": v} for k, v in APPLICANT_TYPES.items()],
        "sectors": [{"code": k, "label": v[0]} for k, v in SECTORS.items()],
        "stages": [{"code": s["code"], "label": s["name"], "order": s["order"], "trl_min": s["trl"][0],
                    "trl_max": s["trl"][1], "support": s["support"], "description": s["description"]} for s in STAGES],
        "support_types": [{"code": k, "label": v} for k, v in SUPPORT_TYPES.items()],
        "funding_types": [{"code": k, "label": v} for k, v in FUNDING_TYPES.items()],
        "categories": [{"code": k, "label": v} for k, v in CATEGORIES.items()],
        "states": INDIAN_STATES,
        "documents": [{"code": k, "label": v} for k, v in DOCUMENT_TYPES.items()],
        "facts": [{"code": k, **{x: v.get(x) for x in ("label", "type", "question", "options")}}
                  for k, v in FACT_FIELDS.items()],
        "tracker_statuses": TRACKER_STATUSES,
        "institutions": [{"id": i.id, "name": i.name} for i in db.scalars(select(Institution).order_by(Institution.name))],
        "disclaimer": DISCLAIMER,
        "data_mode": get_settings().data_mode,
    }


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    llm = get_llm()
    emb = get_embedder()
    s = get_settings()
    return {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "error",
            "database_backend": "sqlite" if s.is_sqlite else "postgresql",
            "llm": {"provider": llm.name, "model": s.llm_model, "available": llm.available(),
                    "note": None if llm.available() else "LLM offline – search and eligibility still work; the "
                                                         "assistant answers from verified records."},
            "embeddings": {"model": emb.name, "fallback": emb.name.startswith("hash")},
            "eligibility_engine": ENGINE_VERSION, "data_mode": s.data_mode}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    vis = visible_schemes_stmt().subquery()
    by_scope = dict(db.execute(select(vis.c.geographic_scope, func.count()).group_by(vis.c.geographic_scope)).all())
    open_n = db.scalar(select(func.count()).select_from(vis).where(vis.c.application_status.in_(["open", "rolling"])))
    return {"schemes": sum(by_scope.values()), "by_scope": by_scope, "open_now": open_n,
            "organisations": db.scalar(select(func.count(FundingOrganisation.id))),
            "demo_schemes": db.scalar(select(func.count()).select_from(vis).where(vis.c.is_demo.is_(True))),
            "data_mode": get_settings().data_mode,
            "latest_verified": max((s.last_verified_at for s in db.scalars(visible_schemes_stmt()) if s.last_verified_at),
                                   default=None)}
