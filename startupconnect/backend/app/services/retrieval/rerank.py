"""Rerankers.

* ``CrossEncoderReranker`` – a true cross-encoder (sentence-transformers,
  e.g. ms-marco-MiniLM-L-6-v2). Optional: requires `pip install
  sentence-transformers` and the model downloaded once from Hugging Face.
* ``LexicalReranker`` – dependency-free default. Scores each (query, chunk)
  pair jointly using query-term coverage, phrase matches, title matches and
  agreement with the structured filters parsed from the query. It is a
  feature-based pairwise scorer, not a neural cross-encoder; see
  docs/KNOWN_LIMITATIONS.md.
"""
from __future__ import annotations

import logging

from app.core.config import get_settings
from app.core.vocab import SECTORS, STAGE_NAMES, SUPPORT_TYPES
from app.services.retrieval.text import expand_tokens, tokenize

log = logging.getLogger(__name__)


class LexicalReranker:
    name = "lexical-v1"

    def score(self, query: str, text: str, title: str, parsed: dict) -> float:
        q = set(tokenize(query))
        if not q:
            return 0.0
        qx = set(expand_tokens(list(q)))
        t = set(tokenize(text))
        ti = set(tokenize(title))
        coverage = len(q & t) / len(q)
        exp_cov = len((qx - q) & t) / max(1, len(qx - q))
        title_hit = len(q & ti) / len(q)
        low = text.lower()
        bonus = 0.0
        for code in parsed.get("sectors") or []:
            name, kws = SECTORS.get(code, ("", []))
            if name.lower() in low or any(f" {k} " in f" {low} " for k in kws[:4]):
                bonus += 0.15
        for code in parsed.get("support_types") or []:
            if SUPPORT_TYPES.get(code, "").lower() in low:
                bonus += 0.12
        if parsed.get("stage") and STAGE_NAMES.get(parsed["stage"], "").lower() in low:
            bonus += 0.1
        if parsed.get("applicant_type") and parsed["applicant_type"].replace("_", " ") in low:
            bonus += 0.08
        if parsed.get("state") and parsed["state"].lower() in low:
            bonus += 0.08
        return 0.45 * coverage + 0.15 * exp_cov + 0.2 * title_hit + min(bonus, 0.6)

    def rerank(self, query, hits, names: dict, parsed: dict):
        for h in hits:
            h.scores["rerank"] = self.score(query, h.text, names.get(h.scheme_id, ""), parsed) \
                + 2.0 * h.scores.get("fused", 0.0)  # keep a little of the fused retrieval signal
        return sorted(hits, key=lambda h: -h.scores["rerank"])


class CrossEncoderReranker:
    def __init__(self, model_name: str):
        from sentence_transformers import CrossEncoder  # optional dependency

        self.model = CrossEncoder(model_name)
        self.name = f"cross-encoder:{model_name}"

    def rerank(self, query, hits, names: dict, parsed: dict):
        pairs = [(query, f"{names.get(h.scheme_id, '')}. {h.text}") for h in hits]
        for h, sc in zip(hits, self.model.predict(pairs)):
            h.scores["rerank"] = float(sc)
        return sorted(hits, key=lambda h: -h.scores["rerank"])


_reranker = None


def get_reranker():
    global _reranker
    if _reranker is None:
        s = get_settings()
        if s.reranker == "cross-encoder":
            try:
                _reranker = CrossEncoderReranker(s.cross_encoder_model)
            except Exception as e:  # noqa: BLE001
                log.warning("Cross-encoder unavailable (%s); falling back to lexical reranker", e)
                _reranker = LexicalReranker()
        else:
            _reranker = LexicalReranker()
    return _reranker
