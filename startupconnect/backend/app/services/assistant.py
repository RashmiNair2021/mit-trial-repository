"""StartupConnect AI – source-grounded funding assistant.

The LLM never decides eligibility: eligibility results come from the rule
engine and are passed to the model as read-only facts. Every answer carries
citations to stored chunks (which link to official URLs). When the LLM is
unavailable, or its answer fails grounding checks, a deterministic answer is
composed from verified structured data instead.
"""
from __future__ import annotations

import datetime as dt
import re
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.vocab import APPLICANT_TYPES, FUNDING_TYPES, SECTORS, STAGE_NAMES
from app.models import ChatMessage, ChatSession, DocumentChunk, Scheme, User
from app.services.eligibility.engine import DISCLAIMER
from app.services.retrieval.indexer import _fmt_money as fmt_money
from app.services.llm.guard import check_grounding, sanitize_user_input, wrap_documents
from app.services.llm.prompts import ASSISTANT_SYSTEM, ASSISTANT_USER
from app.services.llm.provider import LLMUnavailable, get_llm
from app.services.retrieval.hybrid import retrieve_chunks
from app.services.retrieval.text import expand_tokens, tokenize
from app.services.search import get_context, search
from app.services.schemes import visible_schemes_stmt

STATUS_LABEL = {"potentially_eligible": "Potentially eligible", "more_info_needed": "More information needed",
                "not_eligible": "Not eligible"}

SUGGESTED_QUESTIONS = [
    "Which government grants are suitable for my project?",
    "Which opportunities support prototype development?",
    "Which schemes provide patent filing assistance?",
    "Which funding opportunities are closing this month?",
    "Am I eligible without DPIIT recognition?",
    "Which international opportunities accept Indian startups?",
    "What documents do I need?",
    "What should I do to improve my eligibility?",
]


def _mentioned_schemes(db: Session, q: str) -> list[Scheme]:
    ql = q.lower()
    found = []
    for s in db.scalars(visible_schemes_stmt()):
        name = s.name.lower().replace("[demo]", "").strip()
        core = re.sub(r"^demo\s+", "", name)
        if name in ql or (len(core) > 6 and core in ql):
            found.append(s)
    return found


def _profile_summary(profile, project, include_project: bool) -> str:
    parts = []
    if profile:
        if profile.applicant_type:
            parts.append(APPLICANT_TYPES.get(profile.applicant_type, profile.applicant_type))
        if profile.state:
            parts.append(f"based in {profile.state}")
    if project:
        if project.stage_code:
            parts.append(f"stage: {STAGE_NAMES.get(project.stage_code)}")
        if project.sectors:
            parts.append("sector: " + ", ".join(SECTORS[s.code][0] for s in project.sectors if s.code in SECTORS))
        if include_project and project.title:
            parts.append(f"project: {project.title}")
    return "; ".join(parts) or "not provided"


def _contexts(db: Session, question: str, results: list[dict], parsed: dict) -> list[dict]:
    """S# contexts: overview + eligibility chunks for each top scheme + best retrieved passages."""
    ctx: list[dict] = []
    seen: set[int] = set()
    scheme_ids = [r["scheme"]["id"] for r in results]
    names = {r["scheme"]["id"]: r["scheme"]["name"] for r in results}
    demo = {r["scheme"]["id"]: r["scheme"]["is_demo"] for r in results}

    def add(c_id, sid, text, section, url, ver):
        if c_id in seen:
            return
        seen.add(c_id)
        ctx.append({"cid": f"S{len(ctx) + 1}", "chunk_id": c_id, "scheme_id": sid, "scheme_name": names.get(sid),
                    "text": text, "section": section, "url": url, "scheme_version_id": ver,
                    "is_demo": demo.get(sid, False)})

    base = db.scalars(select(DocumentChunk).where(DocumentChunk.scheme_id.in_(scheme_ids),
                                                  DocumentChunk.chunk_index.in_([0, 1]))).all()
    by_scheme: dict[int, list[DocumentChunk]] = {}
    for c in base:
        by_scheme.setdefault(c.scheme_id, []).append(c)
    for sid in scheme_ids:
        for c in sorted(by_scheme.get(sid, []), key=lambda x: x.chunk_index):
            add(c.id, sid, c.text, c.section, c.source_url, c.scheme_version_id)
    if question and scheme_ids:
        for h in retrieve_chunks(db, question, set(scheme_ids), mode="hybrid_rerank", k=4, parsed=parsed):
            if h.document_id:
                add(h.chunk_id, h.scheme_id, h.text, h.section, h.source_url, h.scheme_version_id)
    return ctx[:12]


