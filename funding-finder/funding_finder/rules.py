"""Deterministic, rule-based eligibility decisions.

Rules live in config/rules.yaml. Each rule compares one field of an
Opportunity with one field of your profile using a fixed operator and returns
PASS, FAIL or UNKNOWN with a human-readable reason.

Verdict:
  * any hard rule FAILs              -> NOT ELIGIBLE
  * else any hard rule is UNKNOWN    -> NEEDS REVIEW (read the call yourself)
  * else                             -> ELIGIBLE
Soft rules never change the verdict; the number that PASS is the ranking score.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Callable

from .models import Decision, Opportunity, RuleResult

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"

WILDCARDS = {"any", "all", "global"}


def _as_set(v: Any) -> set[str]:
    if v is None:
        return set()
    if isinstance(v, (list, tuple, set)):
        return {str(x).lower() for x in v}
    return {str(v).lower()}


def _unspecified(rule: dict, what: str) -> tuple[str, str]:
    outcome = rule.get("when_unspecified", "unknown").upper()
    if outcome not in (PASS, FAIL, UNKNOWN):
        raise ValueError(f"rule {rule['id']}: bad when_unspecified {outcome!r}")
    reason = {PASS: f"call states no {what} restriction",
              FAIL: f"call does not state {what}",
              UNKNOWN: f"call does not state {what}; check manually"}[outcome]
    return outcome, reason


# Each operator: (rule, opportunity value, profile value, ctx) -> (outcome, reason)
def op_deadline_not_passed(rule, opp_v, prof_v, ctx):
    if opp_v is None:
        return _unspecified(rule, "a deadline")
    today: date = ctx["today"]
    min_days = int(rule.get("min_days_left", 0))
    days = (opp_v - today).days
    if days < 0:
        return FAIL, f"deadline {opp_v.isoformat()} has passed"
    if days < min_days:
        return FAIL, f"only {days} day(s) left before {opp_v.isoformat()} (need {min_days})"
    return PASS, f"deadline {opp_v.isoformat()} ({days} days left)"


def op_includes_profile(rule, opp_v, prof_v, ctx):
    """The call's allowed set must contain one of the profile's values."""
    allowed = _as_set(opp_v)
    if not allowed:
        return _unspecified(rule, rule.get("label", rule["opportunity_field"]))
    mine = _as_set(prof_v)
    if not mine:
        return UNKNOWN, f"profile has no '{rule['profile_field']}'"
    if allowed & WILDCARDS:
        return PASS, f"open to all ({', '.join(sorted(allowed))})"
    common = allowed & mine
    if common:
        return PASS, f"matches {', '.join(sorted(common))}"
    return FAIL, f"call is for {', '.join(sorted(allowed))}; you are {', '.join(sorted(mine))}"


def op_limit_at_least_profile(rule, opp_v, prof_v, ctx):
    """The call's maximum (e.g. max age) must be >= the profile value."""
    if opp_v is None:
        return _unspecified(rule, rule.get("label", rule["opportunity_field"]))
    if prof_v is None:
        return UNKNOWN, f"profile has no '{rule['profile_field']}'"
    if float(prof_v) <= float(opp_v):
        return PASS, f"limit {opp_v}, yours {prof_v}"
    return FAIL, f"limit {opp_v}, yours {prof_v}"


def op_minimum_at_most_profile(rule, opp_v, prof_v, ctx):
    """The call's minimum (e.g. min age) must be <= the profile value."""
    if opp_v is None:
        return _unspecified(rule, rule.get("label", rule["opportunity_field"]))
    if prof_v is None:
        return UNKNOWN, f"profile has no '{rule['profile_field']}'"
    if float(prof_v) >= float(opp_v):
        return PASS, f"minimum {opp_v}, yours {prof_v}"
    return FAIL, f"minimum {opp_v}, yours {prof_v}"


def op_flag_requires_profile(rule, opp_v, prof_v, ctx):
    """If the call sets this flag, the profile must have it too."""
    if not opp_v:
        return _unspecified(rule, rule.get("label", rule["opportunity_field"]))
    if prof_v is True:
        return PASS, "requirement met"
    if prof_v is None:
        return UNKNOWN, f"call requires '{rule['profile_field']}'; profile does not say"
    return FAIL, f"call requires '{rule['profile_field']}'"


