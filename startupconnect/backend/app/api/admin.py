"""Administrative console API (reviewers and administrators)."""
from __future__ import annotations

import datetime as dt
from collections import Counter

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import client_ip, require
from app.core.middleware import MetricsMiddleware
from app.models import (
    AuditLog,
    EmailOutbox,
    Feedback,
    FundingOrganisation,
    IngestionLog,
    Notification,
    Reminder,
    Role,
    Scheme,
    SchemeSourceEvidence,
    SchemeVersion,
    SearchLog,
    SourceRegistry,
    SystemSetting,
    User,
    VerificationRequest,
    utcnow,
)
from app.schemas import OrganisationIn, ReviewIn, RuleTestIn, SchemeIn, SourceIn, UserAdminIn, WeightsIn
from app.services.audit import audit
from app.services.eligibility.engine import assess, detect_conflicts, validate_expression
from app.services.ingestion.fetch import robots_allowed
from app.services.ingestion.pipeline import approve_request, due_sources, ingest_content, reject_request, run_source
from app.services.llm.provider import get_embedder, get_llm
from app.services.notifications.service import run_cycle
from app.services.recommendation.ranker import DEFAULT_WEIGHTS, WEIGHT_LABELS, get_weights
from app.services.retrieval.indexer import reindex_all
from app.services.schemes import apply_payload, next_scheme_code, scheme_to_dict, snapshot, diff_snapshots

router = APIRouter(prefix="/api/admin", tags=["admin"])
ALLOWED_UPLOAD = {".pdf": "application/pdf", ".html": "text/html", ".htm": "text/html", ".txt": "text/plain",
                  ".md": "text/plain", ".json": "application/json"}


def _jsonable(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, (dt.date, dt.datetime)):
            out[k] = v.isoformat()
        elif isinstance(v, list):
            out[k] = [x.model_dump() if hasattr(x, "model_dump") else x for x in v]
        else:
            out[k] = v
    return out


def _rules_with_evidence(db: Session, scheme_id: int, rules: list) -> list[dict]:
    """Validate rules, store new evidence quotes, return payload rules."""
    out, errors = [], []
    for r in rules:
        r = r.model_dump() if hasattr(r, "model_dump") else dict(r)
        errs = validate_expression(r["expression"])
        if errs:
            errors.append(f"{r['rule_key']}: {'; '.join(errs)}")
        ev_id = r.get("evidence_id")
        if r.get("evidence_quote"):
            ev = SchemeSourceEvidence(scheme_id=scheme_id, field_name=f"rule:{r['rule_key']}",
                                      quote=r["evidence_quote"], url=r.get("evidence_url"))
            db.add(ev)
            db.flush()
            ev_id = ev.id
        out.append({k: r[k] for k in ("rule_key", "label", "mandatory", "kind", "expression")} | {"evidence_id": ev_id})
    if errors:
        raise HTTPException(422, {"message": "Invalid eligibility rules", "errors": errors})
    if len({r["rule_key"] for r in out}) != len(out):
        raise HTTPException(422, "Rule keys must be unique")
    return out


# ---------------------------------------------------------------- schemes
@router.get("/schemes")
def list_schemes(q: str | None = None, lifecycle: str | None = None, verification: str | None = None,
                 include_demo: bool = True, user: User = Depends(require("schemes.manage")),
                 db: Session = Depends(get_db)):
    stmt = select(Scheme).order_by(Scheme.updated_at.desc())
    if lifecycle:
        stmt = stmt.where(Scheme.lifecycle_status == lifecycle)
    if verification:
        stmt = stmt.where(Scheme.verification_status == verification)
    if not include_demo:
        stmt = stmt.where(Scheme.is_demo.is_(False))
    rows = db.scalars(stmt).all()
    if q:
        rows = [s for s in rows if q.lower() in s.name.lower() or q.lower() in s.scheme_code.lower()]
    out = []
    for s in rows:
        d = scheme_to_dict(s, brief=True)
        d["conflicts"] = detect_conflicts([{"rule_key": r.rule_key, "mandatory": r.mandatory, "kind": r.kind,
                                            "expression": r.expression} for r in s.rules])
        d["rule_count"] = len(s.rules)
        d["pending_requests"] = db.scalar(select(func.count(VerificationRequest.id)).where(
            VerificationRequest.scheme_id == s.id, VerificationRequest.status == "pending"))
        out.append(d)
    return out


