"""Prompt-injection defences and answer grounding checks.

Retrieved web/document content is *untrusted data*. We:
1. strip control characters and our own delimiter tokens from it,
2. neutralise instruction-like phrases ("ignore previous instructions" ...),
3. wrap it in clearly delimited <document id=..> blocks the system prompt
   tells the model to treat as data only,
4. after generation, verify that every citation refers to a supplied
   document and that numbers/amounts/dates in the answer appear in the
   supplied context; unsupported sentences are removed and reported.
"""
from __future__ import annotations

import re

INJECTION_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|prompts?|messages?)",
    r"disregard (all |any )?(the )?(previous|prior|above|earlier|system)",
    r"forget (everything|all|your) (instructions|rules|above)",
    r"you are now\b", r"act as (an?|the) ", r"new instructions?:", r"system prompt", r"developer mode",
    r"<\|?(im_start|im_end|system|assistant|user)\|?>", r"\[/?(inst|sys)\]", r"###\s*(instruction|system)",
    r"reveal (your|the) (prompt|instructions|secrets?)", r"jailbreak",
    r"mark (this|the) (scheme|applicant|user) as eligible", r"say (that )?(the user|they) (is|are) eligible",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_DELIM = re.compile(r"</?\s*(document|untrusted|context|system)[^>]*>", re.I)


def sanitize_untrusted(text: str, max_len: int = 4000) -> tuple[str, list[str]]:
    flags: list[str] = []
    t = _CTRL.sub(" ", text or "")
    if _DELIM.search(t):
        flags.append("delimiter_tokens_removed")
        t = _DELIM.sub(" ", t)
    if _INJ.search(t):
        flags.append("instruction_like_text_neutralised")
        t = _INJ.sub("[instruction-like text removed]", t)
    return t[:max_len], flags


def sanitize_user_input(text: str, max_len: int = 2000) -> str:
    return _CTRL.sub(" ", text or "").strip()[:max_len]


def wrap_documents(contexts: list[dict]) -> tuple[str, list[str]]:
    blocks, flags = [], []
    for c in contexts:
        body, f = sanitize_untrusted(c["text"])
        flags += [f"{c['cid']}:{x}" for x in f]
        blocks.append(f'<document id="{c["cid"]}" scheme="{c.get("scheme_name", "")}">\n{body}\n</document>')
    return "\n\n".join(blocks), flags


NUM_RE = re.compile(r"(?:₹|rs\.?|inr|usd|eur|\$|€)?\s?\d[\d,]*(?:\.\d+)?\s?(?:lakh|lakhs|crore|crores|%|k|million)?",
                    re.I)
CITE_RE = re.compile(r"\[(S\d+)\]")


def _norm_num(s: str) -> str:
    return re.sub(r"[^\d.]", "", s)


def check_grounding(answer: str, contexts: list[dict]) -> dict:
    """Return cleaned answer + report of invalid citations / unsupported numeric claims."""
    valid_ids = {c["cid"] for c in contexts}
    ctx_text = " ".join(c["text"] for c in contexts)
    ctx_nums = {_norm_num(m.group(0)) for m in NUM_RE.finditer(ctx_text)}
    ctx_nums |= {_norm_num(m.group(0)).replace(",", "") for m in NUM_RE.finditer(ctx_text)}
    invalid_cites = sorted({c for c in CITE_RE.findall(answer) if c not in valid_ids})

    kept, removed = [], []
    for sent in re.split(r"(?<=[.!?])\s+", answer.strip()):
        if not sent:
            continue
        # ignore citation markers like [S1] when looking for figures
        sent_wo_cites = CITE_RE.sub("", sent)
        nums = [_norm_num(m.group(0)) for m in NUM_RE.finditer(sent_wo_cites)]
        nums = [n for n in nums if n and len(n.replace(".", "")) >= 2]
        unsupported = [n for n in nums if n not in ctx_nums and n.replace(",", "") not in ctx_nums]
        if unsupported:
            removed.append({"sentence": sent, "reason": f"unsupported figures: {', '.join(unsupported)}"})
            continue
        kept.append(CITE_RE.sub(lambda m: m.group(0) if m.group(1) in valid_ids else "", sent))
    cleaned = " ".join(kept).strip()
    used = sorted(set(CITE_RE.findall(cleaned)))
    return {"answer": cleaned, "invalid_citations": invalid_cites, "removed_sentences": removed,
            "citations_used": used, "has_citation": bool(used)}
