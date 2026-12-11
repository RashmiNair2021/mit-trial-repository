"""Structured information extraction + normalisation + grounding validation.

Two extractors produce the same shape ``{field: value}`` plus
``evidence: {field: quote}``:

* ``heuristic_extract`` – deterministic regex/section rules (always available)
* ``llm_extract``       – Ollama JSON extraction (when available)

Results are merged and then *validated against the source text*: a value is
kept only when its evidence quote is found verbatim (whitespace-normalised)
in the document and, for amounts and dates, the value can be re-derived from
that quote. Anything else is dropped and reported as a warning. Extracted
data is never published automatically – it goes to the review queue.
"""
from __future__ import annotations

import datetime as dt
import logging
import re

from app.core.vocab import APPLICANT_TYPES, DOCUMENT_TYPES, INDIAN_STATES, SECTORS
from app.services.llm.guard import sanitize_untrusted
from app.services.llm.prompts import EXTRACTION_SYSTEM, EXTRACTION_USER
from app.services.llm.provider import get_llm

log = logging.getLogger(__name__)

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9

AMOUNT_RE = re.compile(
    r"(?P<cur>₹|rs\.?|inr|usd|us\$|\$|eur|€)\s?(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>lakhs?|lacs?|crores?|cr|million|mn|k)?\b"
    r"|(?P<num2>\d[\d,]*(?:\.\d+)?)\s*(?P<unit2>lakhs?|lacs?|crores?)\b(?:\s*(?:rupees|inr))?",
    re.I)
DATE_RES = [
    re.compile(r"\b(?P<d>\d{1,2})(?:st|nd|rd|th)?\s+(?P<m>[A-Za-z]{3,9})\.?,?\s+(?P<y>20\d{2})\b"),
    re.compile(r"\b(?P<m>[A-Za-z]{3,9})\.?\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<y>20\d{2})\b"),
    re.compile(r"\b(?P<y>20\d{2})-(?P<mn>\d{2})-(?P<d>\d{2})\b"),
    re.compile(r"\b(?P<d>\d{1,2})[/.-](?P<mn>\d{1,2})[/.-](?P<y>20\d{2})\b"),
]
CLOSE_KW = re.compile(r"last date|deadline|closing date|closes on|close on|due date|apply (by|before)|"
                      r"submission.*(by|before|till|until)|applications? (will )?close", re.I)
OPEN_KW = re.compile(r"opens? on|opening date|applications? (will )?open|commence|start date|call opens", re.I)
MAX_KW = re.compile(r"up ?to|maximum|max\.?|not exceeding|ceiling|limit of|grant of|assistance of|support of", re.I)


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def parse_amount(text: str) -> tuple[float, str] | None:
    m = AMOUNT_RE.search(text)
    if not m:
        return None
    num = float((m.group("num") or m.group("num2")).replace(",", ""))
    unit = (m.group("unit") or m.group("unit2") or "").lower()
    cur_raw = (m.group("cur") or "").lower()
    cur = "INR"
    if cur_raw in ("usd", "us$", "$"):
        cur = "USD"
    elif cur_raw in ("eur", "€"):
        cur = "EUR"
    mult = 1.0
    if unit.startswith(("lakh", "lac")):
        mult = 1e5
    elif unit.startswith(("crore", "cr")):
        mult = 1e7
    elif unit in ("million", "mn"):
        mult = 1e6
    elif unit == "k":
        mult = 1e3
    return num * mult, cur


def parse_date(text: str) -> dt.date | None:
    for rx in DATE_RES:
        m = rx.search(text)
        if not m:
            continue
        g = m.groupdict()
        try:
            month = int(g["mn"]) if g.get("mn") else MONTHS.get(g["m"].lower()[:4].rstrip(".")) or MONTHS.get(
                g["m"].lower()[:3])
            if not month:
                continue
            return dt.date(int(g["y"]), month, int(g["d"]))
        except (ValueError, TypeError, KeyError):
            continue
    return None


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip(" -•*\t") for p in parts if len(p.strip()) > 3]


def section(text: str, heading_kw: str) -> list[str]:
    """Lines under the first heading containing heading_kw, until the next heading."""
    out, on = [], False
    for ln in text.splitlines():
        is_head = ln.startswith("#") or (len(ln) < 70 and ln.strip().endswith(":")) or bool(
            re.match(r"^\s*\d+(\.\d+)*\s+[A-Z][A-Za-z ]{2,60}$", ln))
        if is_head:
            if on and out:
                break
            on = heading_kw in ln.lower()
            continue
        if on and ln.strip():
            out.append(ln.strip(" -•*\t"))
    return out