def _cid_for(ctx: list[dict], sid: int, section_kw: str = "Overview") -> str:
    for c in ctx:
        if c["scheme_id"] == sid and (c["section"] or "").startswith(section_kw):
            return c["cid"]
    for c in ctx:
        if c["scheme_id"] == sid:
            return c["cid"]
    return ""


def _deadline_txt(s: dict) -> str:
    if s["closes_at"]:
        return f"closes {s['closes_at']}"
    return {"rolling": "rolling applications", "upcoming": f"opens {s.get('opens_at') or 'soon'}"}.get(
        s["application_status"], "deadline not confirmed")


# Domain-generic words carry no evidence that a question is about a specific opportunity.
_GENERIC = set(tokenize("scheme schemes programme program opportunity opportunities fund funds funding support "
                        "supports startup startups government apply application eligible eligibility suitable "
                        "project innovation innovator available offer offers provide provides money"))
_SIGNAL_KEYS = ("applicant_type", "state", "stage", "sectors", "support_types", "funding_types", "scope",
                "closes_before", "about_dpiit", "status")
MIN_COVERAGE = 0.6


def _has_signal(parsed: dict) -> bool:
    return parsed.get("intent", "search") != "search" or any(parsed.get(k) for k in _SIGNAL_KEYS)


def query_coverage(question: str, results: list[dict]) -> dict[int, float] | None:
    """Share of the question's content words found in each retrieved record (None: no content words)."""
    terms = set(tokenize(question)) - _GENERIC
    if not terms:
        return None
    out = {}
    for r in results:
        text = " ".join([r["scheme"]["name"], r["scheme"].get("summary") or ""] + [e["text"] for e in r.get("evidence", [])])
        toks = set(expand_tokens(list(set(tokenize(text)))))
        out[r["scheme"]["id"]] = round(len(terms & toks) / len(terms), 3)
    return out


def _ftype(s: dict) -> str:
    return FUNDING_TYPES.get(s.get("funding_type") or "", "support").lower()


def _template_answer(intent: str, parsed: dict, results: list[dict], ctx: list[dict], db: Session) -> tuple[str, list]:
    """Deterministic answer from verified structured data (always cited)."""
    facts: list[dict] = []
    lines: list[str] = []
    if not results:
        return ("I could not find a verified opportunity in the StartupConnect repository that matches this "
                "question. Reliable information is not available, so I will not guess. Try broadening the "
                "question or check back after the next verification cycle."), facts

    if intent == "documents":
        lines.append("Documents listed in the verified guidelines:")
        for r in results[:3]:
            s, sid = r["scheme"], r["scheme"]["id"]
            full = db.get(Scheme, sid)
            docs = ", ".join(d.get("name", d.get("code")) for d in (full.required_documents or [])) or \
                "not specified in the verified record"
            cid = _cid_for(ctx, sid, "Eligibility")
            lines.append(f"- {s['name']}: {docs} [{cid}]")
            missing = r["eligibility"]["missing_documents"]
            if missing:
                lines.append(f"  You have not yet marked as available: {', '.join(d['name'] for d in missing)}.")
            facts.append({"scheme_id": sid, "fact": f"Required documents: {docs}", "cid": cid})
    elif intent == "compare" and len(results) >= 2:
        lines.append("Side-by-side summary from verified records:")
        for r in results[:2]:
            s, sid = r["scheme"], r["scheme"]["id"]
            cid = _cid_for(ctx, sid)
            amt = f"up to {fmt_money(s['funding_max'], s['currency'])}" if s["funding_max"] else "amount not stated"
            who = ", ".join(APPLICANT_TYPES.get(a, a) for a in s["applicant_types"]) or "see guidelines"
            lines.append(f"- {s['name']}: {_ftype(s)} {amt}; for {who}; {_deadline_txt(s)}; "
                         f"your indicator: {STATUS_LABEL[r['eligibility']['status']]} [{cid}]")
            facts.append({"scheme_id": sid, "fact": lines[-1][2:], "cid": cid})
    elif intent == "improve":
        lines.append("What would strengthen or complete your eligibility:")
        for r in results[:3]:
            s, sid, a = r["scheme"], r["scheme"]["id"], r["eligibility"]
            cid = _cid_for(ctx, sid, "Eligibility")
            bits = [f"unmet: {c['label']}" for c in a["not_satisfied"]]
            bits += [f"provide: {q['label']}" for q in a["information_required"]]
            bits += [f"prepare: {d['name']}" for d in a["missing_documents"]]
            lines.append(f"- {s['name']} ({STATUS_LABEL[a['status']]}): " + ("; ".join(bits) or
                                                                             "nothing outstanding") + f" [{cid}]")
    else:
        if parsed.get("about_dpiit"):
            lines.append("DPIIT recognition requirements in matching verified listings:")
        elif intent == "deadlines":
            lines.append("Verified opportunities closing in the requested period:")
        else:
            lines.append("Verified opportunities that fit your question and profile:")
        for r in results[:5]:
            s, sid, a = r["scheme"], r["scheme"]["id"], r["eligibility"]
            cid = _cid_for(ctx, sid)
            amt = f", up to {fmt_money(s['funding_max'], s['currency'])}" if s["funding_max"] else ""
            extra = ""
            if parsed.get("about_dpiit"):
                full = db.get(Scheme, sid)
                needs = any("dpiit_recognised" in str(rule.expression) for rule in full.rules if rule.mandatory)
                extra = " – requires DPIIT recognition" if needs else " – DPIIT recognition is not a listed criterion"
            reason = f" ({r['reasons'][1]})" if len(r["reasons"]) > 1 else ""
            lines.append(f"- {s['name']} – {s['geographic_scope']} {_ftype(s)}{amt}; {_deadline_txt(s)}; "
                         f"{STATUS_LABEL[a['status']]}{extra}{reason} [{cid}]")
            facts.append({"scheme_id": sid, "fact": lines[-1][2:], "cid": cid})
    return "\n".join(lines), facts


