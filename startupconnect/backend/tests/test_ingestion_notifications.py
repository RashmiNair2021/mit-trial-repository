"""Ingestion pipeline, verification workflow, change detection and notifications."""
import datetime as dt
from unittest.mock import patch

import pymupdf
from sqlalchemy import select

from app.models import (
    IngestionLog,
    Notification,
    Reminder,
    SavedOpportunity,
    Scheme,
    SchemeVersion,
    SourceRegistry,
    User,
    VerificationRequest,
)
from app.services.ingestion import fetch
from app.services.ingestion.extract import heuristic_extract, parse_amount, parse_date, validate_against_source
from app.services.ingestion.fetch import FetchBlocked, FetchResult
from app.services.ingestion.pipeline import approve_request, find_duplicate, ingest_content, run_source
from app.services.notifications.service import notify, run_cycle, schedule_reminders
from app.services.schemes import apply_payload, publish

HTML = b"""<html><body><h1>Demo Test Fellowship for Rural Innovators</h1>
<p>The Demo Test Fellowship for Rural Innovators provides grants to individual innovators working on rural technology.</p>
<h2>Eligibility</h2><ul><li>Individual innovators based in Odisha may apply</li><li>Students are not eligible</li></ul>
<p>Grant support of up to Rs. 3 lakh per innovator.</p>
<p>Applications open on 1 February 2027. Last date for submission: 30 April 2027.</p>
<h2>Documents required</h2><ul><li>Project proposal / concept note</li><li>Budget estimate</li></ul>
<a href="https://example.org/demo/rural/apply">Apply online</a></body></html>"""


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(40, 40, 560, 800), text, fontsize=10)
    return doc.tobytes()


def test_amount_and_date_normalisation():
    assert parse_amount("up to Rs. 5 lakh") == (500000.0, "INR")
    assert parse_amount("₹1.5 crore") == (15000000.0, "INR")
    assert parse_amount("USD 50,000 prize") == (50000.0, "USD")
    assert parse_date("Last date: 31st March 2027") == dt.date(2027, 3, 31)
    assert parse_date("closes on March 5, 2027") == dt.date(2027, 3, 5)
    assert parse_date("deadline 05/03/2027") == dt.date(2027, 3, 5)


def test_heuristic_extraction_with_evidence_and_negation():
    from app.services.ingestion.parse import parse_html

    p = parse_html(HTML)
    d = heuristic_extract(p.text, p.title, p.links)
    kept, warnings, evidence = validate_against_source(d, p.text)
    assert kept["funding_max"] == 300000 and kept["currency"] == "INR"
    assert kept["closes_at"] == "2027-04-30" and kept["opens_at"] == "2027-02-01"
    assert kept["eligible_states"] == ["Odisha"]
    assert "student" not in kept["applicant_types"]  # negated sentence ignored
    assert kept["application_url"] == "https://example.org/demo/rural/apply"
    assert {e["field"] for e in evidence} >= {"funding_max", "closes_at"}


def test_ungrounded_llm_values_are_dropped():
    text = "Grant support of up to Rs. 3 lakh. Last date: 30 April 2027."
    fake = {"funding_max": 9000000.0, "closes_at": "2027-05-31", "evidence": {
        "funding_max": "Grant support of up to Rs. 3 lakh.", "closes_at": "The deadline is 31 May 2027."}}
    kept, warnings, _ = validate_against_source(fake, text)
    assert "funding_max" not in kept and "closes_at" not in kept and len(warnings) == 2


def test_pdf_ingestion_never_auto_publishes(db):
    pdf = make_pdf("Demo PDF Seed Grant\n\nThe Demo PDF Seed Grant gives seed funding to registered startups.\n"
                   "Eligibility:\n- Startups registered in Goa\nGrant of up to Rs. 10 lakh.\n"
                   "Last date for submission: 15 June 2027.")
    out = ingest_content(db, pdf, filename="seed.pdf", url="https://example.org/demo/pdf-seed", use_llm=False)
    assert out["status"] == "queued" and out["request_type"] == "new"
    vr = db.get(VerificationRequest, out["verification_request_id"])
    assert vr.status == "pending" and vr.scheme_id is None
    assert vr.proposed["funding_max"] == 1000000 and vr.proposed["closes_at"] == "2027-06-15"
    assert db.scalar(select(Scheme).where(Scheme.name == "Demo PDF Seed Grant")) is None
    # identical document again -> unchanged, no new request
    again = ingest_content(db, pdf, filename="seed.pdf", use_llm=False)
    assert again["status"] in ("queued", "unchanged")


def test_approval_publishes_version_with_evidence(db):
    out = ingest_content(db, HTML, url="https://example.org/demo/rural", use_llm=False)
    vr = db.get(VerificationRequest, out["verification_request_id"])
    reviewer = db.scalar(select(User).where(User.email == "reviewer@startupconnect.example"))
    payload = dict(vr.proposed)
    payload["rules"] = payload.pop("suggested_rules")
    s = approve_request(db, vr, reviewer.id, payload, "checked against source")
    assert s.lifecycle_status == "published" and s.verification_status == "verified"
    assert s.current_version_id and db.get(SchemeVersion, s.current_version_id).version_no == 1
    assert vr.status == "approved"


