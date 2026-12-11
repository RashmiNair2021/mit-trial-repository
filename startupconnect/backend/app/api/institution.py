"""Institutional dashboard: aggregate, consent-based, small-cell-suppressed analytics."""
from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require, user_permissions
from app.core.vocab import APPLICANT_TYPES, SECTORS, STAGE_NAMES, STAGES, TRACKER_STATUSES
from app.models import (
    ApplicationTracking,
    InnovationProfile,
    InnovationProject,
    Institution,
    SavedOpportunity,
    Scheme,
    User,
)

router = APIRouter(prefix="/api/institution", tags=["institution"])
MIN_CELL = 3  # groups smaller than this are suppressed to protect individuals


def _suppress(counter: Counter, labels: dict | None = None) -> list[dict]:
    out, hidden = [], 0
    for k, v in counter.most_common():
        if v < MIN_CELL:
            hidden += v
        else:
            out.append({"key": k, "label": (labels or {}).get(k, k), "count": v})
    if hidden:
        out.append({"key": "_suppressed", "label": f"Other (groups < {MIN_CELL})", "count": hidden})
    return out


@router.get("/analytics")
def analytics(institution_id: int | None = None, user: User = Depends(require("analytics.institution")),
              db: Session = Depends(get_db)):
    if institution_id and institution_id != user.institution_id and "analytics.system" not in user_permissions(user):
        raise HTTPException(403, "You can only view your own institution")
    iid = institution_id or user.institution_id
    if not iid:
        raise HTTPException(400, "Your account is not linked to an institution")
    inst = db.get(Institution, iid)
    members = db.scalars(select(User).where(User.institution_id == iid, User.is_active.is_(True))).all()
    consenting = [u for u in members if u.consent_institution_analytics and u.role.name == "user"]
    ids = [u.id for u in consenting]
    profiles = db.scalars(select(InnovationProfile).where(InnovationProfile.user_id.in_(ids or [-1]))).all()
    projects = db.scalars(select(InnovationProject).where(InnovationProject.user_id.in_(ids or [-1]))).all()
    apps = db.scalars(select(ApplicationTracking).where(ApplicationTracking.user_id.in_(ids or [-1]))).all()
    saved = db.scalars(select(SavedOpportunity).where(SavedOpportunity.user_id.in_(ids or [-1]))).all()

    by_type = Counter(p.applicant_type or "unspecified" for p in profiles)
    by_sector = Counter(s.code for p in projects for s in p.sectors)
    by_stage = Counter(p.stage_code or "unspecified" for p in projects)
    by_status = Counter(a.status for a in apps)
    scheme_interest = Counter(a.scheme_id for a in apps) + Counter(s.scheme_id for s in saved)
    names = {s.id: s.name for s in db.scalars(select(Scheme).where(Scheme.id.in_(list(scheme_interest) or [-1])))}
    selected = [a for a in apps if a.status == "selected"]
    funding_reported = sum(float(a.reported_outcome_amount or 0) for a in selected)

    return {
        "institution": {"id": inst.id, "name": inst.name} if inst else None,
        "privacy_note": f"Aggregates include only members who consented to institutional analytics. Groups smaller "
                        f"than {MIN_CELL} are combined. No individual projects are shown.",
        "members_total": len(members), "members_consenting": len(consenting),
        "participation": _suppress(by_type, APPLICANT_TYPES),
        "sectors": _suppress(by_sector, {k: v[0] for k, v in SECTORS.items()}),
        "stages": [{"key": s["code"], "label": s["name"],
                    "count": by_stage.get(s["code"], 0) if by_stage.get(s["code"], 0) >= MIN_CELL or
                    by_stage.get(s["code"], 0) == 0 else None} for s in STAGES],
        "applications_by_status": [{"key": st, "label": st.replace("_", " ").title(),
                                    "count": by_status.get(st, 0) if by_status.get(st, 0) >= MIN_CELL or
                                    by_status.get(st, 0) == 0 else None} for st in TRACKER_STATUSES],
        "applications_tracked": len(apps), "opportunities_saved": len(saved),
        "top_opportunities": [{"scheme_id": k, "name": names.get(k, "?"), "interest": v}
                              for k, v in scheme_interest.most_common(8) if v >= MIN_CELL],
        "outcomes": {"selected_reported": len(selected) if len(selected) >= MIN_CELL or not selected else None,
                     "funding_reported_inr": funding_reported if len(selected) >= MIN_CELL else None,
                     "note": "Outcomes are self-reported by users and not verified with funding agencies."},
        "pipeline": [{"stage": STAGE_NAMES[s["code"]], "projects": by_stage.get(s["code"], 0)
                      if by_stage.get(s["code"], 0) >= MIN_CELL or by_stage.get(s["code"], 0) == 0 else None}
                     for s in STAGES],
    }