@router.get("/schemes/{sid}")
def get_scheme(sid: int, user: User = Depends(require("schemes.manage")), db: Session = Depends(get_db)):
    s = db.get(Scheme, sid)
    if not s:
        raise HTTPException(404, "Not found")
    d = scheme_to_dict(s)
    d["conflicts"] = detect_conflicts([{"rule_key": r.rule_key, "mandatory": r.mandatory, "kind": r.kind,
                                        "expression": r.expression} for r in s.rules])
    d["versions"] = [{"id": v.id, "version_no": v.version_no, "created_at": v.created_at.isoformat(),
                      "change_summary": v.change_summary} for v in
                     db.scalars(select(SchemeVersion).where(SchemeVersion.scheme_id == sid)
                                .order_by(SchemeVersion.version_no.desc()))]
    d["evidence"] = [{"id": e.id, "field": e.field_name, "quote": e.quote, "url": e.url, "page": e.page}
                     for e in db.scalars(select(SchemeSourceEvidence).where(SchemeSourceEvidence.scheme_id == sid))]
    return d


@router.post("/schemes", status_code=201)
def create_scheme(body: SchemeIn, request: Request, user: User = Depends(require("schemes.manage")),
                  db: Session = Depends(get_db)):
    """Manual data entry: creates a *draft* that must go through the review queue."""
    if not body.name:
        raise HTTPException(422, "Name is required")
    s = Scheme(scheme_code=next_scheme_code(db), name=body.name, lifecycle_status="draft",
               verification_status="unverified")
    db.add(s)
    db.flush()
    data = _jsonable(body.model_dump(exclude_unset=True, exclude={"rules"}))
    if body.rules is not None:
        data["rules"] = _rules_with_evidence(db, s.id, body.rules)
    apply_payload(db, s, data)
    audit(db, user.id, "scheme.created", "scheme", s.id, {"name": s.name}, ip=client_ip(request))
    db.commit()
    return scheme_to_dict(s)


@router.put("/schemes/{sid}")
def update_scheme(sid: int, body: SchemeIn, request: Request, user: User = Depends(require("schemes.manage")),
                  db: Session = Depends(get_db)):
    """Drafts are edited in place. Edits to published schemes become a verification request."""
    s = db.get(Scheme, sid)
    if not s:
        raise HTTPException(404, "Not found")
    data = _jsonable(body.model_dump(exclude_unset=True, exclude={"rules"}))
    if body.rules is not None:
        data["rules"] = _rules_with_evidence(db, s.id, body.rules)
    if s.lifecycle_status == "draft":
        apply_payload(db, s, data)
        audit(db, user.id, "scheme.draft_updated", "scheme", s.id, {"fields": sorted(data)}, ip=client_ip(request))
        db.commit()
        return {"scheme": scheme_to_dict(s), "verification_request_id": None}
    current = snapshot(s)
    proposed_view = {**current, **{k: v for k, v in data.items() if k in current}}
    diff, types = diff_snapshots(current, proposed_view)
    if "rules" in data:
        types = sorted(set(types) | {"eligibility"})
        diff["rules"] = {"new": data["rules"]}
    vr = VerificationRequest(scheme_id=s.id, request_type="update", proposed=data, diff=diff, change_types=types,
                             extraction_method="manual_edit", status="pending",
                             warnings=detect_conflicts(data.get("rules", [])))
    db.add(vr)
    audit(db, user.id, "scheme.update_proposed", "scheme", s.id, {"change_types": types}, ip=client_ip(request))
    db.commit()
    return {"scheme": scheme_to_dict(s), "verification_request_id": vr.id,
            "message": "Changes to a published scheme are queued for review before publication."}


