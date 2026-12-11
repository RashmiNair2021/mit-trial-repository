"""Opportunity discovery orchestrator.

User query / profile
  -> intent + structured filter extraction (rules, optionally LLM)
  -> metadata-filtered candidate set (SQL)
  -> hybrid retrieval (BM25 + dense, RRF) + reranking
  -> rule-based eligibility assessment (gates ranking)
  -> personalised ranking
"""
from __future__ import annotations

import datetime as dt
import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    EligibilityAssessment,
    InnovationProfile,
    InnovationProject,
    Recommendation,
    Scheme,
    SearchLog,
    User,
)
from app.services.eligibility.engine import ENGINE_VERSION, assess_scheme, build_facts
from app.services.recommendation.ranker import get_weights, score_scheme
from app.services.retrieval.hybrid import aggregate_by_scheme, retrieve_chunks
from app.services.retrieval.query import understand_query
from app.services.schemes import scheme_to_dict, visible_schemes_stmt

GROUP_ORDER = {"potentially_eligible": 0, "more_info_needed": 1, "not_eligible": 2}


def get_context(db: Session, user: User | None, project_id: int | None = None):
    if user is None:
        return None, None
    profile = db.scalar(select(InnovationProfile).where(InnovationProfile.user_id == user.id))
    pid = project_id or user.active_project_id
    project = None
    if pid:
        project = db.get(InnovationProject, pid)
        if project and project.user_id != user.id:
            project = None
    if project is None:
        project = db.scalar(select(InnovationProject).where(InnovationProject.user_id == user.id)
                            .order_by(InnovationProject.id).limit(1))
    return profile, project


def candidate_schemes(db: Session, f: dict, include_demo: bool | None = None) -> list[Scheme]:
    stmt = visible_schemes_stmt(include_demo)
    if f.get("scope"):
        stmt = stmt.where(Scheme.geographic_scope == f["scope"])
    if f.get("funding_type"):
        stmt = stmt.where(Scheme.funding_type.in_(f["funding_type"] if isinstance(f["funding_type"], list)
                                                  else [f["funding_type"]]))
    if f.get("status"):
        stmt = stmt.where(Scheme.application_status.in_(f["status"] if isinstance(f["status"], list)
                                                        else [f["status"]]))
    elif not f.get("include_closed", False):
        stmt = stmt.where(Scheme.application_status != "closed")
    if f.get("min_amount") is not None:
        stmt = stmt.where(Scheme.funding_max >= f["min_amount"])
    if f.get("max_amount") is not None:
        stmt = stmt.where((Scheme.funding_min.is_(None)) | (Scheme.funding_min <= f["max_amount"]))
    if f.get("deadline_before"):
        stmt = stmt.where(Scheme.closes_at <= dt.date.fromisoformat(str(f["deadline_before"])))
    if f.get("deadline_after"):
        stmt = stmt.where(Scheme.closes_at >= dt.date.fromisoformat(str(f["deadline_after"])))
    schemes = list(db.scalars(stmt))

    def keep(s: Scheme) -> bool:
        if f.get("state"):
            if s.geographic_scope == "state" and s.eligible_states and f["state"] not in s.eligible_states:
                return False
            if s.geographic_scope == "international":
                return False
        if f.get("applicant_type") and s.applicant_types and f["applicant_type"] not in s.applicant_types:
            return False
        if f.get("sector"):
            want = set(f["sector"] if isinstance(f["sector"], list) else [f["sector"]])
            if s.sectors and not want & {x.code for x in s.sectors}:
                return False
        if f.get("stage"):
            want = set(f["stage"] if isinstance(f["stage"], list) else [f["stage"]])
            if s.stages and not want & {x.code for x in s.stages}:
                return False
        if f.get("support_type"):
            want = set(f["support_type"] if isinstance(f["support_type"], list) else [f["support_type"]])
            if not want & set(s.support_types or []):
                return False
        if f.get("category"):
            if f["category"] not in {c.code for c in s.categories}:
                return False
        return True

    return [s for s in schemes if keep(s)]


def merge_query_facts(facts: dict, parsed: dict) -> dict:
    """Facts stated in the query ("I am a student from Maharashtra") override profile values."""
    out = dict(facts)
    for k in ("applicant_type", "state", "stage"):
        if parsed.get(k):
            out[k] = parsed[k]
    if parsed.get("state") and not out.get("country"):
        out["country"] = "India"
    if parsed.get("sectors"):
        out["sectors"] = sorted(set(parsed["sectors"]) | set(out.get("sectors") or []))
    return out