def _suggestions(intent: str, results: list[dict]) -> list[str]:
    tips = []
    if any(r["eligibility"]["status"] == "more_info_needed" for r in results):
        tips.append("Complete the follow-up questions in your profile to sharpen the eligibility check.")
    if any(r["eligibility"]["missing_documents"] for r in results):
        tips.append("Start preparing missing documents early; endorsements often take the longest.")
    tips.append("Always read the official guidelines and apply only through the official portal.")
    return tips


def answer(db: Session, user: User, session: ChatSession, question: str, project_id: int | None = None) -> ChatMessage:
    t0 = time.perf_counter()
    q = sanitize_user_input(question)
    db.add(ChatMessage(session_id=session.id, role="user", content=q))
    if session.title == "New conversation":
        session.title = q[:80]
    db.flush()

    res = search(db, user, q, {}, mode="full", project_id=project_id or session.project_id, limit=8,
                 log_search=False)
    parsed, intent = res["parsed"], res["parsed"].get("intent", "search")
    all_results = res["results"]
    results = [r for r in all_results if r["eligibility"]["status"] != "not_eligible"] or all_results
    mentioned = _mentioned_schemes(db, q)
    coverage: float | None = None
    if mentioned:
        ids = {s.id for s in mentioned}
        results = sorted(all_results, key=lambda r: r["scheme"]["id"] not in ids)
        results = [r for r in results if r["scheme"]["id"] in ids] or results
    elif not _has_signal(parsed):
        # No structured signal: answer only with records that actually contain the question's words
        # (eligible or not – a matching scheme the user cannot apply to is still the honest answer).
        cov = query_coverage(q, all_results)
        if cov is not None:
            coverage = max(cov.values(), default=0.0)
            results = [r for r in all_results if cov.get(r["scheme"]["id"], 0) >= MIN_COVERAGE]
    results = results[:5]
    sector_note = None
    if parsed.get("sectors") and results and not mentioned:
        want = set(parsed["sectors"])
        specific = [r for r in results if want & set(r["scheme"]["sectors"])]
        if not specific:  # keep only opportunities open to all sectors, and say so
            results = [r for r in results if not r["scheme"]["sectors"]]
            names = ", ".join(SECTORS[c][0] for c in parsed["sectors"] if c in SECTORS)
            sector_note = (f"No verified opportunity specifically for {names} was found."
                           + (" These verified opportunities are open to all sectors:" if results else ""))
    ctx = _contexts(db, q, results, parsed)

    follow_ups: dict[str, dict] = {}
    for r in results[:3]:
        for item in r["eligibility"]["information_required"]:
            follow_ups.setdefault(item["fact"], item)

    llm = get_llm()
    profile, project = get_context(db, user, project_id or session.project_id)
    allow_project = (not llm.is_external) or user.consent_external_llm
    meta: dict = {"intent": intent, "parsed": parsed, "llm_provider": llm.name, "query_coverage": coverage}
    text, facts = _template_answer(intent, parsed, results, ctx, db)
    if sector_note:
        text = sector_note + ("\n" + text.split("\n", 1)[1] if results and "\n" in text else "")
    mode = "template"
    if results and llm.available() and (not llm.is_external or user.consent_external_llm):
        elig = "\n".join(f"- {r['scheme']['name']}: {STATUS_LABEL[r['eligibility']['status']]}"
                         + (f"; missing info: {', '.join(i['label'] for i in r['eligibility']['information_required'])}"
                            if r['eligibility']['information_required'] else "") for r in results)
        docs_block, inj_flags = wrap_documents(ctx)
        prompt = ASSISTANT_USER.format(question=q, profile=_profile_summary(profile, project, allow_project),
                                       eligibility=elig, documents=docs_block)
        try:
            raw = llm.generate(prompt, system=ASSISTANT_SYSTEM)
            g = check_grounding(raw, ctx)
            meta["grounding"] = {k: v for k, v in g.items() if k != "answer"}
            meta["injection_flags"] = inj_flags
            if g["answer"] and g["has_citation"] and len(g["answer"]) > 40:
                text, mode = g["answer"], "llm"
            else:
                meta["fallback_reason"] = "LLM answer failed grounding checks"
        except LLMUnavailable as e:
            meta["fallback_reason"] = f"LLM unavailable: {e}"[:200]
    elif not llm.available():
        meta["fallback_reason"] = "LLM unavailable – deterministic answer from verified records"

    if sector_note and mode == "llm":
        text = f"{sector_note}\n{text}"
    used = set(re.findall(r"\[(S\d+)\]", text))
    citations = [{"id": c["cid"], "scheme_id": c["scheme_id"], "scheme_name": c["scheme_name"],
                  "section": c["section"], "url": c["url"], "scheme_version_id": c["scheme_version_id"],
                  "snippet": c["text"][:280], "is_demo": c["is_demo"]} for c in ctx if c["cid"] in used]
    meta.update({
        "mode": mode, "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        "verified_facts": facts, "suggestions": _suggestions(intent, results),
        "follow_up_questions": list(follow_ups.values())[:3],
        "recommended": [{"scheme_id": r["scheme"]["id"], "name": r["scheme"]["name"],
                         "status": r["eligibility"]["status"], "is_demo": r["scheme"]["is_demo"]} for r in results],
        "disclaimer": DISCLAIMER,
        "demo_data_used": any(c["is_demo"] for c in citations),
    })
    msg = ChatMessage(session_id=session.id, role="assistant", content=text, citations=citations, meta=meta)
    db.add(msg)
    db.commit()
    return msg


def checklist(db: Session, user: User, scheme: Scheme, assessment: dict) -> dict:
    """Actionable application-preparation checklist (deterministic)."""
    items = []
    for c in assessment["unknown"]:
        items.append({"type": "information", "text": f"Confirm: {c['label']}", "done": False})
    for c in assessment["satisfied"]:
        items.append({"type": "criterion", "text": c["label"], "done": True})
    for d in scheme.required_documents or []:
        missing = any(m["code"] == d.get("code") for m in assessment["missing_documents"])
        items.append({"type": "document", "text": d.get("name", d.get("code")), "done": not missing,
                      "mandatory": d.get("mandatory", True)})
    for i, step in enumerate(scheme.application_procedure or []):
        items.append({"type": "step", "text": f"Step {i + 1}: {step}", "done": False})
    if scheme.closes_at:
        items.append({"type": "deadline", "text": f"Submit before {scheme.closes_at.isoformat()} on the official portal",
                      "done": False})
    items.append({"type": "step", "text": "Submit through the official portal (StartupConnect does not submit applications)",
                  "done": False})
    return {"scheme_id": scheme.id, "items": items, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "disclaimer": DISCLAIMER}
