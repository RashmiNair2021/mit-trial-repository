"""Scheme repository logic: visibility, status, snapshots, versioning, publishing."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    InnovationSector,
    InnovationStage,
    Scheme,
    SchemeCategory,
    SchemeEligibilityRule,
    SchemeVersion,
    utcnow,
)

SNAPSHOT_FIELDS = [
    "name", "summary", "description", "official_url", "application_url", "country", "geographic_scope",
    "eligible_states", "eligible_countries", "accepts_indian_applicants", "applicant_types", "support_types",
    "funding_type", "funding_min", "funding_max", "currency", "funding_notes", "trl_min", "trl_max",
    "eligibility_text", "exclusion_criteria", "required_documents", "application_procedure", "opens_at",
    "closes_at", "deadline_type", "application_status", "contact", "organisation_id",
]
CHANGE_TYPE_OF = {
    "closes_at": "deadline", "opens_at": "deadline", "deadline_type": "deadline",
    "funding_min": "funding", "funding_max": "funding", "currency": "funding", "funding_type": "funding",
    "funding_notes": "funding",
    "applicant_types": "eligibility", "eligible_states": "eligibility", "eligible_countries": "eligibility",
    "accepts_indian_applicants": "eligibility", "trl_min": "eligibility", "trl_max": "eligibility",
    "eligibility_text": "eligibility", "exclusion_criteria": "eligibility", "rules": "eligibility",
    "sectors": "eligibility", "stages": "eligibility",
    "required_documents": "documents",
    "official_url": "links", "application_url": "links",
    "application_status": "availability", "lifecycle_status": "availability",
}


def compute_application_status(s: Any, today: dt.date | None = None) -> str:
    today = today or dt.date.today()
    if getattr(s, "lifecycle_status", None) in ("archived", "retired"):
        return "closed"
    opens, closes = s.opens_at, s.closes_at
    if opens and opens > today:
        return "upcoming"
    if s.deadline_type == "rolling":
        return "rolling"
    if closes:
        return "closed" if closes < today else "open"
    if opens and opens <= today and s.deadline_type == "fixed":
        return "unknown"
    return "unknown"


def visible_schemes_stmt(include_demo: bool | None = None):
    include_demo = get_settings().show_demo if include_demo is None else include_demo
    stmt = select(Scheme).where(Scheme.lifecycle_status == "published", Scheme.verification_status == "verified")
    if not include_demo:
        stmt = stmt.where(Scheme.is_demo.is_(False))
    return stmt


def _jsonable(v: Any) -> Any:
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    return v


def snapshot(s: Scheme) -> dict:
    snap = {f: _jsonable(getattr(s, f)) for f in SNAPSHOT_FIELDS}
    snap["sectors"] = sorted(x.code for x in s.sectors)
    snap["stages"] = sorted(x.code for x in s.stages)
    snap["categories"] = sorted(x.code for x in s.categories)
    return snap


def rules_snapshot(s: Scheme) -> list[dict]:
    return [{"rule_key": r.rule_key, "label": r.label, "mandatory": r.mandatory, "kind": r.kind,
             "expression": r.expression, "evidence_id": r.evidence_id} for r in s.rules]


def diff_snapshots(old: dict | None, new: dict, old_rules: list | None = None,
                   new_rules: list | None = None) -> tuple[dict, list[str]]:
    old = old or {}
    diff = {}
    for k in set(old) | set(new):
        if k in ("application_status",):
            continue
        if old.get(k) != new.get(k):
            diff[k] = {"old": old.get(k), "new": new.get(k)}
    if old_rules is not None and new_rules is not None:
        strip = lambda rs: sorted([{k: v for k, v in r.items() if k != "evidence_id"} for r in rs],  # noqa: E731
                                  key=lambda r: r["rule_key"])
        if strip(old_rules) != strip(new_rules):
            diff["rules"] = {"old": old_rules, "new": new_rules}
    types = sorted({CHANGE_TYPE_OF.get(k, "other") for k in diff})
    return diff, types


def apply_payload(db: Session, s: Scheme, data: dict) -> None:
    """Apply a validated dict of scheme fields (from admin edits or approved extraction)."""
    for f in SNAPSHOT_FIELDS:
        if f in data and f != "application_status":
            v = data[f]
            if f in ("opens_at", "closes_at") and isinstance(v, str):
                v = dt.date.fromisoformat(v[:10]) if v else None
            setattr(s, f, v)
    if "sectors" in data:
        s.sectors = list(db.scalars(select(InnovationSector).where(InnovationSector.code.in_(data["sectors"] or []))))
    if "stages" in data:
        s.stages = list(db.scalars(select(InnovationStage).where(InnovationStage.code.in_(data["stages"] or []))))
    if "categories" in data:
        s.categories = list(db.scalars(select(SchemeCategory).where(SchemeCategory.code.in_(data["categories"] or []))))
    if "rules" in data and data["rules"] is not None:
        existing = {r.rule_key: r for r in s.rules}
        keep = set()
        for i, r in enumerate(data["rules"]):
            key = r["rule_key"]
            keep.add(key)
            obj = existing.get(key) or SchemeEligibilityRule(rule_key=key)
            obj.label = r["label"]
            obj.mandatory = r.get("mandatory", True)
            obj.kind = r.get("kind", "eligibility")
            obj.expression = r["expression"]
            obj.evidence_id = r.get("evidence_id", obj.evidence_id)
            obj.sort_order = i
            if key not in existing:
                s.rules.append(obj)
        for key, obj in existing.items():
            if key not in keep:
                s.rules.remove(obj)
    s.application_status = compute_application_status(s)


def latest_version(db: Session, scheme_id: int) -> SchemeVersion | None:
    return db.scalars(select(SchemeVersion).where(SchemeVersion.scheme_id == scheme_id)
                      .order_by(SchemeVersion.version_no.desc()).limit(1)).first()


def publish(db: Session, s: Scheme, actor_id: int | None, verification_request_id: int | None = None,
            reindex: bool = True, notify: bool = True) -> SchemeVersion:
    """Create a new immutable version and make the scheme visible.

    Must only be called from a human approval path (admin approval endpoint
    or the seed loader for clearly-labelled demo data).
    """
    from app.services.notifications.service import on_scheme_changed  # local import: avoid cycles
    from app.services.retrieval.indexer import index_scheme

    db.flush()
    prev = latest_version(db, s.id)
    s.application_status = compute_application_status(s)
    snap, rsnap = snapshot(s), rules_snapshot(s)
    diff, types = diff_snapshots(prev.snapshot if prev else None, snap,
                                 prev.rules_snapshot if prev else None, rsnap)
    v = SchemeVersion(scheme_id=s.id, version_no=(prev.version_no + 1) if prev else 1, snapshot=snap,
                      rules_snapshot=rsnap, change_summary={"diff": diff, "change_types": types} if prev else
                      {"initial": True}, created_by_id=actor_id, verification_request_id=verification_request_id)
    db.add(v)
    db.flush()
    s.current_version_id = v.id
    s.lifecycle_status = "published"
    s.verification_status = "verified"
    s.last_verified_at = utcnow()
    s.verified_by_id = actor_id
    db.flush()
    if reindex:
        index_scheme(db, s)
    if notify and prev is not None and types:
        on_scheme_changed(db, s, prev.snapshot, snap, types)
    elif notify and prev is None:
        from app.services.notifications.service import notify_new_matches

        notify_new_matches(db, s)
    return v


def money(v: Any) -> float | None:
    return float(v) if v is not None else None


def scheme_to_dict(s: Scheme, brief: bool = False) -> dict:
    org = s.organisation
    d = {
        "id": s.id, "scheme_code": s.scheme_code, "name": s.name, "summary": s.summary,
        "organisation": {"id": org.id, "name": org.name, "short_name": org.short_name, "level": org.level,
                         "website_url": org.website_url} if org else None,
        "geographic_scope": s.geographic_scope, "country": s.country, "eligible_states": s.eligible_states,
        "funding_type": s.funding_type, "funding_min": money(s.funding_min), "funding_max": money(s.funding_max),
        "currency": s.currency, "opens_at": _jsonable(s.opens_at), "closes_at": _jsonable(s.closes_at),
        "deadline_type": s.deadline_type, "application_status": s.application_status,
        "sectors": [x.code for x in s.sectors], "stages": [x.code for x in s.stages],
        "categories": [x.code for x in s.categories], "applicant_types": s.applicant_types,
        "support_types": s.support_types, "official_url": s.official_url, "application_url": s.application_url,
        "last_verified_at": _jsonable(s.last_verified_at), "verification_status": s.verification_status,
        "lifecycle_status": s.lifecycle_status, "is_demo": s.is_demo, "current_version_id": s.current_version_id,
        "trl_min": s.trl_min, "trl_max": s.trl_max,
    }
    if brief:
        return d
    d.update({
        "description": s.description, "funding_notes": s.funding_notes, "eligible_countries": s.eligible_countries,
        "accepts_indian_applicants": s.accepts_indian_applicants, "eligibility_text": s.eligibility_text,
        "exclusion_criteria": s.exclusion_criteria, "required_documents": s.required_documents,
        "application_procedure": s.application_procedure, "contact": s.contact,
        "rules": [{"id": r.id, "rule_key": r.rule_key, "label": r.label, "mandatory": r.mandatory, "kind": r.kind,
                   "expression": r.expression, "evidence_id": r.evidence_id,
                   "evidence": {"quote": r.evidence.quote, "url": r.evidence.url, "page": r.evidence.page}
                   if r.evidence else None} for r in s.rules],
        "source_id": s.source_id, "created_at": _jsonable(s.created_at), "updated_at": _jsonable(s.updated_at),
    })
    return d


def next_scheme_code(db: Session, prefix: str = "SC") -> str:
    n = db.scalar(select(Scheme.id).order_by(Scheme.id.desc()).limit(1)) or 0
    code = f"{prefix}-{n + 1:05d}"
    while db.scalar(select(Scheme.id).where(Scheme.scheme_code == code)):
        n += 1
        code = f"{prefix}-{n + 1:05d}"
    return code
