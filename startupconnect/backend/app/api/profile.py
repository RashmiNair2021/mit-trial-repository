"""Onboarding (5 questions), profile, projects and progressive profiling."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.vocab import FACT_FIELDS, INDIAN_STATES, STAGE_ORDER
from app.models import InnovationProfile, InnovationProject, InnovationSector, User
from app.schemas import FactsIn, OnboardingIn, ProfileIn, ProjectIn
from app.services.audit import audit
from app.services.eligibility.engine import build_facts

router = APIRouter(prefix="/api", tags=["profile"])

PROFILE_FACTS = {"applicant_type", "country", "state", "age", "has_institutional_affiliation"}
PROJECT_COLUMNS = {"stage", "trl", "startup_registered", "dpiit_recognised", "team_size", "annual_revenue_inr",
                   "previous_funding_inr", "previous_govt_grant", "patent_status", "has_customers",
                   "exports_or_intl_customers", "funding_requirement_inr", "sectors"}


def profile_out(p: InnovationProfile | None) -> dict | None:
    if not p:
        return None
    return {"applicant_type": p.applicant_type, "country": p.country, "state": p.state, "district": p.district,
            "institution_name": p.institution_name, "has_institutional_affiliation": p.has_institutional_affiliation,
            "age": p.age, "onboarding_completed": p.onboarding_completed, "extra_facts": p.extra_facts or {}}


def project_out(p: InnovationProject) -> dict:
    money = lambda v: float(v) if v is not None else None  # noqa: E731
    return {
        "id": p.id, "title": p.title, "description": p.description, "problem_statement": p.problem_statement,
        "proposed_solution": p.proposed_solution, "technology_used": p.technology_used,
        "sectors": [s.code for s in p.sectors], "stage_code": p.stage_code, "trl": p.trl,
        "support_needed": p.support_needed or [], "funding_requirement_inr": money(p.funding_requirement_inr),
        "startup_registered": p.startup_registered, "dpiit_recognised": p.dpiit_recognised,
        "incorporation_date": p.incorporation_date.isoformat() if p.incorporation_date else None,
        "team_size": p.team_size, "annual_revenue_inr": money(p.annual_revenue_inr),
        "previous_funding_inr": money(p.previous_funding_inr), "previous_govt_grant": p.previous_govt_grant,
        "patent_status": p.patent_status, "has_customers": p.has_customers,
        "exports_or_intl_customers": p.exports_or_intl_customers, "available_documents": p.available_documents or [],
        "extra_facts": p.extra_facts or {}, "is_private": p.is_private,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _own_project(db: Session, user: User, pid: int) -> InnovationProject:
    p = db.get(InnovationProject, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Project not found")
    return p


def _get_profile(db: Session, user: User) -> InnovationProfile:
    p = db.scalar(select(InnovationProfile).where(InnovationProfile.user_id == user.id))
    if p is None:
        p = InnovationProfile(user_id=user.id)
        db.add(p)
        db.flush()
    return p


@router.post("/onboarding")
def onboarding(body: OnboardingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _get_profile(db, user)
    p.applicant_type, p.country, p.state, p.district = body.applicant_type, body.country, body.state, body.district
    if body.institution_name:
        p.institution_name = body.institution_name
    if body.has_institutional_affiliation is not None:
        p.has_institutional_affiliation = body.has_institutional_affiliation
    elif body.institution_name or user.institution_id:
        p.has_institutional_affiliation = True
    p.onboarding_completed = True
    proj = db.get(InnovationProject, user.active_project_id) if user.active_project_id else None
    if proj is None:
        proj = InnovationProject(user_id=user.id, title=body.project_title or "My innovation")
        db.add(proj)
    elif body.project_title:
        proj.title = body.project_title
    proj.stage_code = body.stage
    proj.support_needed = body.support_needed
    proj.sectors = list(db.scalars(select(InnovationSector).where(InnovationSector.code.in_(body.sectors))))
    db.flush()
    user.active_project_id = proj.id
    audit(db, user.id, "profile.onboarding", "user", user.id)
    db.commit()
    return {"profile": profile_out(p), "project": project_out(proj)}


@router.get("/profile")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.scalar(select(InnovationProfile).where(InnovationProfile.user_id == user.id))
    projects = db.scalars(select(InnovationProject).where(InnovationProject.user_id == user.id)
                          .order_by(InnovationProject.id)).all()
    return {"profile": profile_out(p), "projects": [project_out(x) for x in projects],
            "active_project_id": user.active_project_id}


@router.put("/profile")
def update_profile(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _get_profile(db, user)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    audit(db, user.id, "profile.updated", "user", user.id, {"fields": sorted(body.model_dump(exclude_unset=True))})
    db.commit()
    return profile_out(p)


@router.get("/projects")
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [project_out(x) for x in db.scalars(select(InnovationProject).where(InnovationProject.user_id == user.id)
                                                .order_by(InnovationProject.id))]


def _apply_project(db: Session, proj: InnovationProject, body: ProjectIn):
    data = body.model_dump(exclude_unset=True)
    sectors = data.pop("sectors", None)
    for k, v in data.items():
        setattr(proj, k, v)
    if sectors is not None:
        proj.sectors = list(db.scalars(select(InnovationSector).where(InnovationSector.code.in_(sectors))))


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if len(db.scalars(select(InnovationProject.id).where(InnovationProject.user_id == user.id)).all()) >= 20:
        raise HTTPException(400, "You can keep up to 20 projects")
    proj = InnovationProject(user_id=user.id, title=body.title or "New innovation")
    db.add(proj)
    _apply_project(db, proj, body)
    db.flush()
    if not user.active_project_id:
        user.active_project_id = proj.id
    db.commit()
    return project_out(proj)


@router.get("/projects/{pid}")
def get_project(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return project_out(_own_project(db, user, pid))


@router.put("/projects/{pid}")
def update_project(pid: int, body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = _own_project(db, user, pid)
    _apply_project(db, proj, body)
    db.commit()
    return project_out(proj)


@router.delete("/projects/{pid}")
def delete_project(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = _own_project(db, user, pid)
    if user.active_project_id == pid:
        user.active_project_id = None
    db.delete(proj)
    db.flush()
    other = db.scalar(select(InnovationProject.id).where(InnovationProject.user_id == user.id).limit(1))
    user.active_project_id = other
    db.commit()
    return {"deleted": pid, "active_project_id": other}


@router.post("/projects/{pid}/activate")
def activate(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _own_project(db, user, pid)
    user.active_project_id = pid
    db.commit()
    return {"active_project_id": pid}


def _coerce(fact: str, value):
    meta = FACT_FIELDS[fact]
    if value is None:
        return None
    t = meta["type"]
    try:
        if t == "bool":
            if isinstance(value, str):
                return value.lower() in ("true", "yes", "1")
            return bool(value)
        if t == "int":
            return int(value)
        if t == "float":
            return float(value)
        if t == "list":
            vals = value if isinstance(value, list) else [value]
            if any(v not in meta["options"] for v in vals):
                raise ValueError
            return vals
        if t == "enum":
            if value not in meta["options"]:
                raise ValueError
            return value
        return str(value)[:200]
    except (TypeError, ValueError):
        raise HTTPException(400, f"Invalid value for {meta['label']}")


@router.post("/profile/facts")
def answer_facts(body: FactsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Progressive profiling: store answers to follow-up questions where they belong."""
    p = _get_profile(db, user)
    proj = _own_project(db, user, body.project_id) if body.project_id else (
        db.get(InnovationProject, user.active_project_id) if user.active_project_id else None)
    stored = {}
    for fact, raw in body.facts.items():
        if fact not in FACT_FIELDS:
            raise HTTPException(400, f"Unknown fact: {fact}")
        if fact == "company_age_years":
            raise HTTPException(400, "Provide the incorporation date on the project instead")
        v = _coerce(fact, raw)
        if fact == "state" and v and v not in INDIAN_STATES:
            raise HTTPException(400, "Unknown state")
        if fact in PROFILE_FACTS:
            setattr(p, fact, v)
        elif proj is not None and fact in PROJECT_COLUMNS:
            if fact == "stage":
                if v not in STAGE_ORDER:
                    raise HTTPException(400, "Unknown stage")
                proj.stage_code = v
            elif fact == "sectors":
                proj.sectors = list(db.scalars(select(InnovationSector).where(InnovationSector.code.in_(v))))
            else:
                setattr(proj, fact, v)
        elif proj is not None:
            proj.extra_facts = {**(proj.extra_facts or {}), fact: v}
        else:
            p.extra_facts = {**(p.extra_facts or {}), fact: v}
        stored[fact] = v
    db.commit()
    facts = build_facts(p, proj, dt.date.today())
    return {"stored": stored, "facts": {k: v for k, v in facts.items() if v is not None}}
