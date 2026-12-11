"""Rule engine: three-valued logic, classification, documents, conflicts."""
from app.services.eligibility.engine import (
    DISCLAIMER,
    TV,
    assess,
    detect_conflicts,
    evaluate,
    validate_expression,
)


def R(key, expr, mandatory=True, kind="eligibility"):
    return {"rule_key": key, "label": key, "expression": expr, "mandatory": mandatory, "kind": kind}


STUDENT = R("applicant", {"fact": "applicant_type", "op": "in", "value": ["student"]})
STATE = R("state", {"fact": "state", "op": "eq", "value": "Maharashtra"})


def test_kleene_logic():
    t = {"fact": "a", "op": "is_true"}
    facts = {"a": True, "b": None}
    u = {"fact": "b", "op": "is_true"}
    f = {"fact": "a", "op": "is_false"}
    assert evaluate({"all": [t, u]}, facts) is TV.UNKNOWN
    assert evaluate({"all": [f, u]}, facts) is TV.FALSE  # FALSE dominates AND
    assert evaluate({"any": [t, u]}, facts) is TV.TRUE  # TRUE dominates OR
    assert evaluate({"any": [f, u]}, facts) is TV.UNKNOWN
    assert evaluate({"not": u}, facts) is TV.UNKNOWN
    assert evaluate({"not": f}, facts) is TV.TRUE


def test_operators():
    facts = {"age": 25, "sectors": ["agritech", "ai_ml"], "stage": "prototype", "d": "2026-01-01"}
    assert evaluate({"fact": "age", "op": "between", "value": [18, 30]}, facts) is TV.TRUE
    assert evaluate({"fact": "age", "op": "gt", "value": 25}, facts) is TV.FALSE
    assert evaluate({"fact": "sectors", "op": "intersects", "value": ["healthcare", "ai_ml"]}, facts) is TV.TRUE
    assert evaluate({"fact": "stage", "op": "gte", "value": "poc"}, facts) is TV.TRUE  # lifecycle order
    assert evaluate({"fact": "stage", "op": "lt", "value": "poc"}, facts) is TV.FALSE
    assert evaluate({"fact": "d", "op": "date_before", "value": "2026-06-01"}, facts) is TV.TRUE
    assert evaluate({"fact": "applicant_type", "op": "in", "value": ["student"]}, {"applicant_type": "Student"}) is TV.TRUE


def test_potentially_eligible():
    a = assess([STUDENT, STATE], {"applicant_type": "student", "state": "Maharashtra"})
    assert a["status"] == "potentially_eligible"
    assert len(a["satisfied"]) == 2 and a["disclaimer"] == DISCLAIMER


def test_missing_information_is_not_ineligible():
    a = assess([STUDENT, STATE], {"applicant_type": "student", "state": None})
    assert a["status"] == "more_info_needed"
    assert [q["fact"] for q in a["information_required"]] == ["state"]
    assert a["unknown"][0]["questions"][0]["question"]


def test_not_eligible_dominates_unknown():
    a = assess([STUDENT, STATE], {"applicant_type": "faculty", "state": None})
    assert a["status"] == "not_eligible"
    assert a["not_satisfied"][0]["rule_key"] == "applicant"


def test_optional_criteria_do_not_change_status():
    opt = R("age", {"fact": "age", "op": "lte", "value": 30}, mandatory=False)
    a = assess([STUDENT, opt], {"applicant_type": "student", "age": 45})
    assert a["status"] == "potentially_eligible"
    assert a["not_satisfied"][0]["mandatory"] is False


def test_exclusion_rule():
    ex = R("granted", {"fact": "patent_status", "op": "eq", "value": "granted"}, kind="exclusion")
    assert assess([ex], {"patent_status": "granted"})["status"] == "not_eligible"
    assert assess([ex], {"patent_status": "filed"})["status"] == "potentially_eligible"
    assert assess([ex], {"patent_status": None})["status"] == "more_info_needed"


def test_missing_documents_are_separate_from_eligibility():
    docs = [{"code": "pitch_deck", "name": "Pitch deck", "mandatory": True}]
    a = assess([STUDENT], {"applicant_type": "student"}, docs, available_documents=[])
    assert a["status"] == "potentially_eligible"
    assert a["missing_documents"][0]["code"] == "pitch_deck"
    assert any("Prepare the missing documents" in s for s in a["next_steps"])


def test_no_rules_or_unverified_rules_need_more_info():
    assert assess([], {})["status"] == "more_info_needed"
    a = assess([STUDENT], {"applicant_type": "student"}, has_verified_rules=False)
    assert a["status"] == "more_info_needed" and a["notices"]


def test_conflicting_criteria_detected_and_cautioned():
    rules = [STUDENT, R("fac", {"fact": "applicant_type", "op": "in", "value": ["faculty"]})]
    assert detect_conflicts(rules)
    num = [R("a", {"fact": "age", "op": "gte", "value": 40}), R("b", {"fact": "age", "op": "lte", "value": 30})]
    assert detect_conflicts(num)
    # an OR between alternatives is not a conflict
    ok = [R("x", {"any": [{"fact": "applicant_type", "op": "eq", "value": "student"},
                          {"fact": "applicant_type", "op": "eq", "value": "faculty"}]})]
    assert detect_conflicts(ok) == []
    a = assess(rules, {"applicant_type": None})
    assert a["status"] == "more_info_needed" and a["conflicts"]


def test_closed_scheme_notice():
    a = assess([STUDENT], {"applicant_type": "student"}, application_status="closed")
    assert any("closed" in n for n in a["notices"])


def test_validation():
    assert validate_expression({"fact": "applicant_type", "op": "in", "value": ["student"]}) == []
    assert validate_expression({"fact": "nonsense", "op": "eq", "value": 1})
    assert validate_expression({"fact": "age", "op": "between", "value": 3})
    assert validate_expression({"all": []})
    assert validate_expression({"foo": 1})
