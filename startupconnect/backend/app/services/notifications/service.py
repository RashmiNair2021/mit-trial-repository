"""Notifications, reminders, email outbox and the periodic maintenance cycle.

Duplicate prevention: each notification has a deterministic ``dedupe_key``
(unique constraint). Reminder rows are keyed on the *target date*, so when
an official deadline changes the old reminders are cancelled and new ones
are scheduled for the new date.
"""
from __future__ import annotations

import datetime as dt
import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    ApplicationTracking,
    ChatSession,
    EmailOutbox,
    IngestionLog,
    InnovationProfile,
    InnovationProject,
    Notification,
    NotificationPreference,
    Reminder,
    SavedOpportunity,
    Scheme,
    User,
    utcnow,
)

log = logging.getLogger(__name__)

KIND_TO_PREF = {
    "deadline_reminder": "deadline_reminders", "opening_reminder": "window_opening", "custom_reminder": None,
    "new_match": "new_matches", "eligibility_change": "eligibility_changes", "funding_change": "funding_changes",
    "deadline_change": "saved_changes", "window_opening": "window_opening", "saved_change": "saved_changes",
    "missing_documents": "missing_documents", "system": None,
}


def get_prefs(db: Session, user_id: int) -> NotificationPreference:
    p = db.get(NotificationPreference, user_id)
    if p is None:
        p = NotificationPreference(user_id=user_id, deadline_offsets=list(get_settings().reminder_offsets_days))
        db.add(p)
        db.flush()
    return p


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
def send_email(db: Session, to: str, subject: str, body: str) -> EmailOutbox:
    s = get_settings()
    row = EmailOutbox(to_email=to, subject=subject, body=body, status="queued")
    db.add(row)
    db.flush()
    if not s.smtp_host:
        row.status = "logged"  # dev fallback: visible in the admin outbox, not delivered
        log.info("EMAIL (not sent – SMTP not configured) to=%s subject=%s", to, subject)
        return row
    try:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
        msg.set_content(body)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
        row.status, row.sent_at = "sent", utcnow()
    except Exception as e:  # noqa: BLE001
        row.status, row.error = "failed", str(e)[:500]
    return row


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
def notify(db: Session, user_id: int, kind: str, title: str, body: str, dedupe_key: str,
           scheme_id: int | None = None, link: str | None = None, force: bool = False) -> Notification | None:
    prefs = get_prefs(db, user_id)
    pref_field = KIND_TO_PREF.get(kind)
    if not force and pref_field and not getattr(prefs, pref_field, True):
        return None
    if not prefs.in_app and not prefs.email and not force:
        return None
    if db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    n = Notification(user_id=user_id, kind=kind, title=title[:300], body=body, scheme_id=scheme_id, link=link,
                     dedupe_key=dedupe_key[:255])
    try:
        with db.begin_nested():
            db.add(n)
            db.flush()
    except IntegrityError:
        return None
    if prefs.email:
        user = db.get(User, user_id)
        if user and user.is_active:
            row = send_email(db, user.email, f"StartupConnect: {title}",
                             f"{body}\n\n{get_settings().public_base_url}{link or ''}\n\n"
                             "You can change notification preferences in Settings.")
            n.email_status = row.status
    return n


def schedule_reminders(db: Session, user_id: int, scheme: Scheme, offsets: list[int] | None = None,
                       today: dt.date | None = None) -> int:
    today = today or dt.date.today()
    prefs = get_prefs(db, user_id)
    offsets = sorted(set(offsets if offsets is not None else (prefs.deadline_offsets or [])), reverse=True)
    created = 0
    targets = []
    if scheme.closes_at and scheme.closes_at >= today:
        targets.append(("deadline", scheme.closes_at))
    if scheme.opens_at and scheme.opens_at > today:
        targets.append(("opening", scheme.opens_at))
    for kind, target in targets:
        for off in (offsets if kind == "deadline" else [7, 1]):
            remind_on = target - dt.timedelta(days=off)
            if remind_on < today:
                continue
            exists = db.scalar(select(Reminder).where(
                Reminder.user_id == user_id, Reminder.scheme_id == scheme.id, Reminder.kind == kind,
                Reminder.target_date == target, Reminder.offset_days == off))
            if exists:
                if exists.status == "cancelled":
                    exists.status = "scheduled"
                    created += 1
                continue
            db.add(Reminder(user_id=user_id, scheme_id=scheme.id, kind=kind, offset_days=off, target_date=target,
                            remind_on=remind_on))
            created += 1
    db.flush()
    return created


