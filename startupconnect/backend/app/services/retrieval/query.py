"""Query understanding: rule-based parser + optional LLM, merged and validated."""
from __future__ import annotations

import logging
from functools import lru_cache

from app.core.vocab import APPLICANT_TYPES, FUNDING_TYPES, INDIAN_STATES, SECTORS, STAGE_ORDER, SUPPORT_TYPES
from app.services.llm.guard import sanitize_user_input
from app.services.llm.prompts import QUERY_UNDERSTANDING_SYSTEM
from app.services.llm.provider import get_llm
from app.services.retrieval.text import expand_query, parse_query

log = logging.getLogger(__name__)


def _validate_llm(d: dict) -> dict:
    """Keep only values from the controlled vocabularies (LLM output is untrusted)."""
    out: dict = {}
    if d.get("applicant_type") in APPLICANT_TYPES:
        out["applicant_type"] = d["applicant_type"]
    if d.get("stage") in STAGE_ORDER:
        out["stage"] = d["stage"]
    if d.get("state") in INDIAN_STATES:
        out["state"] = d["state"]
    if d.get("scope") in ("national", "state", "international"):
        out["scope"] = d["scope"]
    out["sectors"] = [x for x in (d.get("sectors") or []) if x in SECTORS and x != "other"]
    out["support_types"] = [x for x in (d.get("support_types") or []) if x in SUPPORT_TYPES]
    out["funding_types"] = [x for x in (d.get("funding_types") or []) if x in FUNDING_TYPES]
    rq = d.get("rewritten_query")
    out["rewritten_query"] = rq[:300] if isinstance(rq, str) else None
    return out


@lru_cache(maxsize=512)
def _llm_understand(query: str) -> dict | None:
    llm = get_llm()
    if not llm.available():
        return None
    try:
        return _validate_llm(llm.generate_json(f"Query: {query}", system=QUERY_UNDERSTANDING_SYSTEM))
    except Exception as e:  # noqa: BLE001
        log.info("LLM query understanding failed: %s", e)
        return None


def understand_query(query: str, use_llm: bool = True) -> dict:
    q = sanitize_user_input(query, 1000)
    parsed = parse_query(q)
    method = "rules"
    rewritten = expand_query(q)
    if use_llm:
        llm = _llm_understand(q)
        if llm:
            method = "rules+llm"
            for k in ("applicant_type", "stage", "state", "scope"):
                if not parsed.get(k) and llm.get(k):
                    parsed[k] = llm[k]
            for k in ("sectors", "support_types", "funding_types"):
                parsed[k] = sorted(set(parsed.get(k) or []) | set(llm.get(k) or []))
            if llm.get("rewritten_query"):
                rewritten = f"{rewritten} {expand_query(llm['rewritten_query'])}"
    return {"parsed": parsed, "rewritten": rewritten, "method": method}
