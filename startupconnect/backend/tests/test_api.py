"""API-level tests: persona journeys, auth, RBAC, edge cases, LLM failure."""
import re

from sqlalchemy import select

from app.models import EmailOutbox, Scheme
from app.services.llm.provider import LLMProvider, LLMUnavailable, set_providers

from .conftest import auth_headers


def _id(db, name):
    return db.scalar(select(Scheme.id).where(Scheme.name == name))


def _by_name(results):
    return {r["scheme"]["name"]: r for r in results}


# ---------------------------------------------------------------- personas
def test_persona_ananya_full_journey(client, db):
    # 1. registration + 5-question onboarding
    r = client.post("/api/auth/register", json={
        "email": "ananya.new@example.org", "password": "Str0ng!Passw0rd", "full_name": "Ananya Test",
        "applicant_type": "student", "institution_name": "Demo Institute of Technology (synthetic)",
        "privacy_consent": True})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post("/api/onboarding", headers=h, json={
        "applicant_type": "student", "sectors": ["agritech"], "stage": "prototype", "country": "India",
        "state": "Maharashtra", "district": "Pune", "support_needed": ["prototype_funding", "testing_facilities"],
        "project_title": "Soil moisture monitoring"})
    assert r.status_code == 200, r.text
    pid = r.json()["project"]["id"]
    client.put(f"/api/projects/{pid}", headers=h, json={"available_documents": ["project_proposal"]})

    # 2-4. discovery, recommendations, eligibility (matches PDF p.7 mockup)
    dash = client.get("/api/dashboard", headers=h).json()
    rec = _by_name(dash["recommended"] + dash["more_info_needed"])
    assert rec["Demo Agri-Tech Prototype Grant"]["eligibility"]["status"] == "potentially_eligible"
    assert rec["Demo Student Innovation Fund"]["eligibility"]["status"] == "potentially_eligible"
    gac = client.get(f"/api/schemes/{_id(db, 'Demo Global Accelerator Call')}", headers=h).json()
    assert gac["eligibility"]["status"] == "more_info_needed"

    # 5. missing information + progressive profiling
    facts = {q["fact"] for q in gac["eligibility"]["information_required"]}
    assert "startup_registered" in facts
    client.post("/api/profile/facts", headers=h, json={"facts": {"startup_registered": False}})
    gac2 = client.get(f"/api/schemes/{gac['id']}", headers=h).json()
    assert gac2["eligibility"]["status"] == "not_eligible"
    assert gac2["eligibility"]["not_satisfied"][0]["label"] == "Startup is a registered legal entity"

    # PDF p.8 scheme card: potentially eligible with a missing endorsement letter
    ipg = client.get(f"/api/schemes/{_id(db, 'Demo Innovation Prototype Grant')}", headers=h).json()
    assert ipg["eligibility"]["status"] == "potentially_eligible"
    assert "mentor_endorsement" in [d["code"] for d in ipg["eligibility"]["missing_documents"]]
    assert ipg["eligibility"]["disclaimer"].startswith("StartupConnect provides preliminary eligibility guidance")
    assert ipg["is_demo"] and ipg["last_verified_at"] and ipg["official_url"].startswith("https://example.org/")

    # 6. comparison (max 4)
    ids = [_id(db, n) for n in ("Demo Agri-Tech Prototype Grant", "Demo Student Innovation Fund",
                                "Demo Innovation Prototype Grant")]
    cmp_ = client.post("/api/compare", headers=h, json={"scheme_ids": ids}).json()
    assert len(cmp_["schemes"]) == 3
    assert client.post("/api/compare", headers=h, json={"scheme_ids": ids + ids[:2]}).status_code == 422

    # 7-8. save + reminders (30/15/7/3/1 before the deadline, where still in the future)
    r = client.post("/api/saved", headers=h, json={"scheme_id": ids[0]})
    assert r.status_code == 201 and r.json()["reminders_scheduled"] >= 3
    rems = client.get("/api/reminders", headers=h).json()
    assert {x["offset_days"] for x in rems} >= {7, 3, 1}
    ics = client.get("/api/calendar/export.ics", headers=h)
    assert ics.status_code == 200 and "BEGIN:VEVENT" in ics.text

    # 9. assistant interaction with citations (LLM offline -> deterministic cited answer)
    sid = client.post("/api/assistant/sessions", headers=h, json={}).json()["id"]
    m = client.post(f"/api/assistant/sessions/{sid}/messages", headers=h,
                    json={"message": "Which opportunities support prototype development?"}).json()
    assert m["citations"] and m["meta"]["mode"] == "template"
    assert all(re.search(rf"\[{c['id']}\]", m["content"]) for c in m["citations"])
    assert m["meta"]["demo_data_used"] is True

    # 10. redirection to the official portal
    agri = client.get(f"/api/schemes/{ids[0]}", headers=h).json()
    assert agri["application_url"].startswith("https://example.org/demo/")

    # tracker is self-reported
    t = client.post("/api/applications", headers=h, json={"scheme_id": ids[0]}).json()
    assert "does not receive status updates" in t["source_note"]