def add_custom_reminder(db: Session, user_id: int, scheme: Scheme, remind_on: dt.date, note: str | None) -> Reminder:
    r = Reminder(user_id=user_id, scheme_id=scheme.id, kind="custom", offset_days=None,
                 target_date=scheme.closes_at or remind_on, remind_on=remind_on, note=(note or "")[:300])
    db.add(r)
    db.flush()
    return r


def reschedule_for_scheme(db: Session, scheme: Scheme) -> int:
    """Cancel reminders pointing at an outdated date and schedule new ones."""
    stale = db.scalars(select(Reminder).where(Reminder.scheme_id == scheme.id, Reminder.status == "scheduled",
                                              Reminder.kind.in_(["deadline", "opening"]))).all()
    affected = set()
    for r in stale:
        current = scheme.closes_at if r.kind == "deadline" else scheme.opens_at
        if r.target_date != current:
            r.status = "cancelled"
            affected.add(r.user_id)
    savers = set(db.scalars(select(SavedOpportunity.user_id).where(SavedOpportunity.scheme_id == scheme.id)))
    n = 0
    for uid in affected | savers:
        n += schedule_reminders(db, uid, scheme)
    return n


def on_scheme_changed(db: Session, scheme: Scheme, old: dict, new: dict, change_types: list[str]) -> int:
    from app.services.search import assess_for_user

    savers = db.scalars(select(SavedOpportunity).where(SavedOpportunity.scheme_id == scheme.id)).all()
    ver = scheme.current_version_id
    sent = 0
    link = f"/schemes/{scheme.id}"
    for sv in savers:
        uid = sv.user_id
        if "deadline" in change_types:
            if notify(db, uid, "deadline_change", f"Deadline updated: {scheme.name}",
                      f"The official application dates changed (closing date: {old.get('closes_at') or 'not set'} "
                      f"→ {new.get('closes_at') or 'not set'}). Your reminders have been updated.",
                      f"deadline_change:{uid}:{scheme.id}:{ver}", scheme.id, link):
                sent += 1
        if "funding" in change_types:
            if notify(db, uid, "funding_change", f"Funding details updated: {scheme.name}",
                      "The verified funding information for this saved opportunity has changed.",
                      f"funding_change:{uid}:{scheme.id}:{ver}", scheme.id, link):
                sent += 1
        if "eligibility" in change_types:
            user = db.get(User, uid)
            a = assess_for_user(db, user, scheme, sv.project_id, persist=False)
            label = {"potentially_eligible": "Potentially eligible", "more_info_needed": "More info needed",
                     "not_eligible": "Not eligible"}[a["status"]]
            if notify(db, uid, "eligibility_change", f"Eligibility update: {scheme.name}",
                      f"The eligibility criteria changed. Your indicator has been refreshed: {label}.",
                      f"eligibility_change:{uid}:{scheme.id}:{ver}", scheme.id, link):
                sent += 1
        other = set(change_types) - {"deadline", "funding", "eligibility"}
        if other:
            if notify(db, uid, "saved_change", f"Saved opportunity updated: {scheme.name}",
                      "Updated after verification: " + ", ".join(sorted(other)) + ".",
                      f"saved_change:{uid}:{scheme.id}:{ver}", scheme.id, link):
                sent += 1
    if "deadline" in change_types:
        reschedule_for_scheme(db, scheme)
    return sent


def notify_new_matches(db: Session, scheme: Scheme, max_users: int = 2000) -> int:
    """Alert users whose active project plausibly matches a newly published scheme."""
    from app.services.eligibility.engine import assess_scheme, build_facts

    sch_sectors = {x.code for x in scheme.sectors}
    sch_stages = {x.code for x in scheme.stages}
    sent = 0
    projects = db.scalars(select(InnovationProject).limit(max_users)).all()
    seen_users = set()
    for p in projects:
        if p.user_id in seen_users:
            continue
        user = db.get(User, p.user_id)
        if not user or not user.is_active or (user.active_project_id and user.active_project_id != p.id):
            continue
        if scheme.is_demo != user.is_demo and scheme.is_demo:
            continue
        psec = {s.code for s in p.sectors}
        if sch_sectors and psec and not (psec & sch_sectors):
            continue
        if sch_stages and p.stage_code and p.stage_code not in sch_stages:
            continue
        profile = db.scalar(select(InnovationProfile).where(InnovationProfile.user_id == p.user_id))
        a = assess_scheme(scheme, build_facts(profile, p), p.available_documents)
        if a["status"] == "not_eligible":
            continue
        seen_users.add(p.user_id)
        if notify(db, p.user_id, "new_match", f"New opportunity matches your profile: {scheme.name}",
                  "A newly verified opportunity matches your sector and stage.",
                  f"new_match:{p.user_id}:{scheme.id}", scheme.id, f"/schemes/{scheme.id}"):
            sent += 1
    return sent


