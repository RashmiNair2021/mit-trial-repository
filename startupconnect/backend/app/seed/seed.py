"""Seed reference data, candidate sources and clearly-labelled demo data.

Usage:  python -m app.seed.seed [--reset] [--no-demo]
"""
from __future__ import annotations

import argparse
import datetime as dt
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, get_engine, init_db
from app.core.security import PERMISSION_DESCRIPTIONS, ROLE_PERMISSIONS, hash_password
from app.core.vocab import CATEGORIES, DOCUMENT_TYPES, SECTORS, STAGES
from app.models import (
    ApplicationTracking,
    FundingOrganisation,
    InnovationProfile,
    InnovationProject,
    InnovationSector,
    InnovationStage,
    Institution,
    Permission,
    Role,
    SavedOpportunity,
    Scheme,
    SchemeCategory,
    SchemeDocument,
    SchemeSourceEvidence,
    SourceRegistry,
    SystemSetting,
    User,
    VerificationRequest,
    utcnow,
)
from app.seed import demo_data as D
from app.seed.reference import CANDIDATE_SCHEMES, ORGANISATIONS
from app.services.notifications.service import get_prefs, notify, schedule_reminders
from app.services.recommendation.ranker import DEFAULT_WEIGHTS
from app.services.schemes import apply_payload, compute_application_status, publish


def seed_reference(db: Session) -> None:
    perms = {}
    for code, desc in PERMISSION_DESCRIPTIONS.items():
        p = db.scalar(select(Permission).where(Permission.code == code)) or Permission(code=code, description=desc)
        db.add(p)
        perms[code] = p
    db.flush()
    for name, codes in ROLE_PERMISSIONS.items():
        r = db.scalar(select(Role).where(Role.name == name)) or Role(name=name, description=name.replace("_", " "))
        r.permissions = [perms[c] for c in codes]
        db.add(r)
    for st in STAGES:
        if not db.get(InnovationStage, st["code"]):
            db.add(InnovationStage(code=st["code"], name=st["name"], sort_order=st["order"],
                                   description=st["description"], trl_min=st["trl"][0], trl_max=st["trl"][1],
                                   typical_support=st["support"]))
    for code, (name, kws) in SECTORS.items():
        if not db.get(InnovationSector, code):
            db.add(InnovationSector(code=code, name=name, keywords=kws))
    for code, name in CATEGORIES.items():
        if not db.get(SchemeCategory, code):
            db.add(SchemeCategory(code=code, name=name))
    if not db.get(SystemSetting, "ranking_weights"):
        db.add(SystemSetting(key="ranking_weights", value=DEFAULT_WEIGHTS))
    db.flush()


def seed_candidate_sources(db: Session) -> None:
    for name, short, otype, level, state, url in ORGANISATIONS:
        org = db.scalar(select(FundingOrganisation).where(FundingOrganisation.name == name))
        if org is None:
            org = FundingOrganisation(name=name, short_name=short, org_type=otype, level=level, state=state,
                                      country="India" if level != "international" else "International",
                                      website_url=url, verification_status="unverified",
                                      notes="Candidate source. Confirm the organisation, official URL and terms "
                                            "of use before activating collection.")
            db.add(org)
            db.flush()
        if url and not db.scalar(select(SourceRegistry).where(SourceRegistry.url == url)):
            db.add(SourceRegistry(name=f"{short} – homepage (candidate)", organisation_id=org.id, url=url,
                                  source_type="html", level=level, active=False, verification_status="unverified",
                                  crawl_frequency_hours=168,
                                  notes="Inactive until an administrator verifies the URL, terms of use and "
                                        "robots.txt. If automated access is not permitted, use manual upload."))
    db.flush()
    if db.scalar(select(VerificationRequest.id).where(VerificationRequest.extraction_method == "candidate_list")):
        return
    for sname, oname in CANDIDATE_SCHEMES:
        org = db.scalar(select(FundingOrganisation).where(FundingOrganisation.name == oname))
        db.add(VerificationRequest(
            request_type="manual", status="pending", extraction_method="candidate_list",
            proposed={"name": sname, "organisation_id": org.id if org else None},
            warnings=["Candidate only: details intentionally left blank. Populate every field from the current "
                      "official guidelines, add the official URL and eligibility rules with evidence, then approve.",
                      "Do not approve if the scheme is discontinued or not open to the intended applicants."]))
    db.flush()