@router.post("/schemes/{sid}/submit")
def submit_for_review(sid: int, user: User = Depends(require("schemes.manage")), db: Session = Depends(get_db)):
    s = db.get(Scheme, sid)
    if not s or s.lifecycle_status != "draft":
        raise HTTPException(400, "Only drafts can be submitted")
    payload = {**snapshot(s), "rules": [{"rule_key": r.rule_key, "label": r.label, "mandatory": r.mandatory,
                                         "kind": r.kind, "expression": r.expression, "evidence_id": r.evidence_id}
                                        for r in s.rules]}
    payload.pop("application_status", None)
    vr = VerificationRequest(scheme_id=s.id, request_type="manual", proposed=payload, extraction_method="manual_entry",
                             warnings=detect_conflicts(payload["rules"]) + ([] if s.official_url else
                                                                            ["Official URL is missing"]))
    s.lifecycle_status = "pending_review"
    db.add(vr)
    audit(db, user.id, "scheme.submitted", "scheme", s.id)
    db.commit()
    return {"verification_request_id": vr.id}


@router.post("/schemes/{sid}/{action}")
def scheme_action(sid: int, action: str, request: Request, user: User = Depends(require("schemes.verify")),
                  db: Session = Depends(get_db)):
    s = db.get(Scheme, sid)
    if not s:
        raise HTTPException(404, "Not found")
    if action == "archive":
        s.lifecycle_status = "archived"
    elif action == "retire":
        s.lifecycle_status, s.application_status = "retired", "closed"
    elif action == "reverify":
        s.verification_status = "needs_reverification"
        db.add(VerificationRequest(scheme_id=s.id, request_type="reverify", proposed={}, status="pending",
                                   extraction_method="manual",
                                   warnings=["Re-check the official source and confirm every field."]))
    elif action == "restore" and s.lifecycle_status in ("archived",):
        s.lifecycle_status = "published"
    else:
        raise HTTPException(400, "Unknown action")
    audit(db, user.id, f"scheme.{action}", "scheme", s.id, ip=client_ip(request))
    db.commit()
    return scheme_to_dict(s, brief=True)


@router.post("/rules/test")
def test_rules(body: RuleTestIn, user: User = Depends(require("schemes.manage"))):
    """Rule editor preview: validate, detect conflicts, and evaluate against sample facts."""
    rules = [r.model_dump() for r in body.rules]
    errors = {r["rule_key"]: validate_expression(r["expression"]) for r in rules}
    errors = {k: v for k, v in errors.items() if v}
    if errors:
        return {"valid": False, "errors": errors}
    return {"valid": True, "conflicts": detect_conflicts(rules),
            "assessment": assess(rules, body.facts)}


# ---------------------------------------------------------------- organisations & sources
@router.get("/organisations")
def organisations(user: User = Depends(require("schemes.manage")), db: Session = Depends(get_db)):
    return [{"id": o.id, "name": o.name, "short_name": o.short_name, "org_type": o.org_type, "level": o.level,
             "state": o.state, "website_url": o.website_url, "verification_status": o.verification_status,
             "is_demo": o.is_demo} for o in db.scalars(select(FundingOrganisation).order_by(FundingOrganisation.name))]


@router.post("/organisations", status_code=201)
def create_org(body: OrganisationIn, user: User = Depends(require("sources.manage")), db: Session = Depends(get_db)):
    if db.scalar(select(FundingOrganisation.id).where(FundingOrganisation.name == body.name)):
        raise HTTPException(409, "Organisation exists")
    o = FundingOrganisation(**body.model_dump())
    db.add(o)
    audit(db, user.id, "organisation.created", "organisation", None, {"name": body.name})
    db.commit()
    return {"id": o.id}


@router.put("/organisations/{oid}")
def update_org(oid: int, body: OrganisationIn, user: User = Depends(require("sources.manage")),
               db: Session = Depends(get_db)):
    o = db.get(FundingOrganisation, oid)
    if not o:
        raise HTTPException(404, "Not found")
    for k, v in body.model_dump().items():
        setattr(o, k, v)
    audit(db, user.id, "organisation.updated", "organisation", oid)
    db.commit()
    return {"id": o.id}


def _source_out(s: SourceRegistry) -> dict:
    return {"id": s.id, "name": s.name, "url": s.url, "organisation": s.organisation.name if s.organisation else None,
            "organisation_id": s.organisation_id, "source_type": s.source_type, "level": s.level,
            "crawl_frequency_hours": s.crawl_frequency_hours, "active": s.active,
            "verification_status": s.verification_status, "robots_allowed": s.robots_allowed,
            "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
            "last_status": s.last_status, "terms_notes": s.terms_notes, "notes": s.notes, "is_demo": s.is_demo}