def heuristic_extract(text: str, title: str | None = None, links: list[dict] | None = None) -> dict:
    res: dict = {"evidence": {}}
    ev = res["evidence"]
    sents = sentences(text)
    if title:
        res["name"] = title.strip()[:300]
        ev["name"] = title.strip()[:300]
    # funding amount: prefer sentences with "up to / maximum"
    best = None
    for snt in sents:
        if AMOUNT_RE.search(snt):
            amt = parse_amount(snt)
            if amt and (best is None or (MAX_KW.search(snt) and not MAX_KW.search(best[1]))
                        or (bool(MAX_KW.search(snt)) == bool(MAX_KW.search(best[1])) and amt[0] > best[0][0])):
                best = (amt, snt)
    if best:
        res["funding_max"], res["currency"] = best[0]
        ev["funding_max"] = ev["currency"] = best[1]
    for snt in sents:
        if "closes_at" not in res and CLOSE_KW.search(snt) and (d := parse_date(snt)):
            res["closes_at"] = d.isoformat()
            ev["closes_at"] = snt
        if "opens_at" not in res and OPEN_KW.search(snt) and (d := parse_date(snt)):
            res["opens_at"] = d.isoformat()
            ev["opens_at"] = snt
        if "deadline_type" not in res and re.search(r"rolling basis|throughout the year|open all year", snt, re.I):
            res["deadline_type"] = "rolling"
            ev["deadline_type"] = snt
    low = text.lower()
    for ft, pat in [("loan", r"\bloan\b|soft loan|debt"), ("equity", r"\bequity\b"), ("grant", r"\bgrant\b|grant-in-aid"),
                    ("prize", r"\bprize\b|award money"), ("non_financial", r"mentorship|mentoring")]:
        m = re.search(pat, low)
        if m:
            res["funding_type"] = ft
            ev["funding_type"] = next((s for s in sents if re.search(pat, s.lower())), "")
            break
    elig = section(text, "eligib")
    if elig:
        res["eligibility_criteria"] = elig[:20]
        ev["eligibility_criteria"] = elig[0]
    # ignore negated statements such as "Students are not eligible" (filtered line by line)
    neg = re.compile(r"\bnot eligible\b|\bcannot apply\b|\bineligible\b|\bexcluded\b|\bnot allowed\b", re.I)
    scope_lines = [x for ln in (elig or [text[:4000]]) for x in sentences(ln) if not neg.search(x)]
    scope_txt = " . ".join(scope_lines)
    apps = []
    for code, pat in [("student", r"\bstudents?\b"), ("faculty", r"\bfaculty\b"), ("researcher", r"\bresearchers?\b"),
                      ("startup_founder", r"\bstartups?\b"), ("msme", r"\bmsmes?\b"),
                      ("entrepreneur", r"\bentrepreneurs?\b"), ("individual_innovator", r"individual innovators?")]:
        if re.search(pat, scope_txt, re.I):
            apps.append(code)
    if apps:
        res["applicant_types"] = apps
        ev["applicant_types"] = next((s for s in sents if any(re.search(p, s, re.I) for p in
                                                                [r"\bstudents?\b", r"\bstartups?\b", r"\bfaculty\b",
                                                                 r"\bresearchers?\b"])), scope_txt[:300])
    states = [s for s in INDIAN_STATES if re.search(rf"\b{re.escape(s)}\b", scope_txt)]
    if states:
        res["eligible_states"] = states
        ev["eligible_states"] = next((s for s in sents if states[0] in s), states[0])
    secs = [c for c, (_, kws) in SECTORS.items() if c != "other" and
            any(re.search(rf"\b{re.escape(k)}\b", low) for k in kws[:6])]
    if secs:
        res["sectors"] = secs[:6]
    docs = section(text, "document")
    if docs:
        res["required_documents"] = [{"code": _doc_code(d), "name": d[:200], "mandatory": True} for d in docs[:20]]
        ev["required_documents"] = docs[0]
    for ln in links or []:
        if re.search(r"\bapply\b|application portal|apply online", ln["text"], re.I) and ln["href"].startswith("http"):
            res["application_url"] = ln["href"]
            ev["application_url"] = ln["text"] or ln["href"]
            break
    summ = next((s for s in sents if len(s) > 60), None)
    if summ:
        res["summary"] = summ[:500]
        ev["summary"] = summ[:500]
    return res


