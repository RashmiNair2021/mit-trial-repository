"""Ingestion & verification pipeline (PDF p.13 trust cycle).

collect -> parse -> extract (heuristic/LLM) -> normalise -> validate against
source -> detect duplicates -> detect changes (hash + field diff) -> review
queue. Publication happens only through ``approve_request`` (human action).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import uuid
from difflib import SequenceMatcher
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    IngestionLog,
    Scheme,
    SchemeDocument,
    SchemeSourceEvidence,
    SourceRegistry,
    VerificationRequest,
    utcnow,
)
from app.services.audit import audit
from app.services.ingestion.extract import extract, suggest_rules
from app.services.ingestion.fetch import FetchBlocked, polite_get
from app.services.ingestion.parse import parse_any
from app.services.schemes import apply_payload, diff_snapshots, next_scheme_code, publish, snapshot


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _name_key(name: str) -> set[str]:
    stop = {"scheme", "programme", "program", "the", "for", "of", "and", "fund", "demo", "grant"}
    return {t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if t not in stop and len(t) > 1}


def find_duplicate(db: Session, name: str | None, official_url: str | None,
                   organisation_id: int | None = None) -> tuple[Scheme | None, float]:
    best, best_score = None, 0.0
    if not name and not official_url:
        return None, 0.0
    for s in db.scalars(select(Scheme).where(Scheme.lifecycle_status != "retired")):
        if official_url and s.official_url and official_url.rstrip("/") == s.official_url.rstrip("/"):
            return s, 1.0
        if not name:
            continue
        a, b = _name_key(name), _name_key(s.name)
        jac = len(a & b) / len(a | b) if a | b else 0.0
        ratio = SequenceMatcher(None, name.lower(), s.name.lower()).ratio()
        score = max(jac, ratio)
        if organisation_id and s.organisation_id == organisation_id:
            score += 0.05
        if score > best_score:
            best, best_score = s, score
    return (best, round(best_score, 3)) if best_score >= 0.8 else (None, round(best_score, 3))


def store_file(content: bytes, ext: str) -> str:
    d = Path(get_settings().storage_dir) / "documents"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{sha256(content)}{ext}"
    if not p.exists():
        p.write_bytes(content)
    return str(p)


def ingest_content(db: Session, content: bytes, *, source: SourceRegistry | None = None, url: str | None = None,
                   filename: str | None = None, declared_mime: str | None = None, scheme_id: int | None = None,
                   actor_id: int | None = None, run_id: str | None = None, use_llm: bool = True,
                   is_demo: bool = False) -> dict:
    """Parse + extract + queue for review. Returns a summary dict."""
    run_id = run_id or uuid.uuid4().hex[:16]
    h = sha256(content)
    parsed = parse_any(content, declared_mime, url, filename)
    ext = {"application/pdf": ".pdf", "text/html": ".html", "application/json": ".json"}.get(parsed.mime, ".txt")
    existing_doc = db.scalar(select(SchemeDocument).where(SchemeDocument.sha256 == h))
    if existing_doc and existing_doc.scheme_id and scheme_id in (None, existing_doc.scheme_id):
        db.add(IngestionLog(run_id=run_id, source_id=source.id if source else None, url=url, status="unchanged",
                            content_hash=h, changed=False, message="Identical document already stored",
                            finished_at=utcnow()))
        db.commit()
        return {"status": "unchanged", "document_id": existing_doc.id, "verification_request_id": None}

    doc = SchemeDocument(scheme_id=scheme_id, source_id=source.id if source else None,
                         title=(parsed.title or filename or url or "Uploaded document")[:300],
                         doc_type="guideline" if parsed.mime == "application/pdf" else "webpage", url=url,
                         file_path=store_file(content, ext), mime_type=parsed.mime, sha256=h,
                         text_content=parsed.text, page_count=len(parsed.pages) or None, is_demo=is_demo)
    db.add(doc)
    db.flush()

    data, warnings, evidence, method = extract(parsed.text, parsed.title, parsed.links, use_llm=use_llm)
    if url and "official_url" not in data:
        data["official_url"] = url
    if source and source.organisation_id:
        data["organisation_id"] = source.organisation_id

    target = db.get(Scheme, scheme_id) if scheme_id else None
    dup_score = None
    if target is None:
        target, dup_score = find_duplicate(db, data.get("name"), data.get("official_url"),
                                           source.organisation_id if source else None)
    diff, change_types, req_type = {}, [], "new"
    if target is not None:
        req_type = "update"
        current = snapshot(target)
        proposed_view = {**current, **{k: v for k, v in data.items() if k in current}}
        diff, change_types = diff_snapshots(current, proposed_view)
        if not diff:
            warnings.append("No field-level changes detected compared with the current record")
    data["suggested_rules"] = suggest_rules(data)
    if parsed.items:
        data["feed_items"] = parsed.items[:50]
    vr = VerificationRequest(scheme_id=target.id if target else None, source_id=source.id if source else None,
                             document_id=doc.id, request_type=req_type, proposed=data, diff=diff,
                             change_types=change_types, evidence=evidence, warnings=warnings,
                             extraction_method=method,
                             duplicate_of_scheme_id=target.id if target and req_type == "update" else None)
    db.add(vr)
    db.add(IngestionLog(run_id=run_id, source_id=source.id if source else None, url=url, status="success",
                        content_hash=h, changed=True, items_found=1 + len(parsed.items),
                        message=f"Queued verification request ({req_type}); method={method}; "
                                f"duplicate_score={dup_score}", finished_at=utcnow()))
    audit(db, actor_id, "ingestion.queued", "verification_request", None,
          {"document_id": doc.id, "type": req_type, "url": url, "filename": filename})
    db.commit()
    return {"status": "queued", "document_id": doc.id, "verification_request_id": vr.id, "request_type": req_type,
            "change_types": change_types, "warnings": warnings, "extraction_method": method,
            "fields": sorted(k for k in data if k not in ("suggested_rules", "feed_items"))}


def run_source(db: Session, source: SourceRegistry, actor_id: int | None = None, use_llm: bool = True) -> dict:
    run_id = uuid.uuid4().hex[:16]
    source.last_checked_at = utcnow()
    if source.source_type == "manual":
        db.add(IngestionLog(run_id=run_id, source_id=source.id, url=source.url, status="manual",
                            message="Manual source: upload documents through the admin console",
                            finished_at=utcnow()))
        source.last_status = "manual"
        db.commit()
        return {"status": "manual", "run_id": run_id}
    try:
        res = polite_get(source.url)
    except FetchBlocked as e:
        source.last_status = e.status
        if e.status == "blocked_robots":
            source.robots_allowed = False
        db.add(IngestionLog(run_id=run_id, source_id=source.id, url=source.url, status=e.status,
                            http_status=e.http_status, message=str(e), finished_at=utcnow()))
        audit(db, actor_id, "ingestion.blocked", "source", source.id, {"status": e.status})
        db.commit()
        return {"status": e.status, "message": str(e), "run_id": run_id}
    source.robots_allowed = True
    h = sha256(res.content)
    if source.last_hash == h:
        source.last_status = "unchanged"
        db.add(IngestionLog(run_id=run_id, source_id=source.id, url=source.url, status="unchanged",
                            http_status=res.http_status, content_hash=h, finished_at=utcnow(),
                            message="Content hash unchanged since last check"))
        db.commit()
        return {"status": "unchanged", "run_id": run_id}
    source.last_hash = h
    source.last_status = "changed"
    out = ingest_content(db, res.content, source=source, url=res.final_url, declared_mime=res.content_type,
                         actor_id=actor_id, run_id=run_id, use_llm=use_llm, is_demo=source.is_demo)
    return {**out, "run_id": run_id}


def due_sources(db: Session, now: dt.datetime | None = None) -> list[SourceRegistry]:
    now = now or utcnow()
    out = []
    for s in db.scalars(select(SourceRegistry).where(SourceRegistry.active.is_(True))):
        last = s.last_checked_at
        if last is not None and last.tzinfo is None:
            last = last.replace(tzinfo=dt.timezone.utc)
        if last is None or (now - last).total_seconds() >= s.crawl_frequency_hours * 3600:
            out.append(s)
    return out


# ---------------------------------------------------------------------------
# Human review
# ---------------------------------------------------------------------------
ALLOWED_PAYLOAD = {
    "name", "summary", "description", "official_url", "application_url", "country", "geographic_scope",
    "eligible_states", "eligible_countries", "accepts_indian_applicants", "applicant_types", "support_types",
    "funding_type", "funding_min", "funding_max", "currency", "funding_notes", "trl_min", "trl_max",
    "eligibility_text", "exclusion_criteria", "required_documents", "application_procedure", "opens_at",
    "closes_at", "deadline_type", "contact", "organisation_id", "sectors", "stages", "categories", "rules",
}


def approve_request(db: Session, vr: VerificationRequest, reviewer_id: int, payload: dict | None = None,
                    notes: str | None = None) -> Scheme:
    if vr.status not in ("pending", "needs_changes"):
        raise ValueError("Only pending requests can be approved")
    data = {k: v for k, v in (payload if payload is not None else vr.proposed).items() if k in ALLOWED_PAYLOAD}
    if vr.request_type == "retire":
        s = db.get(Scheme, vr.scheme_id)
        s.lifecycle_status = "retired"
        s.application_status = "closed"
    else:
        s = db.get(Scheme, vr.scheme_id) if vr.scheme_id else None
        if s is None:
            if not data.get("name"):
                raise ValueError("A scheme name is required before approval")
            s = Scheme(scheme_code=next_scheme_code(db), name=data["name"], is_demo=bool(
                vr.source_id and db.get(SourceRegistry, vr.source_id).is_demo))
            db.add(s)
            db.flush()
            vr.scheme_id = s.id
        apply_payload(db, s, data)
        # attach evidence + document to the scheme
        for e in vr.evidence or []:
            db.add(SchemeSourceEvidence(scheme_id=s.id, document_id=vr.document_id, field_name=e["field"],
                                        quote=e["quote"], url=data.get("official_url") or s.official_url))
        if vr.document_id:
            d = db.get(SchemeDocument, vr.document_id)
            if d and d.scheme_id is None:
                d.scheme_id = s.id
        if not s.official_url:
            raise ValueError("An official source URL is required before publishing")
        publish(db, s, reviewer_id, verification_request_id=vr.id)
    vr.status, vr.reviewer_id, vr.review_notes, vr.reviewed_at = "approved", reviewer_id, notes, utcnow()
    audit(db, reviewer_id, "verification.approved", "verification_request", vr.id,
          {"scheme_id": s.id, "type": vr.request_type, "edited": payload is not None})
    db.commit()
    return s


def reject_request(db: Session, vr: VerificationRequest, reviewer_id: int, notes: str | None,
                   status: str = "rejected") -> None:
    if vr.status != "pending":
        raise ValueError("Only pending requests can be rejected")
    vr.status, vr.reviewer_id, vr.review_notes, vr.reviewed_at = status, reviewer_id, notes, utcnow()
    audit(db, reviewer_id, f"verification.{status}", "verification_request", vr.id, {"notes": notes})
    db.commit()
