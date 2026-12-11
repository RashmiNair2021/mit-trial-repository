"""Deterministic, LLM-independent eligibility engine.

Rule language (stored as JSON in ``scheme_eligibility_rules.expression``)::

    {"all": [expr, ...]}            AND
    {"any": [expr, ...]}            OR
    {"not": expr}                   NOT
    {"fact": "<fact>", "op": "<op>", "value": <value>}   leaf

Leaf operators: eq, ne, in, not_in, intersects, gte, gt, lte, lt, between,
is_true, is_false, date_before, date_after.

Evaluation uses three-valued (Kleene) logic: TRUE, FALSE, UNKNOWN. A fact
that the user has not provided yields UNKNOWN, never FALSE, so missing
information leads to *More information needed* rather than a wrong
*Not eligible*.

Each rule is either ``kind="eligibility"`` (must evaluate TRUE) or
``kind="exclusion"`` (describes an excluded situation; must evaluate FALSE).

Classification (PDF p.8):
* ``not_eligible``        – at least one mandatory criterion clearly fails
* ``more_info_needed``    – none fail, but at least one mandatory criterion is UNKNOWN
* ``potentially_eligible``– all known mandatory criteria are satisfied
Missing *application documents* are reported separately and never change
the eligibility status.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.core.vocab import DOCUMENT_TYPES, FACT_FIELDS, STAGE_ORDER

ENGINE_VERSION = "1.1.0"
DISCLAIMER = ("StartupConnect provides preliminary eligibility guidance. The respective funding authority "
              "makes the final eligibility and funding decision.")

LEAF_OPS = {"eq", "ne", "in", "not_in", "intersects", "gte", "gt", "lte", "lt", "between",
            "is_true", "is_false", "date_before", "date_after"}


class TV(Enum):
    TRUE = "true"
    FALSE = "false"
    UNKNOWN = "unknown"


def _and(vals: list[TV]) -> TV:
    if any(v is TV.FALSE for v in vals):
        return TV.FALSE
    if any(v is TV.UNKNOWN for v in vals):
        return TV.UNKNOWN
    return TV.TRUE


def _or(vals: list[TV]) -> TV:
    if any(v is TV.TRUE for v in vals):
        return TV.TRUE
    if any(v is TV.UNKNOWN for v in vals):
        return TV.UNKNOWN
    return TV.FALSE


def _not(v: TV) -> TV:
    return {TV.TRUE: TV.FALSE, TV.FALSE: TV.TRUE, TV.UNKNOWN: TV.UNKNOWN}[v]


class RuleSyntaxError(ValueError):
    pass


def _norm(v: Any) -> Any:
    return v.strip().lower() if isinstance(v, str) else v


def _to_date(v: Any) -> dt.date | None:
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _fact_value(fact: str, facts: dict) -> Any:
    v = facts.get(fact)
    if fact == "stage" and isinstance(v, str):
        return v
    return v


def eval_leaf(node: dict, facts: dict, missing: set[str]) -> TV:
    fact, op, value = node.get("fact"), node.get("op"), node.get("value")
    if op not in LEAF_OPS:
        raise RuleSyntaxError(f"Unknown operator: {op}")
    v = _fact_value(fact, facts)
    if v is None or (isinstance(v, list) and len(v) == 0 and op in {"intersects", "in", "not_in"}):
        missing.add(fact)
        return TV.UNKNOWN

    def tv(b: bool) -> TV:
        return TV.TRUE if b else TV.FALSE

    if fact == "stage" and op in {"gte", "gt", "lte", "lt", "between"}:
        # Stage comparisons use lifecycle order.
        v = STAGE_ORDER.get(v)
        value = [STAGE_ORDER.get(x) for x in value] if isinstance(value, list) else STAGE_ORDER.get(value)
        if v is None or value is None:
            missing.add(fact)
            return TV.UNKNOWN

    if op == "eq":
        return tv(_norm(v) == _norm(value))
    if op == "ne":
        return tv(_norm(v) != _norm(value))
    if op in {"in", "not_in"}:
        options = {_norm(x) for x in (value or [])}
        vals = {_norm(x) for x in v} if isinstance(v, list) else {_norm(v)}
        hit = bool(vals & options)
        return tv(hit if op == "in" else not hit)
    if op == "intersects":
        vals = {_norm(x) for x in (v if isinstance(v, list) else [v])}
        return tv(bool(vals & {_norm(x) for x in value}))
    if op in {"is_true", "is_false"}:
        return tv(bool(v) is (op == "is_true"))
    if op in {"date_before", "date_after"}:
        a, b = _to_date(v), _to_date(value)
        if a is None or b is None:
            missing.add(fact)
            return TV.UNKNOWN
        return tv(a < b if op == "date_before" else a > b)
    try:
        num = float(v)
    except (TypeError, ValueError):
        missing.add(fact)
        return TV.UNKNOWN
    if op == "gte":
        return tv(num >= float(value))
    if op == "gt":
        return tv(num > float(value))
    if op == "lte":
        return tv(num <= float(value))
    if op == "lt":
        return tv(num < float(value))
    if op == "between":
        lo, hi = value
        return tv((lo is None or num >= float(lo)) and (hi is None or num <= float(hi)))
    raise RuleSyntaxError(op)


def evaluate(expr: dict, facts: dict, missing: set[str] | None = None) -> TV:
    missing = missing if missing is not None else set()
    if not isinstance(expr, dict):
        raise RuleSyntaxError("Rule expression must be an object")
    if "all" in expr:
        return _and([evaluate(e, facts, missing) for e in expr["all"]])
    if "any" in expr:
        return _or([evaluate(e, facts, missing) for e in expr["any"]])
    if "not" in expr:
        return _not(evaluate(expr["not"], facts, missing))
    if "fact" in expr:
        return eval_leaf(expr, facts, missing)
    raise RuleSyntaxError(f"Unrecognised rule node: {list(expr)}")


# ---------------------------------------------------------------------------
# Validation & conflict detection (used by the admin rule editor)
# ---------------------------------------------------------------------------
def _leaves(expr: dict, path_and: bool = True) -> list[tuple[dict, bool]]:
    """Return leaves with a flag telling whether they are conjunctive (AND-only path)."""
    if "all" in expr:
        return [x for e in expr["all"] for x in _leaves(e, path_and)]
    if "any" in expr:
        return [x for e in expr["any"] for x in _leaves(e, False)]
    if "not" in expr:
        return [x for x in _leaves(expr["not"], False)]
    return [(expr, path_and)]


def validate_expression(expr: Any) -> list[str]:
    errors: list[str] = []

    def walk(node: Any, depth: int = 0):
        if depth > 12:
            errors.append("Rule nesting is too deep")
            return
        if not isinstance(node, dict):
            errors.append("Each rule node must be an object")
            return
        keys = set(node)
        if keys & {"all", "any"}:
            k = "all" if "all" in node else "any"
            if not isinstance(node[k], list) or not node[k]:
                errors.append(f"'{k}' must be a non-empty list")
                return
            for c in node[k]:
                walk(c, depth + 1)
        elif "not" in keys:
            walk(node["not"], depth + 1)
        elif "fact" in keys:
            if node["fact"] not in FACT_FIELDS:
                errors.append(f"Unknown fact '{node['fact']}'")
            if node.get("op") not in LEAF_OPS:
                errors.append(f"Unknown operator '{node.get('op')}'")
            if node.get("op") in {"in", "not_in", "intersects"} and not isinstance(node.get("value"), list):
                errors.append(f"Operator '{node.get('op')}' requires a list value")
            if node.get("op") == "between" and not (isinstance(node.get("value"), list) and len(node["value"]) == 2):
                errors.append("Operator 'between' requires [min, max]")
        else:
            errors.append(f"Unrecognised node keys: {sorted(keys)}")

    walk(expr)
    return errors


def detect_conflicts(rules: list[dict]) -> list[str]:
    """Find mandatory eligibility constraints that can never be satisfied together."""
    by_fact: dict[str, list[dict]] = {}
    for r in rules:
        if not r.get("mandatory", True) or r.get("kind", "eligibility") != "eligibility":
            continue
        for leaf, conj in _leaves(r["expression"]):
            if conj and "fact" in leaf:
                by_fact.setdefault(leaf["fact"], []).append({**leaf, "_rule": r.get("rule_key")})
    conflicts = []
    for fact, leaves in by_fact.items():
        allowed: set | None = None
        lo, hi = float("-inf"), float("inf")
        truth: set[str] = set()
        for lf in leaves:
            op, val = lf["op"], lf.get("value")
            if op in {"in", "eq"}:
                vals = {_norm(x) for x in (val if isinstance(val, list) else [val])}
                allowed = vals if allowed is None else allowed & vals
            elif op in {"gte", "gt"} and fact != "stage":
                lo = max(lo, float(val))
            elif op in {"lte", "lt"} and fact != "stage":
                hi = min(hi, float(val))
            elif op == "between" and fact != "stage":
                if val[0] is not None:
                    lo = max(lo, float(val[0]))
                if val[1] is not None:
                    hi = min(hi, float(val[1]))
            elif op in {"is_true", "is_false"}:
                truth.add(op)
        if allowed is not None and not allowed:
            conflicts.append(f"Conflicting criteria for '{fact}': no value satisfies all 'in/eq' constraints")
        if lo > hi:
            conflicts.append(f"Conflicting numeric range for '{fact}': minimum {lo} exceeds maximum {hi}")
        if len(truth) == 2:
            conflicts.append(f"Conflicting criteria for '{fact}': must be both true and false")
    return conflicts


# ---------------------------------------------------------------------------
# Scheme assessment
# ---------------------------------------------------------------------------
@dataclass
class CriterionResult:
    rule_key: str
    label: str
    mandatory: bool
    kind: str
    outcome: str  # met | not_met | unknown
    missing_facts: list[str] = field(default_factory=list)
    evidence: dict | None = None

    def as_dict(self) -> dict:
        return {
            "rule_key": self.rule_key, "label": self.label, "mandatory": self.mandatory, "kind": self.kind,
            "outcome": self.outcome, "missing_facts": self.missing_facts, "evidence": self.evidence,
            "questions": [{"fact": f, **{k: FACT_FIELDS[f][k] for k in ("label", "question", "type")},
                           "options": FACT_FIELDS[f].get("options")} for f in self.missing_facts if f in FACT_FIELDS],
        }


def assess(rules: list[dict], facts: dict, required_documents: list[dict] | None = None,
           available_documents: list[str] | None = None, application_status: str | None = None,
           has_verified_rules: bool = True) -> dict:
    """Assess one scheme.

    ``rules``: dicts with rule_key, label, mandatory, kind, expression, evidence.
    """
    results: list[CriterionResult] = []
    conflicts = detect_conflicts(rules)
    for r in rules:
        missing: set[str] = set()
        try:
            v = evaluate(r["expression"], facts, missing)
        except RuleSyntaxError:
            v = TV.UNKNOWN
        if r.get("kind", "eligibility") == "exclusion":
            outcome = {TV.TRUE: "not_met", TV.FALSE: "met", TV.UNKNOWN: "unknown"}[v]
        else:
            outcome = {TV.TRUE: "met", TV.FALSE: "not_met", TV.UNKNOWN: "unknown"}[v]
        results.append(CriterionResult(
            rule_key=r["rule_key"], label=r["label"], mandatory=r.get("mandatory", True),
            kind=r.get("kind", "eligibility"), outcome=outcome,
            missing_facts=sorted(missing) if outcome == "unknown" else [], evidence=r.get("evidence"),
        ))

    mandatory = [c for c in results if c.mandatory]
    if any(c.outcome == "not_met" for c in mandatory):
        status = "not_eligible"
    elif conflicts or not has_verified_rules or not rules or any(c.outcome == "unknown" for c in mandatory):
        status = "more_info_needed"
    else:
        status = "potentially_eligible"

    avail = set(available_documents or [])
    missing_docs = [
        {"code": d.get("code"), "name": d.get("name") or DOCUMENT_TYPES.get(d.get("code"), d.get("code")),
         "mandatory": d.get("mandatory", True)}
        for d in (required_documents or []) if d.get("code") not in avail
    ]
    info_needed: dict[str, dict] = {}
    for c in mandatory:
        for f in c.missing_facts:
            if f in FACT_FIELDS:
                info_needed[f] = {"fact": f, "label": FACT_FIELDS[f]["label"],
                                  "question": FACT_FIELDS[f]["question"], "type": FACT_FIELDS[f]["type"],
                                  "options": FACT_FIELDS[f].get("options")}

    known_mandatory = [c for c in mandatory if c.outcome != "unknown"]
    satisfied_ratio = (sum(c.outcome == "met" for c in mandatory) / len(mandatory)) if mandatory else 0.0

    notices = []
    if not rules or not has_verified_rules:
        notices.append("No verified structured eligibility criteria are available for this scheme yet. "
                       "Read the official guidelines before applying.")
    if conflicts:
        notices.append("The recorded criteria for this scheme appear to conflict; an administrator has been "
                       "asked to review them. Treat this assessment with caution.")
    if application_status == "closed":
        notices.append("Applications for this scheme are currently closed.")
    elif application_status == "unknown":
        notices.append("The application window for this scheme is not confirmed.")

    return {
        "status": status,
        "engine_version": ENGINE_VERSION,
        "criteria": [c.as_dict() for c in results],
        "satisfied": [c.as_dict() for c in results if c.outcome == "met"],
        "not_satisfied": [c.as_dict() for c in results if c.outcome == "not_met"],
        "unknown": [c.as_dict() for c in results if c.outcome == "unknown"],
        "information_required": list(info_needed.values()),
        "missing_documents": missing_docs,
        "mandatory_total": len(mandatory),
        "mandatory_known": len(known_mandatory),
        "mandatory_satisfied_ratio": round(satisfied_ratio, 3),
        "conflicts": conflicts,
        "notices": notices,
        "next_steps": _next_steps(status, info_needed, missing_docs, application_status),
        "disclaimer": DISCLAIMER,
    }


def _next_steps(status: str, info: dict, docs: list[dict], app_status: str | None) -> list[str]:
    steps = []
    if status == "not_eligible":
        steps.append("Review the unmet criterion; look at related opportunities for your stage instead.")
    if info:
        steps.append("Answer the follow-up questions so we can complete the assessment: "
                     + ", ".join(v["label"] for v in info.values()) + ".")
    if docs:
        steps.append("Prepare the missing documents: " + ", ".join(d["name"] for d in docs) + ".")
    if status != "not_eligible":
        if app_status in ("open", "rolling"):
            steps.append("Read the official guidelines and apply on the official portal.")
        elif app_status == "upcoming":
            steps.append("Save this opportunity and set a reminder for when applications open.")
        else:
            steps.append("Check the official source for the current application window.")
    return steps


# ---------------------------------------------------------------------------
# Facts builder
# ---------------------------------------------------------------------------
def build_facts(profile: Any | None, project: Any | None, today: dt.date | None = None) -> dict:
    """Merge person-level and project-level information into engine facts."""
    today = today or dt.date.today()
    f: dict[str, Any] = {k: None for k in FACT_FIELDS}
    if profile is not None:
        f["applicant_type"] = profile.applicant_type
        f["country"] = profile.country
        f["state"] = profile.state
        f["age"] = profile.age
        f["has_institutional_affiliation"] = profile.has_institutional_affiliation
        for k, v in (profile.extra_facts or {}).items():
            if k in FACT_FIELDS and v is not None:
                f[k] = v
    if project is not None:
        f["sectors"] = [s.code for s in project.sectors] or None
        f["stage"] = project.stage_code
        f["trl"] = project.trl
        for k in ("startup_registered", "dpiit_recognised", "team_size", "patent_status", "has_customers",
                  "exports_or_intl_customers", "previous_govt_grant"):
            f[k] = getattr(project, k)
        for k in ("annual_revenue_inr", "previous_funding_inr", "funding_requirement_inr"):
            val = getattr(project, k)
            f[k] = float(val) if val is not None else None
        if project.incorporation_date:
            f["company_age_years"] = round((today - project.incorporation_date).days / 365.25, 2)
        elif project.startup_registered is False:
            f["company_age_years"] = 0.0
        docs = set(project.available_documents or [])
        for d in ("institution_endorsement", "mentor_endorsement"):
            if d in docs:
                f[d] = True
        for k, v in (project.extra_facts or {}).items():
            if k in FACT_FIELDS and v is not None:
                f[k] = v
    return f


def rules_from_scheme(scheme: Any) -> list[dict]:
    out = []
    for r in scheme.rules:
        ev = None
        if r.evidence is not None:
            ev = {"quote": r.evidence.quote, "url": r.evidence.url, "page": r.evidence.page,
                  "evidence_id": r.evidence.id}
        out.append({"rule_key": r.rule_key, "label": r.label, "mandatory": r.mandatory, "kind": r.kind,
                    "expression": r.expression, "evidence": ev})
    return out


def assess_scheme(scheme: Any, facts: dict, available_documents: list[str] | None) -> dict:
    return assess(
        rules_from_scheme(scheme), facts, scheme.required_documents, available_documents,
        application_status=scheme.application_status,
        has_verified_rules=scheme.verification_status == "verified",
    )