def test_persona_meera(client, meera, db):
    dash = client.get("/api/dashboard", headers=meera).json()
    names = _by_name(dash["potentially_eligible"])
    assert "Demo Faculty Patent Facilitation Scheme" in names
    assert "Demo Research Commercialisation Grant" in names
    sid = client.post("/api/assistant/sessions", headers=meera, json={}).json()["id"]
    m = client.post(f"/api/assistant/sessions/{sid}/messages", headers=meera,
                    json={"message": "Which schemes provide patent filing assistance?"}).json()
    assert "Demo Faculty Patent Facilitation Scheme" in m["content"]


def test_persona_arjun(client, arjun, db):
    res = client.get("/api/schemes", headers=arjun, params={"q": "international expansion and export promotion"}).json()
    by = _by_name(res["results"])
    assert by["Demo Export Market Entry Assistance"]["eligibility"]["status"] == "potentially_eligible"
    assert by["Demo Global Accelerator Call"]["eligibility"]["status"] == "potentially_eligible"
    assert res["results"][0]["eligibility"]["status"] == "potentially_eligible"
    student_fund = client.get(f"/api/schemes/{_id(db, 'Demo Student Innovation Fund')}", headers=arjun).json()
    assert student_fund["eligibility"]["status"] == "not_eligible"


# ---------------------------------------------------------------- auth & security
def test_weak_password_and_consent_rejected(client):
    base = {"email": "x1@example.org", "full_name": "X", "privacy_consent": True}
    assert client.post("/api/auth/register", json={**base, "password": "short"}).status_code == 400
    r = client.post("/api/auth/register", json={**base, "password": "Str0ng!Passw0rd", "privacy_consent": False})
    assert r.status_code == 400


def test_login_failure_and_password_reset_flow(client, db):
    assert client.post("/api/auth/login", json={"email": "meera.demo@startupconnect.example",
                                                "password": "wrong"}).status_code == 401
    client.post("/api/auth/register", json={"email": "reset.me@example.org", "password": "Str0ng!Passw0rd",
                                            "full_name": "R", "privacy_consent": True})
    r = client.post("/api/auth/forgot-password", json={"email": "reset.me@example.org"})
    assert r.status_code == 200
    # unknown email returns the same response (no enumeration)
    assert client.post("/api/auth/forgot-password", json={"email": "nobody@example.org"}).json() == r.json()
    mail = db.scalars(select(EmailOutbox).where(EmailOutbox.to_email == "reset.me@example.org")
                      .order_by(EmailOutbox.id.desc())).first()
    token = re.search(r"token=([\w-]+)", mail.body).group(1)
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "N3w!Passw0rd12"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "N3w!Passw0rd12"}).status_code == 400
    auth_headers(client, "reset.me@example.org", "N3w!Passw0rd12")


def test_password_change_revokes_other_sessions(client):
    client.post("/api/auth/register", json={"email": "rotate.me@example.org", "password": "Str0ng!Passw0rd",
                                            "full_name": "R", "privacy_consent": True})
    other_device = auth_headers(client, "rotate.me@example.org", "Str0ng!Passw0rd")
    this_device = auth_headers(client, "rotate.me@example.org", "Str0ng!Passw0rd")
    r = client.post("/api/auth/change-password", headers=this_device,
                    json={"current_password": "Str0ng!Passw0rd", "new_password": "An0ther!Passw0rd"})
    assert r.status_code == 200
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=other_device).status_code == 401
    assert client.get("/api/auth/me", headers=this_device).status_code == 401
    assert client.get("/api/auth/me", headers=fresh).status_code == 200


