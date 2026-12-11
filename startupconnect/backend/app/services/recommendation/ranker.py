"""Transparent, configurable opportunity ranking.

The weights are *initial configurable parameters*, not validated values.
Administrators can change them (system setting ``ranking_weights``) during
the pilot. Mandatory eligibility is applied *before* ranking: schemes with a
failed mandatory criterion are never mixed into the ranked list, however
semantically similar they are. The match score is a relevance indicator,
not a probability of funding approval.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy.orm import Session

from app.core.vocab import SECTORS, STAGE_NAMES, STAGE_ORDER, SUPPORT_TYPES
from app.models import SystemSetting

DEFAULT_WEIGHTS = {
    "eligibility": 0.35, "sector": 0.20, "stage": 0.15, "funding": 0.10,
    "geography": 0.10, "deadline": 0.05, "support": 0.05,
}
WEIGHT_LABELS = {
    "eligibility": "Eligibility compatibility", "sector": "Innovation sector relevance",
    "stage": "Innovation stage compatibility", "funding": "Funding requirement compatibility",
    "geography": "Geographical relevance", "deadline": "Deadline relevance", "support": "User support preferences",
}


def get_weights(db: Session) -> dict:
    row = db.get(SystemSetting, "ranking_weights")
    w = dict(DEFAULT_WEIGHTS)
    if row and isinstance(row.value, dict):
        w.update({k: float(v) for k, v in row.value.items() if k in DEFAULT_WEIGHTS})
    total = sum(w.values()) or 1.0
    return {k: v / total for k, v in w.items()}


def _eligibility(assessment: dict) -> float:
    st = assessment["status"]
    if st == "potentially_eligible":
        return 1.0
    if st == "more_info_needed":
        return 0.3 + 0.5 * assessment.get("mandatory_satisfied_ratio", 0.0)
    return 0.0


def _sector(scheme_sectors: list[str], facts: dict) -> float:
    user = facts.get("sectors") or []
    if not scheme_sectors:
        return 0.6
    if not user:
        return 0.5
    return 1.0 if set(user) & set(scheme_sectors) else 0.0


def _stage(scheme_stages: list[str], facts: dict) -> float:
    st = facts.get("stage")
    if not scheme_stages:
        return 0.5
    if not st:
        return 0.5
    if st in scheme_stages:
        return 1.0
    o = STAGE_ORDER.get(st, 0)
    orders = [STAGE_ORDER.get(x, 0) for x in scheme_stages]
    if o + 1 in orders:
        return 0.6  # next stage – useful for planning ahead
    if o - 1 in orders:
        return 0.25
    return 0.0


def _funding(s: Any, facts: dict) -> float:
    req = facts.get("funding_requirement_inr")
    if req is None:
        return 0.5
    if s.funding_type == "non_financial":
        return 0.4
    mx = float(s.funding_max) if s.funding_max is not None and s.currency in (None, "INR") else None
    mn = float(s.funding_min) if s.funding_min is not None and s.currency in (None, "INR") else None
    if mx is None:
        return 0.5
    if req <= mx and (mn is None or req >= mn):
        return 1.0
    if req > mx:
        return round(max(0.2, mx / req), 3)
    return 0.4


def _geography(s: Any, facts: dict) -> float:
    state, country = facts.get("state"), (facts.get("country") or "India")
    if s.geographic_scope == "state":
        if not state:
            return 0.4
        return 1.0 if (not s.eligible_states or state in s.eligible_states) else 0.0
    if s.geographic_scope == "national":
        return 0.85 if country.lower() == (s.country or "India").lower() else 0.1
    if s.accepts_indian_applicants:
        return 0.6
    return 0.3 if s.accepts_indian_applicants is None else 0.0


def _deadline(s: Any, today: dt.date) -> tuple[float, str | None]:
    st = s.application_status
    if st == "open" and s.closes_at:
        days = (s.closes_at - today).days
        if days < 3:
            return 0.6, f"Closes in {days} day{'s' if days != 1 else ''} – act quickly"
        return (1.0 if days <= 60 else 0.85), f"Open – closes in {days} days"
    return {"rolling": (0.8, "Accepts applications on a rolling basis"),
            "upcoming": (0.6, "Opens soon – set a reminder"),
            "unknown": (0.4, None), "closed": (0.0, "Applications currently closed")}.get(st, (0.4, None))


def _support(s: Any, need: list[str]) -> float:
    if not need:
        return 0.5
    ov = set(need) & set(s.support_types or [])
    return min(1.0, 0.5 + 0.5 * len(ov) / len(need)) if ov else 0.0


def score_scheme(s: Any, assessment: dict, facts: dict, support_needed: list[str], weights: dict,
                 today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    sch_sectors = [x.code for x in s.sectors]
    sch_stages = [x.code for x in s.stages]
    d_score, d_reason = _deadline(s, today)
    comps = {
        "eligibility": _eligibility(assessment),
        "sector": _sector(sch_sectors, facts),
        "stage": _stage(sch_stages, facts),
        "funding": _funding(s, facts),
        "geography": _geography(s, facts),
        "deadline": d_score,
        "support": _support(s, support_needed),
    }
    score = round(100 * sum(weights[k] * comps[k] for k in comps), 1)

    reasons = []
    if assessment["status"] == "potentially_eligible":
        reasons.append("All known mandatory criteria appear to be met")
    elif assessment["status"] == "more_info_needed" and assessment["information_required"]:
        reasons.append("Some details are needed to complete the eligibility check")
    ov = set(facts.get("sectors") or []) & set(sch_sectors)
    if ov:
        reasons.append("Matches your sector: " + ", ".join(SECTORS[c][0] for c in ov if c in SECTORS))
    elif not sch_sectors:
        reasons.append("Open to all sectors")
    if facts.get("stage") in sch_stages:
        reasons.append(f"Supports your current stage: {STAGE_NAMES.get(facts['stage'])}")
    elif comps["stage"] == 0.6:
        reasons.append("Supports the next stage of your journey")
    sup = set(support_needed) & set(s.support_types or [])
    if sup:
        reasons.append("Offers support you asked for: " + ", ".join(SUPPORT_TYPES[x] for x in sup if x in SUPPORT_TYPES))
    if s.geographic_scope == "state" and comps["geography"] == 1.0:
        reasons.append(f"Available in {facts.get('state')}")
    if comps["funding"] == 1.0:
        reasons.append("Your funding requirement is within the stated range")
    if d_reason:
        reasons.append(d_reason)
    return {"score": score, "components": {k: round(v, 3) for k, v in comps.items()}, "reasons": reasons,
            "weights": weights}