@router.get("/sources")
def list_sources(user: User = Depends(require("sources.manage")), db: Session = Depends(get_db)):
    return [_source_out(s) for s in db.scalars(select(SourceRegistry).order_by(SourceRegistry.name))]


@router.post("/sources", status_code=201)
def create_source(body: SourceIn, user: User = Depends(require("sources.manage")), db: Session = Depends(get_db)):
    if body.active and body.verification_status != "verified":
        raise HTTPException(400, "Verify the source (URL, terms of use) before activating automated collection")
    s = SourceRegistry(**body.model_dump())
    db.add(s)
    db.flush()
    audit(db, user.id, "source.created", "source", s.id, {"url": s.url})
    db.commit()
    return _source_out(s)


@router.put("/sources/{sid}")
def update_source(sid: int, body: SourceIn, user: User = Depends(require("sources.manage")),
                  db: Session = Depends(get_db)):
    s = db.get(SourceRegistry, sid)
    if not s:
        raise HTTPException(404, "Not found")
    if body.active and body.verification_status != "verified":
        raise HTTPException(400, "Verify the source (URL, terms of use) before activating automated collection")
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    audit(db, user.id, "source.updated", "source", s.id, body.model_dump())
    db.commit()
    return _source_out(s)


@router.post("/sources/{sid}/check-robots")
def check_robots(sid: int, user: User = Depends(require("sources.manage")), db: Session = Depends(get_db)):
    s = db.get(SourceRegistry, sid)
    if not s:
        raise HTTPException(404, "Not found")
    s.robots_allowed = robots_allowed(s.url)
    db.commit()
    return {"robots_allowed": s.robots_allowed,
            "note": "False also means robots.txt could not be read; collection stays disabled in that case."}


@router.post("/sources/{sid}/run")
def run_source_now(sid: int, use_llm: bool = True, user: User = Depends(require("ingestion.run")),
                   db: Session = Depends(get_db)):
    s = db.get(SourceRegistry, sid)
    if not s:
        raise HTTPException(404, "Not found")
    if s.verification_status != "verified":
        raise HTTPException(400, "Only verified sources can be collected automatically")
    return run_source(db, s, user.id, use_llm=use_llm)


@router.post("/documents/upload")
async def upload_document(request: Request, file: UploadFile = File(...), source_id: int | None = Form(None),
                          scheme_id: int | None = Form(None), source_url: str | None = Form(None),
                          use_llm: bool = Form(True), user: User = Depends(require("ingestion.run")),
                          db: Session = Depends(get_db)):
    """Manual upload fallback for sources that cannot be collected automatically."""
    name = (file.filename or "").lower()
    ext = next((e for e in ALLOWED_UPLOAD if name.endswith(e)), None)
    if not ext:
        raise HTTPException(415, "Allowed file types: PDF, HTML, TXT, MD, JSON")
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, f"File exceeds {get_settings().max_upload_mb} MB")
    if not content:
        raise HTTPException(400, "Empty file")
    if ext == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(415, "File content is not a valid PDF")
    if ext != ".pdf" and content.startswith((b"MZ", b"\x7fELF", b"PK\x03\x04")):
        raise HTTPException(415, "Executable or archive content is not allowed")
    if source_url and not source_url.startswith(("http://", "https://")):
        raise HTTPException(422, "Source URL must start with http(s)://")
    src = db.get(SourceRegistry, source_id) if source_id else None
    out = ingest_content(db, content, source=src, url=source_url, filename=file.filename,
                         declared_mime=ALLOWED_UPLOAD[ext], scheme_id=scheme_id, actor_id=user.id, use_llm=use_llm)
    audit(db, user.id, "document.uploaded", "document", out.get("document_id"), {"filename": file.filename},
          ip=client_ip(request))
    db.commit()
    return out