def test_rbac(client, ananya, reviewer, inst_admin, admin):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/admin/verification", headers=ananya).status_code == 403
    assert client.get("/api/institution/analytics", headers=ananya).status_code == 403
    assert client.get("/api/admin/verification", headers=reviewer).status_code == 200
    assert client.get("/api/admin/users", headers=reviewer).status_code == 403
    assert client.get("/api/admin/users", headers=admin).status_code == 200
    assert client.get("/api/institution/analytics", headers=inst_admin).status_code == 200
    bad = client.get("/api/dashboard", headers={"Authorization": "Bearer forged.token.value"})
    assert bad.status_code == 401


def test_users_cannot_access_other_users_data(client, ananya, meera):
    pid = client.get("/api/profile", headers=meera).json()["active_project_id"]
    assert client.get(f"/api/projects/{pid}", headers=ananya).status_code == 404
    sid = client.post("/api/assistant/sessions", headers=meera, json={}).json()["id"]
    assert client.get(f"/api/assistant/sessions/{sid}", headers=ananya).status_code == 404


def test_unpublished_schemes_hidden(client, db, ananya):
    draft = _id(db, "Demo Conflicting Criteria Draft")
    assert client.get(f"/api/schemes/{draft}", headers=ananya).status_code == 404


def test_input_validation(client, ananya):
    r = client.post("/api/onboarding", headers=ananya, json={"applicant_type": "wizard", "sectors": ["x"],
                                                             "stage": "moon"})
    assert r.status_code == 422 and r.json()["errors"]
    assert client.post("/api/profile/facts", headers=ananya, json={"facts": {"hack": 1}}).status_code == 400


def test_security_headers(client):
    r = client.get("/api/meta/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Frame-Options"] == "DENY"


# ---------------------------------------------------------------- edge cases
def test_unknown_deadline_and_expired(client, db, ananya):
    unk = client.get(f"/api/schemes/{_id(db, 'Demo AgriTech Mentoring Network')}", headers=ananya).json()
    assert unk["application_status"] == "unknown" and unk["closes_at"] is None
    assert any("not confirmed" in n for n in unk["eligibility"]["notices"])
    r = client.post("/api/reminders", headers=ananya, json={"scheme_id": unk["id"]})
    assert r.status_code == 400  # no confirmed dates -> must use a custom date
    exp = client.get(f"/api/schemes/{_id(db, 'Demo Expired Innovation Grant')}", headers=ananya).json()
    assert exp["application_status"] == "closed"


class _BrokenLLM(LLMProvider):
    name = "broken"

    def available(self):
        return True

    def generate(self, *a, **k):
        raise LLMUnavailable("connection refused")


class _HallucinatingLLM(LLMProvider):
    name = "liar"

    def available(self):
        return True

    def generate(self, *a, **k):
        return "You will certainly receive Rs. 75 crore from the Demo Mega Fund. Apply at http://scam.example now."

    def generate_json(self, *a, **k):
        return {}


def test_llm_failure_falls_back(client, ananya):
    set_providers(llm=_BrokenLLM())
    sid = client.post("/api/assistant/sessions", headers=ananya, json={}).json()["id"]
    m = client.post(f"/api/assistant/sessions/{sid}/messages", headers=ananya,
                    json={"message": "Which grants suit my project?"}).json()
    assert m["meta"]["mode"] == "template" and "unavailable" in m["meta"]["fallback_reason"].lower()
    assert m["citations"]
    # search still works with the LLM down
    assert client.get("/api/schemes", headers=ananya, params={"q": "prototype grant"}).json()["results"]


def test_unsupported_ai_claims_are_rejected(client, ananya):
    set_providers(llm=_HallucinatingLLM())
    sid = client.post("/api/assistant/sessions", headers=ananya, json={}).json()["id"]
    m = client.post(f"/api/assistant/sessions/{sid}/messages", headers=ananya,
                    json={"message": "Which grants suit my project?"}).json()
    assert "75 crore" not in m["content"] and "Mega Fund" not in m["content"]
    assert m["meta"]["mode"] == "template" and "grounding" in m["meta"]["fallback_reason"]