def op_amount_at_least(rule, opp_v, prof_v, ctx):
    """The call's maximum award, converted to the profile currency, must be >= profile minimum."""
    opp = ctx["opportunity"]
    if opp_v is None:
        return _unspecified(rule, "an amount")
    if prof_v is None:
        return PASS, "no minimum amount in profile"
    fx: dict = ctx["profile"].get("fx_rates", {})
    target = ctx["profile"].get("currency", "INR")
    cur = opp.currency or target
    rate = 1.0 if cur == target else fx.get(cur)
    if rate is None:
        return UNKNOWN, f"no exchange rate for {cur} in profile fx_rates"
    value = float(opp_v) * float(rate)
    if value >= float(prof_v):
        return PASS, f"up to {value:,.0f} {target}"
    return FAIL, f"up to {value:,.0f} {target}, below your minimum {float(prof_v):,.0f}"


def op_overlaps_profile(rule, opp_v, prof_v, ctx):
    """Soft topical match: call and profile share at least one value."""
    a, b = _as_set(opp_v), _as_set(prof_v)
    if not a:
        return _unspecified(rule, rule.get("label", rule["opportunity_field"]))
    if not b:
        return UNKNOWN, f"profile has no '{rule['profile_field']}'"
    common = a & b
    if common:
        return PASS, f"shared: {', '.join(sorted(common))}"
    return FAIL, f"call is about {', '.join(sorted(a))}"


OPERATORS: dict[str, Callable] = {
    "deadline_not_passed": op_deadline_not_passed,
    "includes_profile": op_includes_profile,
    "limit_at_least_profile": op_limit_at_least_profile,
    "minimum_at_most_profile": op_minimum_at_most_profile,
    "flag_requires_profile": op_flag_requires_profile,
    "amount_at_least": op_amount_at_least,
    "overlaps_profile": op_overlaps_profile,
}


def validate_rules(rules: list[dict]) -> None:
    seen = set()
    for r in rules:
        for key in ("id", "op", "opportunity_field", "severity"):
            if key not in r:
                raise ValueError(f"rule {r.get('id', '?')} is missing '{key}'")
        if r["op"] not in OPERATORS:
            raise ValueError(f"rule {r['id']}: unknown op {r['op']!r}; choose from {sorted(OPERATORS)}")
        if r["severity"] not in ("hard", "soft"):
            raise ValueError(f"rule {r['id']}: severity must be 'hard' or 'soft'")
        if r["id"] in seen:
            raise ValueError(f"duplicate rule id {r['id']}")
        seen.add(r["id"])


def evaluate(opp: Opportunity, profile: dict, rules: list[dict], today: date | None = None) -> Decision:
    ctx = {"today": today or date.today(), "profile": profile, "opportunity": opp}
    results: list[RuleResult] = []
    for rule in rules:
        if rule.get("enabled", True) is False:
            continue
        opp_v = getattr(opp, rule["opportunity_field"])
        prof_v = profile.get(rule["profile_field"]) if rule.get("profile_field") else None
        outcome, reason = OPERATORS[rule["op"]](rule, opp_v, prof_v, ctx)
        results.append(RuleResult(rule["id"], rule.get("description", rule["id"]), rule["severity"], outcome, reason))

    hard = [r for r in results if r.severity == "hard"]
    if any(r.outcome == FAIL for r in hard):
        verdict = "NOT ELIGIBLE"
    elif any(r.outcome == UNKNOWN for r in hard):
        verdict = "NEEDS REVIEW"
    else:
        verdict = "ELIGIBLE"
    score = sum(1 for r in results if r.severity == "soft" and r.outcome == PASS)
    return Decision(opp, verdict, score, results)


VERDICT_ORDER = {"ELIGIBLE": 0, "NEEDS REVIEW": 1, "NOT ELIGIBLE": 2}


def rank(decisions: list[Decision]) -> list[Decision]:
    """Stable, deterministic order: verdict, soft score, keyword relevance, deadline, title."""
    return sorted(
        decisions,
        key=lambda d: (
            VERDICT_ORDER[d.verdict],
            -d.score,
            -d.opportunity.relevance,
            d.opportunity.deadline or date.max,
            d.opportunity.title.lower(),
        ),
    )