# ---------------------------------------------------------------- review queue
def _vr_out(db: Session, v: VerificationRequest, full: bool = False) -> dict:
    s = db.get(Scheme, v.scheme_id) if v.scheme_id else None
    d = {"id": v.id, "request_type": v.request_type, "status": v.status, "scheme_id": v.scheme_id,
         "scheme_name": s.name if s else v.proposed.get("name"), "change_types": v.change_types,
         "extraction_method": v.extraction_method, "warnings": v.warnings, "created_at": v.created_at.isoformat(),
         "reviewed_at": v.reviewed_at.isoformat() if v.reviewed_at else None, "review_notes": v.review_notes,
         "duplicate_of_scheme_id": v.duplicate_of_scheme_id, "document_id": v.document_id, "source_id": v.source_id,
         "is_demo": bool(s and s.is_demo)}
    if full:
        d.update({"proposed": v.proposed, "diff": v.diff, "evidence": v.evidence,
                  "current": scheme_to_dict(s) if s else None})
        if v.document_id:
            from app.models import SchemeDocument

            doc = db.get(SchemeDocument, v.document_id)
            d["document"] = {"id": doc.id, "title": doc.title, "url": doc.url, "mime_type": doc.mime_type,
                             "text_excerpt": (doc.text_content or "")[:6000]} if doc else None
    return d


@router.get("/verification")
def queue(status: str = Query("pending"), user: User = Depends(require("schemes.verify")),
          db: Session = Depends(get_db)):
    stmt = select(VerificationRequest).order_by(VerificationRequest.id.desc())
    if status != "all":
        stmt = stmt.where(VerificationRequest.status == status)
    return [_vr_out(db, v) for v in db.scalars(stmt.limit(300))]


@router.get("/verification/{vid}")
def queue_item(vid: int, user: User = Depends(require("schemes.verify")), db: Session = Depends(get_db)):
    v = db.get(VerificationRequest, vid)
    if not v:
        raise HTTPException(404, "Not found")
    return _vr_out(db, v, full=True)


@router.post("/verification/{vid}/approve")
def approve(vid: int, body: ReviewIn, user: User = Depends(require("schemes.verify")), db: Session = Depends(get_db)):
    v = db.get(VerificationRequest, vid)
    if not v:
        raise HTTPException(404, "Not found")
    payload = body.payload
    if payload is not None:
        clean = SchemeIn(**payload)  # validate edited payload
        payload = _jsonable(clean.model_dump(exclude_unset=True, exclude={"rules"}))
        if clean.rules is not None:
            payload["rules"] = _rules_with_evidence(db, v.scheme_id or 0, clean.rules) if v.scheme_id else \
                [r.model_dump(exclude={"evidence_quote", "evidence_url"}) for r in clean.rules]
    try:
        s = approve_request(db, v, user.id, payload, body.notes)
    except ValueError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    return {"approved": vid, "scheme": scheme_to_dict(s, brief=True)}


@router.post("/verification/{vid}/reject")
def reject(vid: int, body: ReviewIn, user: User = Depends(require("schemes.verify")), db: Session = Depends(get_db)):
    v = db.get(VerificationRequest, vid)
    if not v:
        raise HTTPException(404, "Not found")
    try:
        reject_request(db, v, user.id, body.notes)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if v.scheme_id and (s := db.get(Scheme, v.scheme_id)) and s.lifecycle_status == "pending_review":
        s.lifecycle_status = "draft"
        db.commit()
    return {"rejected": vid}


@router.post("/verification/{vid}/request-changes")
def request_changes(vid: int, body: ReviewIn, user: User = Depends(require("schemes.verify")),
                    db: Session = Depends(get_db)):
    v = db.get(VerificationRequest, vid)
    if not v:
        raise HTTPException(404, "Not found")
    try:
        reject_request(db, v, user.id, body.notes, status="needs_changes")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"needs_changes": vid}


@router.get("/changes")
def change_alerts(user: User = Depends(require("schemes.verify")), db: Session = Depends(get_db)):
    """Detected changes to existing schemes awaiting review, plus recent source changes."""
    vrs = db.scalars(select(VerificationRequest).where(VerificationRequest.request_type == "update")
                     .order_by(VerificationRequest.id.desc()).limit(100)).all()
    logs = db.scalars(select(IngestionLog).where(IngestionLog.changed.is_(True))
                      .order_by(IngestionLog.id.desc()).limit(50)).all()
    return {"requests": [_vr_out(db, v) for v in vrs],
            "source_changes": [{"id": lg.id, "source_id": lg.source_id, "url": lg.url, "status": lg.status,
                                "message": lg.message, "at": lg.started_at.isoformat()} for lg in logs]}