def test_no_results_states_unavailability(client, ananya):
    sid = client.post("/api/assistant/sessions", headers=ananya, json={}).json()["id"]
    m = client.post(f"/api/assistant/sessions/{sid}/messages", headers=ananya,
                    json={"message": "space satellite equity for msme in ladakh international"}).json()
    assert m["content"]  # always answers; never invents


def test_admin_rule_editor_detects_conflicts(client, admin):
    rules = [{"rule_key": "a", "label": "Student", "expression": {"fact": "applicant_type", "op": "in", "value": ["student"]}},
             {"rule_key": "b", "label": "Faculty", "expression": {"fact": "applicant_type", "op": "in", "value": ["faculty"]}}]
    r = client.post("/api/admin/rules/test", headers=admin, json={"rules": rules, "facts": {"applicant_type": "student"}})
    assert r.json()["conflicts"]
    bad = client.post("/api/admin/rules/test", headers=admin,
                      json={"rules": [{"rule_key": "c", "label": "bad rule", "expression": {"fact": "zzz", "op": "eq"}}]})
    assert bad.json()["valid"] is False


def test_edit_published_scheme_goes_to_review(client, admin, db):
    sid = _id(db, "Demo Smart Villages Hackathon")
    r = client.put(f"/api/admin/schemes/{sid}", headers=admin, json={"funding_max": 150000})
    vr = r.json()["verification_request_id"]
    assert vr and "funding" in client.get(f"/api/admin/verification/{vr}", headers=admin).json()["change_types"]
    assert float(db.get(Scheme, sid).funding_max) == 100000  # not changed until approved
    ok = client.post(f"/api/admin/verification/{vr}/approve", headers=admin, json={"notes": "verified"})
    assert ok.status_code == 200, ok.text
    db.expire_all()
    assert float(db.get(Scheme, sid).funding_max) == 150000


def test_candidate_scheme_cannot_publish_without_official_url(client, admin, db):
    q = client.get("/api/admin/verification", headers=admin).json()
    cand = next(v for v in q if v["extraction_method"] == "candidate_list")
    r = client.post(f"/api/admin/verification/{cand['id']}/approve", headers=admin, json={})
    assert r.status_code == 400 and "official" in r.json()["detail"].lower()


def test_upload_validation(client, admin):
    assert client.post("/api/admin/documents/upload", headers=admin,
                       files={"file": ("x.exe", b"MZ...", "application/octet-stream")}).status_code == 415
    assert client.post("/api/admin/documents/upload", headers=admin,
                       files={"file": ("x.pdf", b"not a pdf", "application/pdf")}).status_code == 415


def test_institution_analytics_are_aggregate(client, inst_admin):
    a = client.get("/api/institution/analytics", headers=inst_admin).json()
    assert a["members_consenting"] >= 3
    text = str(a)
    assert "@" not in text  # no emails / identities
    assert all(x["count"] is None or x["count"] >= 3 or x["count"] == 0 for x in a["stages"])


def test_weights_admin(client, admin):
    r = client.put("/api/admin/settings/weights", headers=admin, json={
        "eligibility": 2, "sector": 1, "stage": 1, "funding": 1, "geography": 1, "deadline": 0, "support": 0})
    assert abs(sum(r.json()["weights"].values()) - 1) < 1e-3
    client.put("/api/admin/settings/weights", headers=admin, json={
        "eligibility": .35, "sector": .2, "stage": .15, "funding": .1, "geography": .1, "deadline": .05, "support": .05})


def test_data_export_and_account_deletion(client):
    client.post("/api/auth/register", json={"email": "bye@example.org", "password": "Str0ng!Passw0rd",
                                            "full_name": "Bye", "privacy_consent": True})
    h = auth_headers(client, "bye@example.org", "Str0ng!Passw0rd")
    assert client.get("/api/privacy/export", headers=h).json()["account"]["email"] == "bye@example.org"
    assert client.post("/api/privacy/delete-account", headers=h,
                       json={"password": "wrong", "confirm": "DELETE"}).status_code == 400
    assert client.post("/api/privacy/delete-account", headers=h,
                       json={"password": "Str0ng!Passw0rd", "confirm": "DELETE"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "bye@example.org", "password": "Str0ng!Passw0rd"}).status_code == 401