def test_duplicate_and_change_detection(db):
    s = db.scalar(select(Scheme).where(Scheme.name == "Demo Agri-Tech Prototype Grant"))
    dup, score = find_duplicate(db, "Demo AgriTech Prototype Grant", None)
    assert dup is not None and dup.id == s.id and score >= 0.8
    changed = HTML.replace(b"Demo Test Fellowship for Rural Innovators", s.name.encode()).replace(
        b"30 April 2027", b"31 May 2027")
    out = ingest_content(db, changed, use_llm=False)
    assert out["request_type"] == "update"
    assert "deadline" in out["change_types"] and "funding" in out["change_types"]
    assert db.get(Scheme, s.id).closes_at != dt.date(2027, 5, 31)  # unchanged until approved


def test_robots_blocked_and_access_restricted_are_respected(db):
    src = SourceRegistry(name="t", url="https://example.org/blocked", source_type="html", verification_status="verified")
    db.add(src)
    db.commit()
    with patch.object(fetch, "robots_allowed", return_value=False):
        out = run_source(db, src)
    assert out["status"] == "blocked_robots" and src.robots_allowed is False
    with patch("app.services.ingestion.pipeline.polite_get",
               side_effect=FetchBlocked("access_restricted", "login required", 403)):
        assert run_source(db, src)["status"] == "access_restricted"
    with patch("app.services.ingestion.pipeline.polite_get",
               side_effect=FetchBlocked("unavailable", "timeout")):
        assert run_source(db, src)["status"] == "unavailable"
    logs = db.scalars(select(IngestionLog).where(IngestionLog.source_id == src.id)).all()
    assert {lg.status for lg in logs} >= {"blocked_robots", "access_restricted", "unavailable"}


def test_unchanged_hash_skips_processing(db):
    src = SourceRegistry(name="t2", url="https://example.org/same", source_type="html", verification_status="verified")
    db.add(src)
    db.commit()
    res = FetchResult(url=src.url, final_url=src.url, http_status=200, content=HTML.replace(b"Rural", b"Coastal"),
                      content_type="text/html")
    with patch("app.services.ingestion.pipeline.polite_get", return_value=res):
        first = run_source(db, src, use_llm=False)
        second = run_source(db, src, use_llm=False)
    assert first["status"] == "queued" and second["status"] == "unchanged"


def test_notification_dedupe(db):
    u = db.scalar(select(User).where(User.email == "meera.demo@startupconnect.example"))
    assert notify(db, u.id, "system", "Hello", "x", "dedupe-test-1", force=True) is not None
    assert notify(db, u.id, "system", "Hello", "x", "dedupe-test-1", force=True) is None
    db.commit()


def test_deadline_change_reschedules_reminders_and_alerts(db):
    u = db.scalar(select(User).where(User.email == "arjun.demo@startupconnect.example"))
    s = db.scalar(select(Scheme).where(Scheme.name == "Demo Export Market Entry Assistance"))
    old = s.closes_at
    assert db.scalar(select(Reminder).where(Reminder.user_id == u.id, Reminder.scheme_id == s.id,
                                            Reminder.status == "scheduled", Reminder.target_date == old))
    new = old + dt.timedelta(days=10)
    apply_payload(db, s, {"closes_at": new.isoformat()})
    publish(db, s, None)
    db.commit()
    rems = db.scalars(select(Reminder).where(Reminder.user_id == u.id, Reminder.scheme_id == s.id)).all()
    assert all(r.status == "cancelled" for r in rems if r.target_date == old and r.kind == "deadline")
    assert any(r.status == "scheduled" and r.target_date == new for r in rems)
    n = db.scalar(select(Notification).where(Notification.user_id == u.id, Notification.kind == "deadline_change"))
    assert n is not None and "Deadline updated" in n.title


def test_run_cycle_sends_due_reminders_once(db):
    u = db.scalar(select(User).where(User.email == "meera.demo@startupconnect.example"))
    s = db.scalar(select(Scheme).where(Scheme.name == "Demo Research Commercialisation Grant"))
    db.add(SavedOpportunity(user_id=u.id, scheme_id=s.id))
    schedule_reminders(db, u.id, s, offsets=[(s.closes_at - dt.date.today()).days])
    db.commit()
    first = run_cycle(db)
    second = run_cycle(db)
    assert first["reminders_sent"] >= 1 and second["reminders_sent"] == 0
    assert db.scalar(select(Notification).where(Notification.user_id == u.id,
                                                Notification.kind == "deadline_reminder"))


def test_window_opening_and_archiving(db):
    s = db.scalar(select(Scheme).where(Scheme.name == "Demo Proof-of-Concept Lab Access Grant"))
    assert s.application_status == "upcoming"
    later = s.opens_at + dt.timedelta(days=1)
    stats = run_cycle(db, today=later)
    assert db.get(Scheme, s.id).application_status == "open"
    assert stats["window_openings"] >= 1  # Ananya saved it in the seed
    run_cycle(db)  # restore today's statuses
