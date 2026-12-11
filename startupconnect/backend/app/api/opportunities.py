"""Explore, scheme details, eligibility, comparison, recommendations, dashboard."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_user_optional, user_permissions
from app.models import (
    ApplicationTracking,
    InnovationProject,
    Notification,
    Reminder,
    SavedOpportunity,
    Scheme,
    SchemeDocument,
    SchemeVersion,
    User,
)
from app.schemas import CompareIn
from app.services.assistant import checklist
from app.services.calendar import ics_for_events
from app.services.search import assess_for_user, get_context, search
from app.services.schemes import scheme_to_dict, visible_schemes_stmt

router = APIRouter(prefix="/api", tags=["opportunities"])


def _visible_scheme(db: Session, sid: int, user: User | None) -> Scheme:
    s = db.get(Scheme, sid)
    if s is None:
        raise HTTPException(404, "Opportunity not found")
    is_staff = user is not None and "schemes.manage" in user_permissions(user)
    visible = db.scalar(visible_schemes_stmt().where(Scheme.id == sid).with_only_columns(Scheme.id))
    if not visible and not is_staff:
        raise HTTPException(404, "Opportunity not found")
    return s


def _csv(v: str | None) -> list[str] | None:
    return [x for x in v.split(",") if x] if v else None


@router.get("/schemes")
def explore(
    q: str | None = Query(None, max_length=1000), scope: str | None = None, state: str | None = None,
    applicant_type: str | None = None, sector: str | None = None, funding_type: str | None = None,
    stage: str | None = None, support_type: str | None = None, category: str | None = None,
    min_amount: float | None = None, max_amount: float | None = None, status: str | None = None,
    eligibility_status: str | None = None, deadline_before: dt.date | None = None,
    deadline_after: dt.date | None = None, include_closed: bool = False,
    mode: str = Query("full", pattern="^(full|keyword|vector|hybrid|hybrid_rerank)$"),
    project_id: int | None = None, limit: int = Query(30, ge=1, le=100),
    sort: str = Query("relevance", pattern="^(relevance|deadline|amount|recent)$"),
    user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db),
):
    filters = {"scope": scope, "state": state, "applicant_type": applicant_type, "sector": _csv(sector),
               "funding_type": _csv(funding_type), "stage": _csv(stage), "support_type": _csv(support_type),
               "category": category, "min_amount": min_amount, "max_amount": max_amount, "status": _csv(status),
               "eligibility_status": _csv(eligibility_status), "deadline_before": deadline_before,
               "deadline_after": deadline_after, "include_closed": include_closed}
    res = search(db, user, q, filters, mode=mode, project_id=project_id, limit=limit)
    if sort != "relevance" and mode == "full":
        keyf = {
            "deadline": lambda o: (o["scheme"]["closes_at"] or "9999"),
            "amount": lambda o: -(o["scheme"]["funding_max"] or 0),
            "recent": lambda o: -(o["scheme"]["id"]),
        }[sort]
        res["results"].sort(key=keyf)
    return res


@router.get("/schemes/{sid}")
def scheme_detail(sid: int, project_id: int | None = None, user: User | None = Depends(get_current_user_optional),
                  db: Session = Depends(get_db)):
    s = _visible_scheme(db, sid, user)
    d = scheme_to_dict(s)
    d["documents"] = [{"id": x.id, "title": x.title, "url": x.url, "doc_type": x.doc_type, "is_demo": x.is_demo,
                       "fetched_at": x.fetched_at.isoformat() if x.fetched_at else None}
                      for x in db.scalars(select(SchemeDocument).where(SchemeDocument.scheme_id == sid))]
    d["eligibility"] = assess_for_user(db, user, s, project_id, persist=user is not None)
    if user:
        d["saved"] = bool(db.scalar(select(SavedOpportunity.id).where(SavedOpportunity.user_id == user.id,
                                                                      SavedOpportunity.scheme_id == sid)))
        d["tracking"] = db.scalar(select(ApplicationTracking.status).where(ApplicationTracking.user_id == user.id,
                                                                           ApplicationTracking.scheme_id == sid))
        d["reminders"] = [{"id": r.id, "kind": r.kind, "remind_on": r.remind_on.isoformat(),
                           "offset_days": r.offset_days, "status": r.status, "note": r.note}
                          for r in db.scalars(select(Reminder).where(Reminder.user_id == user.id,
                                                                     Reminder.scheme_id == sid,
                                                                     Reminder.status == "scheduled")
                                              .order_by(Reminder.remind_on))]
    d["version_count"] = db.scalar(select(func.count(SchemeVersion.id)).where(SchemeVersion.scheme_id == sid))
    return d


@router.get("/schemes/{sid}/eligibility")
def scheme_eligibility(sid: int, project_id: int | None = None, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    return assess_for_user(db, user, _visible_scheme(db, sid, user), project_id)


@router.get("/schemes/{sid}/checklist")
def scheme_checklist(sid: int, project_id: int | None = None, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    s = _visible_scheme(db, sid, user)
    return checklist(db, user, s, assess_for_user(db, user, s, project_id, persist=False))


@router.get("/schemes/{sid}/versions")
def scheme_versions(sid: int, user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    _visible_scheme(db, sid, user)
    return [{"id": v.id, "version_no": v.version_no, "created_at": v.created_at.isoformat(),
             "change_summary": v.change_summary} for v in
            db.scalars(select(SchemeVersion).where(SchemeVersion.scheme_id == sid).order_by(SchemeVersion.version_no.desc()))]


@router.get("/schemes/{sid}/ics")
def scheme_ics(sid: int, user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    s = _visible_scheme(db, sid, user)
    events = []
    if s.closes_at:
        events.append({"uid": f"deadline-{s.id}", "date": s.closes_at, "title": f"Deadline: {s.name}",
                       "url": s.official_url})
    if s.opens_at:
        events.append({"uid": f"opens-{s.id}", "date": s.opens_at, "title": f"Opens: {s.name}", "url": s.official_url})
    if not events:
        raise HTTPException(404, "No confirmed dates for this opportunity")
    return Response(ics_for_events(events), media_type="text/calendar",
                    headers={"Content-Disposition": f'attachment; filename="{s.scheme_code}.ics"'})


@router.post("/compare")
def compare(body: CompareIn, user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    out = []
    for sid in dict.fromkeys(body.scheme_ids):
        s = _visible_scheme(db, sid, user)
        d = scheme_to_dict(s)
        d["eligibility"] = assess_for_user(db, user, s, body.project_id, persist=False)
        out.append(d)
    return {"schemes": out}


@router.get("/recommendations")
def recommendations(project_id: int | None = None, limit: int = Query(20, ge=1, le=60),
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return search(db, user, None, {"include_closed": False}, mode="full", project_id=project_id, limit=limit,
                  persist=True)


@router.get("/dashboard")
def dashboard(project_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile, project = get_context(db, user, project_id)
    rec = search(db, user, None, {"include_closed": False}, mode="full", project_id=project.id if project else None,
                 limit=60, log_search=False)
    groups = {"potentially_eligible": [], "more_info_needed": []}
    for o in rec["results"]:
        if o["eligibility"]["status"] in groups:
            groups[o["eligibility"]["status"]].append(o)
    today = dt.date.today()
    saved = db.scalars(select(SavedOpportunity).where(SavedOpportunity.user_id == user.id)
                       .order_by(SavedOpportunity.created_at.desc())).all()
    saved_schemes = [db.get(Scheme, sv.scheme_id) for sv in saved]
    saved_out = [scheme_to_dict(s, brief=True) for s in saved_schemes if s]
    upcoming = sorted([s for s in saved_schemes if s and s.closes_at and s.closes_at >= today],
                      key=lambda s: s.closes_at)
    # also include top matched schemes with near deadlines
    matched_deadlines = [o["scheme"] for o in groups["potentially_eligible"] if o["scheme"]["closes_at"]]
    deadlines = [{**scheme_to_dict(s, brief=True), "days_left": (s.closes_at - today).days, "saved": True}
                 for s in upcoming]
    seen = {d["id"] for d in deadlines}
    for m in sorted(matched_deadlines, key=lambda x: x["closes_at"]):
        if m["id"] not in seen:
            deadlines.append({**m, "days_left": (dt.date.fromisoformat(m["closes_at"]) - today).days, "saved": False})
    deadlines.sort(key=lambda d: d["days_left"])
    recent = db.scalars(visible_schemes_stmt().order_by(Scheme.last_verified_at.desc()).limit(5)).all()
    tracker = dict(db.execute(select(ApplicationTracking.status, func.count()).where(
        ApplicationTracking.user_id == user.id).group_by(ApplicationTracking.status)).all())
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id,
                                                                  Notification.read_at.is_(None)))
    projects = db.scalars(select(InnovationProject).where(InnovationProject.user_id == user.id)).all()
    return {
        "project": {"id": project.id, "title": project.title, "stage_code": project.stage_code,
                    "sectors": [s.code for s in project.sectors], "trl": project.trl} if project else None,
        "projects": [{"id": p.id, "title": p.title} for p in projects],
        "onboarding_completed": bool(profile and profile.onboarding_completed),
        "recommended": rec["results"][:6],
        "potentially_eligible": groups["potentially_eligible"][:10],
        "more_info_needed": groups["more_info_needed"][:10],
        "counts": rec["counts"],
        "deadlines": deadlines[:8],
        "saved": saved_out,
        "saved_summary": {"total": len(saved_out),
                          "open": sum(1 for s in saved_out if s["application_status"] in ("open", "rolling")),
                          "upcoming": sum(1 for s in saved_out if s["application_status"] == "upcoming")},
        "recent": [scheme_to_dict(s, brief=True) for s in recent],
        "tracker": tracker,
        "unread_notifications": unread,
        "facts_used": rec.get("facts_used"),
    }