def search(db: Session, user: User | None, query: str | None, filters: dict | None = None,
           mode: str = "full", project_id: int | None = None, limit: int = 30, use_llm: bool = True,
           persist: bool = False, include_demo: bool | None = None, log_search: bool = True) -> dict:
    t0 = time.perf_counter()
    filters = {k: v for k, v in (filters or {}).items() if v not in (None, "", [])}
    query = (query or "").strip()
    understanding = understand_query(query, use_llm=use_llm) if query else {"parsed": {}, "rewritten": "",
                                                                             "method": "none"}
    parsed = understanding["parsed"]
    candidates = candidate_schemes(db, filters, include_demo)
    by_id = {s.id: s for s in candidates}

    relevance: dict[int, float] = {}
    evidence: dict[int, list] = {}
    if query:
        rq = understanding.get("rewritten") or query
        hits = retrieve_chunks(db, rq if mode != "keyword" else query, set(by_id), mode=mode, parsed=parsed, k=80)
        for sid, sc, hs in aggregate_by_scheme(hits, mode):
            relevance[sid] = sc
            evidence[sid] = [{"chunk_id": h.chunk_id, "section": h.section, "text": h.text[:400],
                              "source_url": h.source_url, "scores": {k: (round(v, 4) if v is not None else None)
                                                                     for k, v in h.scores.items()}}
                             for h in hs[:2]]
        ranked_ids = [sid for sid in sorted(relevance, key=lambda x: -relevance[x])]
    else:
        ranked_ids = list(by_id)

    profile, project = get_context(db, user, project_id)
    facts = build_facts(profile, project)
    if query:
        facts = merge_query_facts(facts, parsed)
    support_needed = list(project.support_needed or []) if project else []
    support_needed = sorted(set(support_needed) | set(parsed.get("support_types") or []))
    available_docs = list(project.available_documents or []) if project else []

    # Retrieval-only modes (used by the evaluation harness): no eligibility gating.
    if mode in ("keyword", "vector", "hybrid", "hybrid_rerank"):
        results = [{"scheme": scheme_to_dict(by_id[sid], brief=True), "relevance": round(relevance[sid], 4),
                    "evidence": evidence.get(sid, [])} for sid in ranked_ids[:limit]]
        return {"mode": mode, "results": results, "parsed": parsed, "understanding": understanding,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1)}

    weights = get_weights(db)
    max_rel = max(relevance.values()) if relevance else 0.0
    out = []
    for sid in ranked_ids:
        s = by_id[sid]
        a = assess_scheme(s, facts, available_docs)
        r = score_scheme(s, a, facts, support_needed, weights)
        rel = (relevance.get(sid, 0.0) / max_rel) if max_rel else None
        final = r["score"] if rel is None else round(0.5 * r["score"] + 50 * rel, 1)
        out.append({"scheme": scheme_to_dict(s, brief=True), "eligibility": a, "match_score": r["score"],
                    "rank_score": final, "relevance": round(rel, 4) if rel is not None else None,
                    "components": r["components"], "reasons": r["reasons"], "evidence": evidence.get(sid, [])})
    if filters.get("eligibility_status"):
        want = filters["eligibility_status"]
        want = want if isinstance(want, list) else [want]
        out = [o for o in out if o["eligibility"]["status"] in want]
    # Eligibility gating first, then score. Not-eligible results are listed separately.
    out.sort(key=lambda o: (GROUP_ORDER[o["eligibility"]["status"]], -o["rank_score"]))
    groups = {g: [o for o in out if o["eligibility"]["status"] == g] for g in GROUP_ORDER}
    latency = round((time.perf_counter() - t0) * 1000, 1)

    if persist and user is not None:
        persist_recommendations(db, user, project, out[:limit], weights, query)
    if log_search:
        db.add(SearchLog(user_id=user.id if user else None, query=query or None, filters=filters, mode=mode,
                         results_count=len(out), latency_ms=latency))
        db.commit()
    return {"mode": mode, "results": out[:limit], "total": len(out),
            "counts": {g: len(v) for g, v in groups.items()}, "parsed": parsed, "understanding": understanding,
            "facts_used": {k: v for k, v in facts.items() if v is not None}, "weights": weights,
            "latency_ms": latency}


def persist_recommendations(db: Session, user: User, project: InnovationProject | None, results: list[dict],
                            weights: dict, query: str | None) -> str:
    run_id = uuid.uuid4().hex[:16]
    for i, o in enumerate(results):
        s = o["scheme"]
        a = EligibilityAssessment(user_id=user.id, project_id=project.id if project else None, scheme_id=s["id"],
                                  scheme_version_id=s["current_version_id"], status=o["eligibility"]["status"],
                                  result=o["eligibility"], engine_version=ENGINE_VERSION)
        db.add(a)
        db.flush()
        db.add(Recommendation(run_id=run_id, user_id=user.id, project_id=project.id if project else None,
                              scheme_id=s["id"], scheme_version_id=s["current_version_id"], assessment_id=a.id,
                              score=o["match_score"], rank=i + 1, eligibility_status=o["eligibility"]["status"],
                              components=o["components"], reasons=o["reasons"], weights_snapshot=weights,
                              query=query))
    db.commit()
    return run_id


def assess_for_user(db: Session, user: User | None, scheme: Scheme, project_id: int | None = None,
                    persist: bool = True) -> dict[str, Any]:
    profile, project = get_context(db, user, project_id)
    facts = build_facts(profile, project)
    a = assess_scheme(scheme, facts, list(project.available_documents or []) if project else [])
    if persist and user is not None:
        db.add(EligibilityAssessment(user_id=user.id, project_id=project.id if project else None,
                                     scheme_id=scheme.id, scheme_version_id=scheme.current_version_id,
                                     status=a["status"], result=a,
                                     facts_snapshot={k: v for k, v in facts.items() if v is not None},
                                     engine_version=ENGINE_VERSION))
        db.commit()
    a["scheme_version_id"] = scheme.current_version_id
    a["project_id"] = project.id if project else None
    return a