def _demo_doc_text(spec: dict, today: dt.date) -> str:
    def d(off):
        return (today + dt.timedelta(days=off)).strftime("%d %B %Y") if off is not None else None

    cur = spec.get("currency", "INR")
    amt = ""
    if spec.get("max"):
        amt = (f"Rs. {spec['max'] / 1e5:g} lakh" if cur == "INR" else f"USD {spec['max']:,}")
    lines = [
        f"# {spec['name']} – Guidelines (SYNTHETIC DEMONSTRATION DOCUMENT)",
        "This is invented demonstration content for testing StartupConnect. It is not a real funding offer.",
        "## Overview", spec["summary"],
        "## Eligibility",
    ]
    lines += [f"- {r['label']}" + ("" if r["mandatory"] else " (desirable)") for r in spec["rules"]
              if r["kind"] == "eligibility"]
    ex = [r for r in spec["rules"] if r["kind"] == "exclusion"]
    if ex:
        lines.append("## Exclusions")
        lines += [f"- Not eligible if: {r['label']}" for r in ex]
    lines.append("## Funding support")
    if amt:
        lines.append(f"Support of up to {amt} (illustrative amount) per selected applicant.")
    else:
        lines.append("Non-financial support such as mentoring, facilities or programme access.")
    lines.append("## Documents required")
    lines += [f"- {DOCUMENT_TYPES[c]}" for c in spec["documents"]]
    lines.append("## How to apply")
    lines += [f"{i + 1}. {s}" for i, s in enumerate(spec["procedure"])]
    lines.append("## Important dates")
    if spec.get("deadline_type") == "rolling":
        lines.append("Applications are accepted on a rolling basis throughout the year.")
    elif spec.get("deadline_type") == "unknown":
        lines.append("The next intake date has not been announced.")
    else:
        if spec.get("opens") is not None:
            lines.append(f"Applications open on {d(spec['opens'])}.")
        lines.append(f"Last date for submission: {d(spec['closes'])}.")
    lines.append("## Contact")
    lines.append("demo-helpdesk@example.org (synthetic)")
    return "\n".join(lines)


def create_demo_scheme(db: Session, spec: dict, orgs: dict, source: SourceRegistry, admin_id: int,
                       today: dt.date, publish_it: bool = True) -> Scheme:
    s = Scheme(scheme_code=f"DEMO-{len(db.scalars(select(Scheme.id)).all()) + 1:04d}", name=f"{spec['name']}",
               organisation_id=orgs[spec["org"]].id, source_id=source.id, is_demo=True)
    db.add(s)
    db.flush()
    url = f"https://example.org/demo/{spec['slug']}"
    text = _demo_doc_text(spec, today)
    doc = SchemeDocument(scheme_id=s.id, source_id=source.id, title=f"{spec['name']} – guidelines (synthetic)",
                         doc_type="guideline", url=url + "/guidelines", mime_type="text/plain",
                         text_content=text, is_demo=True)
    db.add(doc)
    db.flush()
    rules = []
    for r in spec["rules"]:
        quote = f"{'Not eligible if: ' if r['kind'] == 'exclusion' else ''}{r['label']}"
        ev = SchemeSourceEvidence(scheme_id=s.id, document_id=doc.id, field_name=f"rule:{r['rule_key']}",
                                  quote=quote, url=doc.url)
        db.add(ev)
        db.flush()
        rules.append({**r, "evidence_id": ev.id})
    payload = {
        "summary": spec["summary"], "description": spec["summary"] + " (Synthetic demonstration record.)",
        "official_url": url, "application_url": url + "/apply", "country": spec.get("country", "India"),
        "geographic_scope": spec["scope"], "eligible_states": spec.get("states", []),
        "accepts_indian_applicants": spec.get("accepts_indian"), "applicant_types": spec["applicants"],
        "support_types": spec["support"], "funding_type": spec["funding_type"],
        "funding_min": spec.get("min"), "funding_max": spec.get("max"),
        "currency": spec.get("currency", "INR") if spec.get("max") else None,
        "funding_notes": "Illustrative amount – synthetic demonstration data." if spec.get("max") else None,
        "trl_min": spec.get("trl", (None, None))[0], "trl_max": spec.get("trl", (None, None))[1],
        "eligibility_text": None,
        "required_documents": [{"code": c, "name": DOCUMENT_TYPES[c], "mandatory": True} for c in spec["documents"]],
        "application_procedure": spec["procedure"],
        "opens_at": (today + dt.timedelta(days=spec["opens"])).isoformat() if spec.get("opens") is not None else None,
        "closes_at": (today + dt.timedelta(days=spec["closes"])).isoformat() if spec.get("closes") is not None else None,
        "deadline_type": spec.get("deadline_type", "fixed"),
        "contact": {"email": "demo-helpdesk@example.org", "note": "synthetic"},
        "sectors": spec["sectors"], "stages": spec["stages"], "categories": spec["categories"], "rules": rules,
    }
    apply_payload(db, s, payload)
    for f in ("funding_max", "closes_at", "applicant_types"):
        db.add(SchemeSourceEvidence(scheme_id=s.id, document_id=doc.id, field_name=f,
                                    quote="See 'Funding support' / 'Important dates' / 'Eligibility' sections",
                                    url=doc.url))
    if publish_it:
        publish(db, s, admin_id, notify=False)
    else:
        s.lifecycle_status = "draft"
        s.application_status = compute_application_status(s)
    return s


