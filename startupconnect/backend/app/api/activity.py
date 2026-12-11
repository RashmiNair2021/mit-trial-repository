"""Saved opportunities, reminders, calendar, application tracker, notifications,
feedback and privacy (data export / account deletion / consent)."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import client_ip, get_current_user
from app.core.security import verify_password
from app.models import (
    ApplicationTracking,
    AuditLog,
    ChatSession,
    EligibilityAssessment,
    Feedback,
    InnovationProfile,
    InnovationProject,
    Notification,
    NotificationPreference,
    Recommendation,
    Reminder,
    SavedOpportunity,
    Scheme,
    SearchLog,
    User,
    utcnow,
)
from app.schemas import ConsentIn, DeleteAccountIn, FeedbackIn, PrefsIn, ReminderIn, SaveIn, TrackerIn, TrackerUpdate
from app.services.audit import audit
from app.services.calendar import ics_for_events
from app.services.notifications.service import add_custom_reminder, get_prefs, schedule_reminders
from app.services.schemes import scheme_to_dict, visible_schemes_stmt

router = APIRouter(prefix="/api", tags=["activity"])


def _scheme(db: Session, sid: int) -> Scheme:
    s = db.scalar(visible_schemes_stmt().where(Scheme.id == sid))
    if not s:
        raise HTTPException(404, "Opportunity not found")
    return s


# ------------------------------------------------------------------ saved
@router.get("/saved")
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = []
    for sv in db.scalars(select(SavedOpportunity).where(SavedOpportunity.user_id == user.id)
                         .order_by(SavedOpportunity.created_at.desc())):
        s = db.get(Scheme, sv.scheme_id)
        if s:
            out.append({"id": sv.id, "notes": sv.notes, "project_id": sv.project_id,
                        "saved_at": sv.created_at.isoformat(), "scheme": scheme_to_dict(s, brief=True)})
    return out


@router.post("/saved", status_code=201)
def save(body: SaveIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _scheme(db, body.scheme_id)
    sv = db.scalar(select(SavedOpportunity).where(SavedOpportunity.user_id == user.id,
                                                  SavedOpportunity.scheme_id == s.id))
    if not sv:
        sv = SavedOpportunity(user_id=user.id, scheme_id=s.id, project_id=body.project_id or user.active_project_id,
                              notes=body.notes)
        db.add(sv)
    n = schedule_reminders(db, user.id, s) if body.set_reminders else 0
    db.commit()
    return {"id": sv.id, "scheme_id": s.id, "reminders_scheduled": n}


@router.delete("/saved/{scheme_id}")
def unsave(scheme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(SavedOpportunity).where(SavedOpportunity.user_id == user.id,
                                              SavedOpportunity.scheme_id == scheme_id))
    for r in db.scalars(select(Reminder).where(Reminder.user_id == user.id, Reminder.scheme_id == scheme_id,
                                               Reminder.status == "scheduled", Reminder.kind != "custom")):
        r.status = "cancelled"
    db.commit()
    return {"removed": scheme_id}


# ------------------------------------------------------------------ reminders
def _rem_out(r: Reminder, s: Scheme | None) -> dict:
    return {"id": r.id, "scheme_id": r.scheme_id, "scheme_name": s.name if s else None, "kind": r.kind,
            "offset_days": r.offset_days, "target_date": r.target_date.isoformat(),
            "remind_on": r.remind_on.isoformat(), "status": r.status, "note": r.note}


@router.get("/reminders")
def list_reminders(include_past: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Reminder).where(Reminder.user_id == user.id).order_by(Reminder.remind_on)
    if not include_past:
        stmt = stmt.where(Reminder.status == "scheduled")
    return [_rem_out(r, db.get(Scheme, r.scheme_id)) for r in db.scalars(stmt)]


@router.post("/reminders", status_code=201)
def create_reminder(body: ReminderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _scheme(db, body.scheme_id)
    if body.remind_on:
        if body.remind_on < dt.date.today():
            raise HTTPException(400, "Reminder date must be today or later")
        r = add_custom_reminder(db, user.id, s, body.remind_on, body.note)
        db.commit()
        return {"created": 1, "reminder": _rem_out(r, s)}
    if not s.closes_at and not s.opens_at:
        raise HTTPException(400, "This opportunity has no confirmed dates; set a custom reminder date instead")
    n = schedule_reminders(db, user.id, s, body.offsets)
    db.commit()
    return {"created": n}


@router.delete("/reminders/{rid}")
def delete_reminder(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Reminder, rid)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Reminder not found")
    r.status = "cancelled"
    db.commit()
    return {"cancelled": rid}


# ------------------------------------------------------------------ calendar
def _calendar_events(db: Session, user: User, start: dt.date, end: dt.date, scope: str) -> list[dict]:
    saved_ids = set(db.scalars(select(SavedOpportunity.scheme_id).where(SavedOpportunity.user_id == user.id)))
    stmt = visible_schemes_stmt()
    if scope == "saved":
        stmt = stmt.where(Scheme.id.in_(saved_ids or {-1}))
    events = []
    for s in db.scalars(stmt):
        if s.closes_at and start <= s.closes_at <= end:
            events.append({"id": f"deadline-{s.id}", "type": "deadline", "date": s.closes_at.isoformat(),
                           "title": f"Deadline: {s.name}", "scheme_id": s.id, "saved": s.id in saved_ids,
                           "is_demo": s.is_demo, "url": s.official_url})
        if s.opens_at and start <= s.opens_at <= end:
            events.append({"id": f"opens-{s.id}", "type": "opening", "date": s.opens_at.isoformat(),
                           "title": f"Opens: {s.name}", "scheme_id": s.id, "saved": s.id in saved_ids,
                           "is_demo": s.is_demo, "url": s.official_url})
    for r in db.scalars(select(Reminder).where(Reminder.user_id == user.id, Reminder.status == "scheduled",
                                               Reminder.remind_on >= start, Reminder.remind_on <= end)):
        s = db.get(Scheme, r.scheme_id)
        label = r.note or (f"{r.offset_days} days before deadline" if r.kind == "deadline" else r.kind)
        events.append({"id": f"reminder-{r.id}", "type": "reminder", "date": r.remind_on.isoformat(),
                       "title": f"Reminder: {s.name if s else ''} ({label})", "scheme_id": r.scheme_id,
                       "saved": True, "is_demo": bool(s and s.is_demo), "reminder_id": r.id})
    return sorted(events, key=lambda e: e["date"])


@router.get("/calendar/events")
def calendar_events(start: dt.date | None = None, end: dt.date | None = None,
                    scope: str = Query("saved", pattern="^(saved|all)$"),
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    start = start or dt.date.today().replace(day=1)
    end = end or start + dt.timedelta(days=62)
    if (end - start).days > 400:
        raise HTTPException(400, "Range too large")
    return _calendar_events(db, user, start, end, scope)


@router.get("/calendar/export.ics")
def calendar_export(scope: str = Query("saved", pattern="^(saved|all)$"), user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    today = dt.date.today()
    evs = [e for e in _calendar_events(db, user, today - dt.timedelta(days=7), today + dt.timedelta(days=365), scope)
           if e["type"] != "reminder"]
    prefs = get_prefs(db, user.id)
    ics = ics_for_events([{"uid": e["id"], "date": dt.date.fromisoformat(e["date"]), "title": e["title"],
                           "url": e.get("url"),
                           "alarm_days": (min(prefs.deadline_offsets) if e["type"] == "deadline"
                                          and prefs.deadline_offsets else None)} for e in evs])
    return Response(ics, media_type="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="startupconnect-deadlines.ics"'})


# ------------------------------------------------------------------ tracker
def _track_out(t: ApplicationTracking, s: Scheme | None) -> dict:
    return {"id": t.id, "scheme": scheme_to_dict(s, brief=True) if s else None, "project_id": t.project_id,
            "status": t.status, "notes": t.notes, "applied_on": t.applied_on.isoformat() if t.applied_on else None,
            "reported_outcome_amount": float(t.reported_outcome_amount) if t.reported_outcome_amount else None,
            "history": t.history or [], "source": t.source,
            "source_note": "Status is entered by you. StartupConnect does not receive status updates from funding "
                           "agencies.", "updated_at": t.updated_at.isoformat() if t.updated_at else None}


@router.get("/applications")
def list_applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_track_out(t, db.get(Scheme, t.scheme_id)) for t in
            db.scalars(select(ApplicationTracking).where(ApplicationTracking.user_id == user.id)
                       .order_by(ApplicationTracking.updated_at.desc()))]


@router.post("/applications", status_code=201)
def create_application(body: TrackerIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(Scheme, body.scheme_id)
    if not s:
        raise HTTPException(404, "Opportunity not found")
    t = db.scalar(select(ApplicationTracking).where(ApplicationTracking.user_id == user.id,
                                                    ApplicationTracking.scheme_id == s.id))
    if t:
        raise HTTPException(409, "You are already tracking this opportunity")
    t = ApplicationTracking(user_id=user.id, scheme_id=s.id, project_id=body.project_id or user.active_project_id,
                            status=body.status, notes=body.notes, applied_on=body.applied_on,
                            reported_outcome_amount=body.reported_outcome_amount,
                            history=[{"status": body.status, "at": utcnow().isoformat()}])
    db.add(t)
    db.commit()
    return _track_out(t, s)


@router.patch("/applications/{tid}")
def update_application(tid: int, body: TrackerUpdate, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    t = db.get(ApplicationTracking, tid)
    if not t or t.user_id != user.id:
        raise HTTPException(404, "Not found")
    data = body.model_dump(exclude_unset=True)
    if "status" in data and data["status"] != t.status:
        t.history = [*(t.history or []), {"status": data["status"], "at": utcnow().isoformat()}]
    for k, v in data.items():
        setattr(t, k, v)
    db.commit()
    return _track_out(t, db.get(Scheme, t.scheme_id))


@router.delete("/applications/{tid}")
def delete_application(tid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    t = db.get(ApplicationTracking, tid)
    if not t or t.user_id != user.id:
        raise HTTPException(404, "Not found")
    db.delete(t)
    db.commit()
    return {"deleted": tid}


# ------------------------------------------------------------------ notifications
@router.get("/notifications")
def list_notifications(unread_only: bool = False, limit: int = Query(50, le=200),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(limit)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "scheme_id": n.scheme_id, "link": n.link,
             "read": n.read_at is not None, "created_at": n.created_at.isoformat(), "email_status": n.email_status}
            for n in db.scalars(stmt)]


@router.post("/notifications/{nid}/read")
def mark_read(nid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Not found")
    n.read_at = n.read_at or utcnow()
    db.commit()
    return {"read": nid}


@router.post("/notifications/read-all")
def mark_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()
    return {"ok": True}


def _prefs_out(p: NotificationPreference) -> dict:
    return {k: getattr(p, k) for k in ("in_app", "email", "deadline_offsets", "deadline_reminders", "new_matches",
                                       "eligibility_changes", "funding_changes", "window_opening", "saved_changes",
                                       "missing_documents")}


@router.get("/notification-preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = get_prefs(db, user.id)
    db.commit()
    return _prefs_out(p)


@router.put("/notification-preferences")
def put_preferences(body: PrefsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = get_prefs(db, user.id)
    data = body.model_dump(exclude_unset=True)
    offsets_changed = "deadline_offsets" in data and sorted(data["deadline_offsets"]) != sorted(p.deadline_offsets or [])
    for k, v in data.items():
        setattr(p, k, sorted(set(v), reverse=True) if k == "deadline_offsets" else v)
    if offsets_changed:  # rebuild future deadline reminders with the new offsets
        for r in db.scalars(select(Reminder).where(Reminder.user_id == user.id, Reminder.status == "scheduled",
                                                   Reminder.kind == "deadline")):
            r.status = "cancelled"
        db.flush()
        for sid in db.scalars(select(SavedOpportunity.scheme_id).where(SavedOpportunity.user_id == user.id)):
            if (s := db.get(Scheme, sid)) is not None:
                schedule_reminders(db, user.id, s)
    db.commit()
    return _prefs_out(p)


# ------------------------------------------------------------------ feedback (pilot)
@router.post("/feedback", status_code=201)
def feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(Feedback(user_id=user.id, **body.model_dump()))
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ privacy
@router.put("/privacy/consent")
def update_consent(body: ConsentIn, request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if body.external_llm is not None:
        user.consent_external_llm = body.external_llm
    if body.institution_analytics is not None:
        user.consent_institution_analytics = body.institution_analytics
    audit(db, user.id, "privacy.consent_updated", "user", user.id, body.model_dump(exclude_unset=True),
          ip=client_ip(request))
    db.commit()
    return {"external_llm": user.consent_external_llm, "institution_analytics": user.consent_institution_analytics}


@router.get("/privacy/export")
def export_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Machine-readable copy of all personal data held about the user."""
    from app.api.profile import profile_out, project_out

    def rows(model, *cols):
        return [{c: (v.isoformat() if hasattr(v, "isoformat") else (float(v) if hasattr(v, "as_integer_ratio")
                                                                     and not isinstance(v, (int, bool)) else v))
                 for c in cols for v in [getattr(r, c)]}
                for r in db.scalars(select(model).where(model.user_id == user.id))]

    sessions = db.scalars(select(ChatSession).where(ChatSession.user_id == user.id)).all()
    audit(db, user.id, "privacy.data_exported", "user", user.id)
    db.commit()
    return {
        "exported_at": utcnow().isoformat(),
        "account": {"email": user.email, "full_name": user.full_name, "role": user.role.name,
                    "created_at": user.created_at.isoformat(), "consent_version": user.consent_version,
                    "consent_external_llm": user.consent_external_llm,
                    "consent_institution_analytics": user.consent_institution_analytics},
        "profile": profile_out(db.scalar(select(InnovationProfile).where(InnovationProfile.user_id == user.id))),
        "projects": [project_out(p) for p in db.scalars(select(InnovationProject).where(InnovationProject.user_id == user.id))],
        "saved": rows(SavedOpportunity, "scheme_id", "notes", "created_at"),
        "reminders": rows(Reminder, "scheme_id", "kind", "remind_on", "status", "note"),
        "applications": rows(ApplicationTracking, "scheme_id", "status", "notes", "applied_on", "history"),
        "notifications": rows(Notification, "kind", "title", "created_at", "read_at"),
        "feedback": rows(Feedback, "kind", "rating", "comment", "created_at"),
        "searches": rows(SearchLog, "query", "filters", "created_at"),
        "chat_sessions": [{"title": s.title, "created_at": s.created_at.isoformat(),
                           "messages": [{"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()}
                                        for m in s.messages]} for s in sessions],
    }


@router.post("/privacy/delete-account")
def delete_account(body: DeleteAccountIn, request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(400, "Password is incorrect")
    uid = user.id
    # Records that reference the user are removed; audit entries keep the action but not the identity.
    for model in (SearchLog, Feedback):
        db.execute(delete(model).where(model.user_id == uid))
    for model in (Recommendation, EligibilityAssessment):
        db.execute(delete(model).where(model.user_id == uid))
    for a in db.scalars(select(AuditLog).where(AuditLog.actor_id == uid)):
        a.actor_id, a.ip_address = None, None
    user.active_project_id = None
    db.flush()
    db.add(AuditLog(actor_id=None, action="privacy.account_deleted", entity_type="user", entity_id="[deleted]",
                    details={}, ip_address=None))
    db.delete(user)
    db.commit()
    return {"message": "Your account and personal data have been deleted."}