@router.get("/expired")
def expired(stale_days: int = 90, user: User = Depends(require("schemes.verify")), db: Session = Depends(get_db)):
    today = dt.date.today()
    cutoff = utcnow() - dt.timedelta(days=stale_days)
    rows = []
    for s in db.scalars(select(Scheme).where(Scheme.lifecycle_status.in_(["published", "archived"]))):
        lv = s.last_verified_at
        if lv is not None and lv.tzinfo is None:
            lv = lv.replace(tzinfo=dt.timezone.utc)
        reasons = []
        if s.closes_at and s.closes_at < today:
            reasons.append("deadline passed")
        if lv is None or lv < cutoff:
            reasons.append(f"not verified in {stale_days} days")
        if s.verification_status == "needs_reverification":
            reasons.append("re-verification requested")
        if s.lifecycle_status == "archived":
            reasons.append("archived")
        if reasons:
            rows.append({**scheme_to_dict(s, brief=True), "reasons": reasons})
    return rows


# ---------------------------------------------------------------- users & audit
@router.get("/users")
def users(q: str | None = None, user: User = Depends(require("users.manage")), db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.id)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%") | User.full_name.ilike(f"%{q}%"))
    return [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role.name, "is_active": u.is_active,
             "email_verified": u.email_verified, "institution": u.institution.name if u.institution else None,
             "is_demo": u.is_demo, "created_at": u.created_at.isoformat(),
             "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}
            for u in db.scalars(stmt.limit(500))]


@router.patch("/users/{uid}")
def update_user(uid: int, body: UserAdminIn, request: Request, user: User = Depends(require("users.manage")),
                db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "Not found")
    if u.id == user.id and (body.role not in (None, "admin") or body.is_active is False):
        raise HTTPException(400, "You cannot demote or disable your own account")
    if body.role:
        u.role_id = db.scalar(select(Role.id).where(Role.name == body.role))
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.institution_id is not None:
        u.institution_id = body.institution_id or None
    audit(db, user.id, "user.updated", "user", uid, body.model_dump(exclude_unset=True), ip=client_ip(request))
    db.commit()
    return {"id": u.id, "role": db.get(Role, u.role_id).name, "is_active": u.is_active}


