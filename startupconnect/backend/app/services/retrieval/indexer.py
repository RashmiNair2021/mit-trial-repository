"""Builds retrievable chunks for a published scheme version and embeds them."""
from __future__ import annotations

import logging
import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.vocab import APPLICANT_TYPES, CATEGORIES, FUNDING_TYPES, STAGE_NAMES, SUPPORT_TYPES
from app.models import DocumentChunk, Scheme, SchemeDocument
from app.services.llm.provider import get_embedder

log = logging.getLogger(__name__)
CHUNK_WORDS = 140
OVERLAP_WORDS = 30


def _fmt_money(v, cur) -> str:
    if v is None:
        return ""
    v = float(v)
    if cur == "INR":
        if v >= 1e7:
            return f"₹{v / 1e7:g} crore"
        if v >= 1e5:
            return f"₹{v / 1e5:g} lakh"
        return f"₹{v:,.0f}"
    return f"{cur or ''} {v:,.0f}".strip()


def scheme_card_text(s: Scheme) -> str:
    org = s.organisation.name if s.organisation else "Unknown organisation"
    parts = [f"{s.name}. Issued by {org}.", s.summary or ""]
    parts.append(f"Scope: {s.geographic_scope}" + (f" ({', '.join(s.eligible_states)})" if s.eligible_states else ""))
    if s.applicant_types:
        parts.append("Who can apply: " + ", ".join(APPLICANT_TYPES.get(a, a) for a in s.applicant_types) + ".")
    if s.stages:
        parts.append("Innovation stages: " + ", ".join(STAGE_NAMES.get(x.code, x.code) for x in s.stages) + ".")
    if s.sectors:
        parts.append("Sectors: " + ", ".join(x.name for x in s.sectors) + ".")
    if s.support_types:
        parts.append("Support offered: " + ", ".join(SUPPORT_TYPES.get(x, x) for x in s.support_types) + ".")
    if s.categories:
        parts.append("Categories: " + ", ".join(CATEGORIES.get(x.code, x.name) for x in s.categories) + ".")
    if s.funding_type:
        amt = ""
        if s.funding_max is not None:
            amt = f" up to {_fmt_money(s.funding_max, s.currency)}"
        parts.append(f"Funding type: {FUNDING_TYPES.get(s.funding_type, s.funding_type)}{amt}.")
    if s.closes_at:
        parts.append(f"Application deadline: {s.closes_at.isoformat()}.")
    elif s.deadline_type == "rolling":
        parts.append("Applications accepted on a rolling basis.")
    return " ".join(p for p in parts if p)


def eligibility_text(s: Scheme) -> str:
    lines = [f"Eligibility for {s.name}:"]
    if s.eligibility_text:
        lines.append(s.eligibility_text)
    lines += [f"- {r.label}{'' if r.mandatory else ' (desirable)'}" for r in s.rules if r.kind == "eligibility"]
    ex = [r.label for r in s.rules if r.kind == "exclusion"] + list(s.exclusion_criteria or [])
    if ex:
        lines.append("Not eligible: " + "; ".join(ex))
    if s.required_documents:
        lines.append("Required documents: " + ", ".join(d.get("name", d.get("code", "")) for d in s.required_documents))
    if s.application_procedure:
        lines.append("How to apply: " + " ".join(f"{i + 1}. {st}" for i, st in enumerate(s.application_procedure)))
    return "\n".join(lines)


def split_document(text: str) -> list[tuple[str | None, str]]:
    """Split by markdown-ish headings, then into overlapping word windows."""
    sections: list[tuple[str | None, str]] = []
    cur_head, buf = None, []
    for line in (text or "").splitlines():
        m = re.match(r"^\s*(#{1,4}\s+|\d+(\.\d+)*\s+)([A-Z].{2,80})$", line)
        if m and len(line) < 90:
            if buf:
                sections.append((cur_head, "\n".join(buf)))
            cur_head, buf = m.group(3).strip(), []
        else:
            buf.append(line)
    if buf:
        sections.append((cur_head, "\n".join(buf)))
    out = []
    for head, body in sections:
        words = body.split()
        if not words:
            continue
        i = 0
        while i < len(words):
            out.append((head, " ".join(words[i:i + CHUNK_WORDS])))
            if i + CHUNK_WORDS >= len(words):
                break
            i += CHUNK_WORDS - OVERLAP_WORDS
    return out


def index_scheme(db: Session, s: Scheme) -> int:
    db.execute(delete(DocumentChunk).where(DocumentChunk.scheme_id == s.id))
    rows: list[DocumentChunk] = [
        DocumentChunk(scheme_id=s.id, scheme_version_id=s.current_version_id, chunk_index=0, section="Overview",
                      text=scheme_card_text(s), source_url=s.official_url, is_demo=s.is_demo),
        DocumentChunk(scheme_id=s.id, scheme_version_id=s.current_version_id, chunk_index=1,
                      section="Eligibility and application", text=eligibility_text(s), source_url=s.official_url,
                      is_demo=s.is_demo),
    ]
    docs = db.scalars(select(SchemeDocument).where(SchemeDocument.scheme_id == s.id)).all()
    idx = 2
    for d in docs:
        for head, body in split_document(d.text_content or ""):
            rows.append(DocumentChunk(scheme_id=s.id, scheme_version_id=s.current_version_id, document_id=d.id,
                                      chunk_index=idx, section=head or d.title, text=body,
                                      source_url=d.url or s.official_url, is_demo=s.is_demo))
            idx += 1
    emb = get_embedder()
    try:
        vecs = emb.embed([f"{s.name}. {r.section or ''}. {r.text}" for r in rows])
        for r, v in zip(rows, vecs):
            r.embedding, r.embedding_model = v, emb.name
    except Exception as e:  # noqa: BLE001  – keep chunks for BM25 even if embedding fails
        log.warning("Embedding failed for scheme %s: %s", s.id, e)
    db.add_all(rows)
    db.flush()
    from app.services.retrieval.hybrid import invalidate_cache

    invalidate_cache()
    return len(rows)


def reindex_all(db: Session) -> dict:
    n_s, n_c = 0, 0
    for s in db.scalars(select(Scheme).where(Scheme.lifecycle_status == "published")):
        n_c += index_scheme(db, s)
        n_s += 1
    db.commit()
    return {"schemes": n_s, "chunks": n_c, "embedding_model": get_embedder().name}