def _doc_code(name: str) -> str | None:
    low = name.lower()
    for code, label in DOCUMENT_TYPES.items():
        words = [w for w in re.findall(r"[a-z]+", label.lower()) if len(w) > 3]
        if words and sum(w in low for w in words) >= max(1, len(words) // 2):
            return code
    return None


def llm_extract(text: str) -> dict | None:
    llm = get_llm()
    if not llm.available():
        return None
    clean, _ = sanitize_untrusted(text, max_len=6000)
    try:
        d = llm.generate_json(EXTRACTION_USER.format(text=clean), system=EXTRACTION_SYSTEM)
    except Exception as e:  # noqa: BLE001
        log.info("LLM extraction failed: %s", e)
        return None
    out: dict = {"evidence": {k: v for k, v in (d.get("evidence") or {}).items() if isinstance(v, str)}}
    for k in ("name", "summary", "funding_type", "currency", "opens_at", "closes_at", "application_url"):
        if isinstance(d.get(k), str) and d[k].strip():
            out[k] = d[k].strip()
    if isinstance(d.get("funding_max"), (int, float)):
        out["funding_max"] = float(d["funding_max"])
    if isinstance(d.get("applicant_types"), list):
        out["applicant_types"] = [a for a in d["applicant_types"] if a in APPLICANT_TYPES]
    if isinstance(d.get("eligibility_criteria"), list):
        out["eligibility_criteria"] = [str(x)[:300] for x in d["eligibility_criteria"]][:20]
    if isinstance(d.get("required_documents"), list):
        out["required_documents"] = [{"code": _doc_code(str(x)), "name": str(x)[:200], "mandatory": True}
                                     for x in d["required_documents"]][:20]
    return out


def validate_against_source(extracted: dict, text: str) -> tuple[dict, list[str], list[dict]]:
    """Keep only fields whose evidence is present in the source and supports the value."""
    src = norm_ws(text)
    kept: dict = {}
    warnings: list[str] = []
    evidence: list[dict] = []
    ev = extracted.get("evidence", {})
    for k, v in extracted.items():
        if k == "evidence" or v in (None, "", []):
            continue
        quote = ev.get(k)
        if k in ("sectors",):  # derived classification, not a factual claim
            kept[k] = v
            continue
        if not quote or norm_ws(quote)[:200] not in src:
            warnings.append(f"Dropped '{k}': supporting text not found in the source document")
            continue
        if k == "funding_max":
            amt = parse_amount(quote)
            if not amt or abs(amt[0] - float(v)) > 0.01 * max(1.0, float(v)):
                warnings.append("Dropped 'funding_max': amount not supported by the quoted text")
                continue
        if k in ("opens_at", "closes_at"):
            d = parse_date(quote)
            if not d or d.isoformat() != str(v)[:10]:
                warnings.append(f"Dropped '{k}': date not supported by the quoted text")
                continue
        kept[k] = v
        evidence.append({"field": k, "quote": quote[:1000]})
    if "funding_max" not in kept:
        kept.pop("currency", None)
    return kept, warnings, evidence


def extract(text: str, title: str | None = None, links: list[dict] | None = None,
            use_llm: bool = True) -> tuple[dict, list[str], list[dict], str]:
    heur = heuristic_extract(text, title, links)
    method = "heuristic"
    merged = dict(heur)
    if use_llm:
        llm = llm_extract(text)
        if llm:
            method = "heuristic+llm"
            for k, v in llm.items():
                if k == "evidence":
                    continue
                if k not in merged or merged[k] in (None, "", []):
                    merged[k] = v
                    merged["evidence"][k] = llm["evidence"].get(k)
    kept, warnings, evidence = validate_against_source(merged, text)
    return normalise(kept), warnings, evidence, method


def normalise(d: dict) -> dict:
    out = dict(d)
    if "eligibility_criteria" in out:
        out["eligibility_text"] = "\n".join(f"- {c}" for c in out.pop("eligibility_criteria"))
    if out.get("closes_at") and "deadline_type" not in out:
        out["deadline_type"] = "fixed"
    if out.get("currency"):
        out["currency"] = out["currency"].upper()[:3]
    if out.get("eligible_states"):
        out["geographic_scope"] = "state" if len(out["eligible_states"]) <= 3 else "national"
    return out


def suggest_rules(d: dict) -> list[dict]:
    """Draft rules for the reviewer (never applied without approval)."""
    rules = []
    if d.get("applicant_types"):
        rules.append({"rule_key": "applicant_type", "label": "Applicant type is one of: " + ", ".join(
            APPLICANT_TYPES.get(a, a) for a in d["applicant_types"]), "mandatory": True, "kind": "eligibility",
            "expression": {"fact": "applicant_type", "op": "in", "value": d["applicant_types"]}})
    if d.get("eligible_states") and d.get("geographic_scope") == "state":
        rules.append({"rule_key": "state", "label": "Based in: " + ", ".join(d["eligible_states"]), "mandatory": True,
                      "kind": "eligibility",
                      "expression": {"fact": "state", "op": "in", "value": d["eligible_states"]}})
    return rules