# ---------------------------------------------------------------------------
# Periodic cycle (Celery beat, in-process scheduler, or admin "run now")
# ---------------------------------------------------------------------------
def run_cycle(db: Session, today: dt.date | None = None, archive_after_days: int = 60) -> dict:
    from app.services.schemes import compute_application_status

    today = today or dt.date.today()
    stats = {"status_updates": 0, "window_openings": 0, "archived": 0, "reminders_sent": 0,
             "reminders_cancelled": 0, "document_nudges": 0, "purged": 0}

    # 1. refresh application status; notify savers when a window opens
    for s in db.scalars(select(Scheme).where(Scheme.lifecycle_status == "published")):
        new = compute_application_status(s, today)
        if new != s.application_status:
            old = s.application_status
            s.application_status = new
            stats["status_updates"] += 1
            if old == "upcoming" and new in ("open", "rolling"):
                for uid in db.scalars(select(SavedOpportunity.user_id).where(SavedOpportunity.scheme_id == s.id)):
                    if notify(db, uid, "window_opening", f"Applications now open: {s.name}",
                              "A saved opportunity is now accepting applications on its official portal.",
                              f"window_opening:{uid}:{s.id}:{s.opens_at}", s.id, f"/schemes/{s.id}"):
                        stats["window_openings"] += 1
        # 2. archive long-closed schemes (kept in history, hidden from discovery)
        if s.application_status == "closed" and s.closes_at and (today - s.closes_at).days > archive_after_days:
            s.lifecycle_status = "archived"
            stats["archived"] += 1

    # 3. due reminders
    due = db.scalars(select(Reminder).where(Reminder.status == "scheduled", Reminder.remind_on <= today)).all()
    for r in due:
        s = db.get(Scheme, r.scheme_id)
        if s is None or s.lifecycle_status != "published":
            r.status = "cancelled"
            stats["reminders_cancelled"] += 1
            continue
        if r.kind == "deadline" and s.closes_at != r.target_date:
            r.status = "cancelled"  # deadline changed; a replacement reminder exists
            stats["reminders_cancelled"] += 1
            continue
        if r.kind == "deadline":
            days = (r.target_date - today).days
            title = f"{s.name} closes in {days} day{'s' if days != 1 else ''}"
            body = "Your saved opportunity – apply on the official portal before the deadline."
            kind = "deadline_reminder"
        elif r.kind == "opening":
            title, body, kind = f"{s.name} opens on {r.target_date}", "Get your documents ready.", "opening_reminder"
        else:
            title, body, kind = f"Reminder: {s.name}", r.note or "Your custom reminder.", "custom_reminder"
        notify(db, r.user_id, kind, title, body, f"reminder:{r.id}", s.id, f"/schemes/{s.id}")
        r.status = "sent"
        stats["reminders_sent"] += 1

    # 4. missing-document nudges for tracked applications with a near deadline
    for t in db.scalars(select(ApplicationTracking).where(
            ApplicationTracking.status.in_(["interested", "preparing_documents"]))):
        s = db.get(Scheme, t.scheme_id)
        if not s or not s.closes_at or not (0 <= (s.closes_at - today).days <= 15):
            continue
        proj = db.get(InnovationProject, t.project_id) if t.project_id else None
        have = set(proj.available_documents or []) if proj else set()
        missing = [d.get("name", d.get("code")) for d in (s.required_documents or [])
                   if d.get("mandatory", True) and d.get("code") not in have]
        if missing and notify(db, t.user_id, "missing_documents", f"Documents still needed for {s.name}",
                              "Not yet marked as ready: " + ", ".join(missing),
                              f"missing_docs:{t.user_id}:{s.id}:{s.closes_at}", s.id, "/tracker"):
            stats["document_nudges"] += 1

    # 5. retention purge
    cfg = get_settings()
    now = utcnow()
    stats["purged"] += db.execute(delete(Notification).where(
        Notification.created_at < now - dt.timedelta(days=cfg.retention_notification_days),
        Notification.read_at.is_not(None))).rowcount or 0
    stats["purged"] += db.execute(delete(ChatSession).where(
        ChatSession.created_at < now - dt.timedelta(days=cfg.retention_chat_days))).rowcount or 0
    stats["purged"] += db.execute(delete(IngestionLog).where(
        IngestionLog.started_at < now - dt.timedelta(days=cfg.retention_ingestion_log_days))).rowcount or 0
    db.commit()
    return stats