def _mk_user(db, email, name, role, inst=None, demo=True) -> User:
    u = db.scalar(select(User).where(User.email == email))
    if u:
        return u
    u = User(email=email, password_hash=hash_password(D.DEMO_PASSWORD), full_name=name,
             role_id=db.scalar(select(Role.id).where(Role.name == role)), institution_id=inst.id if inst else None,
             email_verified=True, is_demo=demo, consent_privacy_at=utcnow(), consent_version="2026-12",
             consent_institution_analytics=inst is not None)
    db.add(u)
    db.flush()
    get_prefs(db, u.id)
    return u


def _mk_project(db, user: User, p: dict, today) -> InnovationProject:
    p = dict(p)
    sectors = p.pop("sectors", [])
    yrs = p.pop("incorporation_years_ago", None)
    proj = InnovationProject(user_id=user.id, **p)
    if yrs:
        proj.incorporation_date = today - dt.timedelta(days=int(365.25 * yrs))
    proj.sectors = list(db.scalars(select(InnovationSector).where(InnovationSector.code.in_(sectors))))
    db.add(proj)
    db.flush()
    user.active_project_id = proj.id
    return proj


def seed_demo(db: Session) -> dict:
    today = dt.date.today()
    orgs = {}
    for name, short, otype, level, state in D.DEMO_ORGS:
        o = db.scalar(select(FundingOrganisation).where(FundingOrganisation.name == name))
        if not o:
            o = FundingOrganisation(name=name, short_name=short, org_type=otype, level=level, state=state,
                                    country="India", website_url="https://example.org/demo",
                                    verification_status="verified", is_demo=True,
                                    notes="SYNTHETIC organisation for demonstration only.")
            db.add(o)
            db.flush()
        orgs[name] = o
    src = db.scalar(select(SourceRegistry).where(SourceRegistry.name == "Demo document set (synthetic)"))
    if not src:
        src = SourceRegistry(name="Demo document set (synthetic)", url="https://example.org/demo", source_type="manual",
                             level="national", active=False, verification_status="verified", is_demo=True,
                             notes="Synthetic guidelines used for demonstration and automated tests.")
        db.add(src)
        db.flush()
    inst_name, itype, istate, idist = D.DEMO_INSTITUTION
    inst = db.scalar(select(Institution).where(Institution.name == inst_name))
    if not inst:
        inst = Institution(name=inst_name, institution_type=itype, state=istate, district=idist, is_demo=True)
        db.add(inst)
        db.flush()

    staff = {}
    for email, name, role in D.STAFF:
        staff[role] = _mk_user(db, email, name, role, inst if role == "institution_admin" else None)
    admin = staff["admin"]

    if db.scalar(select(Scheme.id).where(Scheme.is_demo.is_(True))):
        return {"skipped": "demo schemes already present"}
    schemes = {}
    for spec in D.DEMO_SCHEMES:
        schemes[spec["slug"]] = create_demo_scheme(db, spec, orgs, src, admin.id, today)
    create_demo_scheme(db, D.CONFLICTING_DRAFT, orgs, src, admin.id, today, publish_it=False)

    persona_users = {}
    for p in D.PERSONAS:
        u = _mk_user(db, p["email"], p["name"], "user", inst if p["profile"].get("has_institutional_affiliation") else None)
        db.add(InnovationProfile(user_id=u.id, onboarding_completed=True,
                                 institution_name=inst_name if p["profile"].get("has_institutional_affiliation") else None,
                                 **p["profile"]))
        _mk_project(db, u, p["project"], today)
        persona_users[p["email"].split(".")[0]] = u
    db.flush()

    # Ananya saves two opportunities and sets reminders; tracks one application.
    ananya, meera, arjun = persona_users["ananya"], persona_users["meera"], persona_users["arjun"]
    for slug in ("agritech-prototype-grant", "seed-support", "innovation-prototype-grant", "poc-lab-access-grant"):
        db.add(SavedOpportunity(user_id=ananya.id, scheme_id=schemes[slug].id, project_id=ananya.active_project_id))
        schedule_reminders(db, ananya.id, schemes[slug])
    db.add(ApplicationTracking(user_id=ananya.id, scheme_id=schemes["agritech-prototype-grant"].id,
                               project_id=ananya.active_project_id, status="preparing_documents",
                               history=[{"status": "interested", "at": utcnow().isoformat()},
                                        {"status": "preparing_documents", "at": utcnow().isoformat()}]))
    db.add(SavedOpportunity(user_id=meera.id, scheme_id=schemes["faculty-patent-facilitation"].id))
    db.add(SavedOpportunity(user_id=arjun.id, scheme_id=schemes["export-market-entry"].id))
    schedule_reminders(db, arjun.id, schemes["export-market-entry"])
    db.flush()

    # Version 2 of the seed-support scheme: now open to student teams (PDF p.9 example alert).
    seed = schemes["seed-support"]
    spec = next(x for x in D.DEMO_SCHEMES if x["slug"] == "seed-support")
    new_rules = [{"rule_key": r.rule_key, "label": r.label, "mandatory": r.mandatory, "kind": r.kind,
                  "expression": r.expression, "evidence_id": r.evidence_id} for r in seed.rules]
    new_rules[0]["label"] = "Applicant is a startup founder, entrepreneur or student team"
    new_rules[0]["expression"] = {"fact": "applicant_type", "op": "in", "value": spec["v2_applicants"]}
    apply_payload(db, seed, {"rules": new_rules, "applicant_types": spec["v2_applicants"]})
    publish(db, seed, admin.id, notify=True)

    notify(db, ananya.id, "new_match", "New scheme announced: Demo Proof-of-Concept Lab Access Grant",
           "A new call matches your sector and stage. Opens soon – set a reminder.",
           f"seed_new_match:{ananya.id}", schemes["poc-lab-access-grant"].id,
           f"/schemes/{schemes['poc-lab-access-grant'].id}", force=True)

    # Synthetic cohort for the institutional dashboard
    rnd = random.Random(42)
    sector_pool = ["agritech", "healthcare", "ai_ml", "edtech", "clean_energy", "robotics", "fintech", "biotech"]
    stage_pool = ["idea", "idea", "poc", "poc", "prototype", "prototype", "startup_formation", "business_growth"]
    statuses = ["interested", "preparing_documents", "ready_to_apply", "applied", "under_review", "selected",
                "rejected"]
    published = [s for s in schemes.values() if s.application_status != "closed"]
    for i in range(18):
        atype = "student" if i < 12 else ("faculty" if i < 16 else "researcher")
        u = _mk_user(db, f"cohort{i + 1:02d}.demo@startupconnect.example", f"Demo cohort member {i + 1}", "user", inst)
        db.add(InnovationProfile(user_id=u.id, applicant_type=atype, country="India", state="Maharashtra",
                                 district="Pune", has_institutional_affiliation=True, onboarding_completed=True,
                                 institution_name=inst_name))
        proj = _mk_project(db, u, {"title": f"Demo cohort project {i + 1}", "sectors": [rnd.choice(sector_pool)],
                                   "stage_code": rnd.choice(stage_pool), "support_needed": ["prototype_funding"]},
                           today)
        for sch in rnd.sample(published, 2):
            st = rnd.choice(statuses)
            db.add(ApplicationTracking(user_id=u.id, scheme_id=sch.id, project_id=proj.id, status=st,
                                       reported_outcome_amount=(float(sch.funding_max) * 0.5 if st == "selected"
                                                                and sch.funding_max else None),
                                       history=[{"status": st, "at": utcnow().isoformat()}]))
    db.commit()
    return {"schemes": len(schemes), "personas": len(persona_users)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="Drop and recreate all tables first")
    ap.add_argument("--no-demo", action="store_true", help="Seed reference data only")
    args = ap.parse_args()
    if args.reset:
        Base.metadata.drop_all(get_engine())
    init_db()
    db = SessionLocal()
    try:
        seed_reference(db)
        seed_candidate_sources(db)
        db.commit()
        out = {"reference": "ok"}
        if not args.no_demo:
            out["demo"] = seed_demo(db)
        print("Seed complete:", out)
        if not args.no_demo:
            print(f"Demo accounts use the password: {D.DEMO_PASSWORD}")
            for email, _, role in D.STAFF:
                print(f"  {role:18s} {email}")
            for p in D.PERSONAS:
                print(f"  {'persona':18s} {p['email']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