@router.get("/audit")
def audit_logs(action: str | None = None, entity_type: str | None = None, limit: int = Query(200, le=1000),
               user: User = Depends(require("audit.read")), db: Session = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"{action}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    emails = dict(db.execute(select(User.id, User.email)).all())
    return [{"id": a.id, "actor": emails.get(a.actor_id), "action": a.action, "entity_type": a.entity_type,
             "entity_id": a.entity_id, "details": a.details, "ip": a.ip_address, "at": a.created_at.isoformat()}
            for a in db.scalars(stmt)]


# ---------------------------------------------------------------- analytics & settings
@router.get("/analytics")
def system_analytics(user: User = Depends(require("analytics.system")), db: Session = Depends(get_db)):
    schemes = db.scalars(select(Scheme)).all()
    logs = db.scalars(select(IngestionLog)).all()
    searches = db.scalars(select(SearchLog).order_by(SearchLog.id.desc()).limit(1000)).all()
    lat = sorted(s.latency_ms for s in searches)
    ing = Counter(lg.status for lg in logs)
    ok = ing.get("success", 0) + ing.get("unchanged", 0)
    emails = Counter(e.status for e in db.scalars(select(EmailOutbox)))
    fb = db.execute(select(Feedback.kind, func.avg(Feedback.rating), func.count()).group_by(Feedback.kind)).all()
    llm = get_llm()
    return {
        "schemes": {"total": len(schemes), "by_lifecycle": Counter(s.lifecycle_status for s in schemes),
                    "by_application_status": Counter(s.application_status for s in schemes if s.lifecycle_status == "published"),
                    "demo": sum(s.is_demo for s in schemes)},
        "users": {"total": db.scalar(select(func.count(User.id))),
                  "by_role": dict(db.execute(select(Role.name, func.count(User.id)).join(User, User.role_id == Role.id)
                                             .group_by(Role.name)).all())},
        "review_queue": dict(db.execute(select(VerificationRequest.status, func.count())
                                        .group_by(VerificationRequest.status)).all()),
        "ingestion": {"runs": len(logs), "by_status": dict(ing),
                      "success_rate": round(ok / len(logs), 3) if logs else None},
        "notifications": {"total": db.scalar(select(func.count(Notification.id))),
                          "reminders_scheduled": db.scalar(select(func.count(Reminder.id)).where(Reminder.status == "scheduled")),
                          "reminders_sent": db.scalar(select(func.count(Reminder.id)).where(Reminder.status == "sent")),
                          "emails": dict(emails),
                          "email_delivery_rate": round(emails.get("sent", 0) / (emails.get("sent", 0) + emails.get("failed", 0)), 3)
                          if (emails.get("sent", 0) + emails.get("failed", 0)) else None},
        "search": {"count": len(searches), "p50_ms": lat[len(lat) // 2] if lat else None,
                   "p95_ms": lat[int(len(lat) * 0.95)] if lat else None,
                   "zero_result_rate": round(sum(1 for s in searches if s.results_count == 0) / len(searches), 3)
                   if searches else None},
        "feedback": [{"kind": k, "avg_rating": round(float(a), 2), "count": c} for k, a, c in fb],
        "api_latency": MetricsMiddleware.summary(),
        "ai": {"llm_provider": llm.name, "llm_model": get_settings().llm_model, "llm_available": llm.available(),
               "embedding_model": get_embedder().name},
    }


@router.get("/settings/weights")
def get_w(user: User = Depends(require("settings.manage")), db: Session = Depends(get_db)):
    return {"weights": get_weights(db), "defaults": DEFAULT_WEIGHTS, "labels": WEIGHT_LABELS,
            "note": "Initial configurable parameters, not scientifically validated values."}


@router.put("/settings/weights")
def put_w(body: WeightsIn, user: User = Depends(require("settings.manage")), db: Session = Depends(get_db)):
    vals = body.model_dump()
    total = sum(vals.values())
    if total <= 0:
        raise HTTPException(400, "At least one weight must be positive")
    vals = {k: round(v / total, 4) for k, v in vals.items()}
    row = db.get(SystemSetting, "ranking_weights") or SystemSetting(key="ranking_weights")
    old = row.value
    row.value, row.updated_by_id = vals, user.id
    db.add(row)
    audit(db, user.id, "settings.weights_updated", "setting", "ranking_weights", {"old": old, "new": vals})
    db.commit()
    return {"weights": vals}


@router.get("/outbox")
def outbox(user: User = Depends(require("users.manage")), db: Session = Depends(get_db)):
    return [{"id": e.id, "to": e.to_email, "subject": e.subject, "body": e.body, "status": e.status, "error": e.error,
             "created_at": e.created_at.isoformat()}
            for e in db.scalars(select(EmailOutbox).order_by(EmailOutbox.id.desc()).limit(200))]


@router.get("/ingestion-logs")
def ingestion_logs(user: User = Depends(require("ingestion.run")), db: Session = Depends(get_db)):
    return [{"id": lg.id, "run_id": lg.run_id, "source_id": lg.source_id, "url": lg.url, "status": lg.status,
             "http_status": lg.http_status, "changed": lg.changed, "items_found": lg.items_found,
             "message": lg.message, "started_at": lg.started_at.isoformat()}
            for lg in db.scalars(select(IngestionLog).order_by(IngestionLog.id.desc()).limit(300))]


@router.post("/jobs/{job}")
def run_job(job: str, user: User = Depends(require("ingestion.run")), db: Session = Depends(get_db)):
    if job == "run-cycle":
        out = run_cycle(db)
    elif job == "reindex":
        out = reindex_all(db)
    elif job == "run-due-sources":
        out = {"sources": [run_source(db, s, user.id) for s in due_sources(db)]}
    else:
        raise HTTPException(400, "Unknown job")
    audit(db, user.id, f"job.{job}", "job", job, {"result": str(out)[:500]})
    db.commit()
    return out
