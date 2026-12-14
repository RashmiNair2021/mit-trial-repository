from datetime import date
from pathlib import Path

import pytest
import yaml

from funding_finder.models import Opportunity
from funding_finder.rules import evaluate, rank, validate_rules

RULES = yaml.safe_load((Path(__file__).parent.parent / "config" / "rules.yaml").read_text())["rules"]
TODAY = date(2027, 1, 10)
PROFILE = {"applicant_types": ["researcher", "university"], "country": "india", "region": "maharashtra",
           "sectors": ["ai", "healthcare"], "age": 40, "woman_led": False, "currency": "INR",
           "fx_rates": {"USD": 85}, "min_amount": 1_000_000}


def opp(**kw):
    base = dict(title="t", url="u", source="s", deadline=date(2027, 3, 1), applicant_types={"researcher"},
                countries={"india"}, sectors={"ai"}, amount_max=5_000_000, currency="INR")
    base.update(kw)
    return Opportunity(**base)


def verdict(o, profile=PROFILE):
    return evaluate(o, profile, RULES, today=TODAY)


def test_config_rules_are_valid():
    validate_rules(RULES)


def test_eligible():
    d = verdict(opp())
    assert d.verdict == "ELIGIBLE"
    assert d.score == 2


@pytest.mark.parametrize("change,rule_id", [
    (dict(deadline=date(2027, 1, 9)), "deadline"),
    (dict(applicant_types={"startup"}), "applicant_type"),
    (dict(countries={"usa"}), "country"),
    (dict(regions={"karnataka"}), "region"),
    (dict(women_only=True), "women_only"),
    (dict(age_max=35), "max_age"),
])
def test_each_hard_rule_can_reject(change, rule_id):
    d = verdict(opp(**change))
    assert d.verdict == "NOT ELIGIBLE"
    assert [r.rule_id for r in d.results if r.outcome == "FAIL"] == [rule_id]


def test_unknowns_need_review():
    d = verdict(opp(deadline=None, applicant_types=set()))
    assert d.verdict == "NEEDS REVIEW"


def test_global_wildcard_and_fx():
    d = verdict(opp(countries={"global"}, amount_max=20_000, currency="USD"))
    assert d.verdict == "ELIGIBLE"
    amount = next(r for r in d.results if r.rule_id == "amount")
    assert amount.outcome == "PASS"  # 20k USD * 85 = 1.7M INR >= 1M


def test_soft_rule_does_not_change_verdict():
    d = verdict(opp(sectors={"agriculture"}, amount_max=100))
    assert d.verdict == "ELIGIBLE"
    assert d.score == 0


def test_rank_order():
    a = verdict(opp(title="b"))
    b = verdict(opp(title="a", deadline=None))
    c = verdict(opp(title="c", countries={"usa"}))
    assert [d.opportunity.title for d in rank([c, b, a])] == ["b", "a", "c"]


def test_bad_rule_rejected():
    with pytest.raises(ValueError):
        validate_rules([{"id": "x", "op": "nope", "opportunity_field": "deadline", "severity": "hard"}])
