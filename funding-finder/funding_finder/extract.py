"""Deterministic fact extraction from the text of a funding call.

Only regular expressions and the vocabularies in vocab.py are used, so the
same page always produces the same facts. Anything the text does not state
clearly is left empty; the rule engine treats that as "unknown" or "not
restricted", depending on the rule.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date

from dateutil import parser as dateparser

from . import vocab
from .models import Opportunity

# ---------------------------------------------------------------- phrase matching

_PHRASE_CACHE: dict[str, re.Pattern[str]] = {}


def _phrase_re(phrase: str) -> re.Pattern[str]:
    pat = _PHRASE_CACHE.get(phrase)
    if pat is None:
        pat = re.compile(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?:s|es)?(?![a-z0-9])")
        _PHRASE_CACHE[phrase] = pat
    return pat


def match_vocab(text: str, table: dict[str, list[str]]) -> set[str]:
    """Return the canonical names whose phrases occur in text (case-insensitive)."""
    low = text.lower()
    return {canon for canon, phrases in table.items() if any(_phrase_re(p).search(low) for p in phrases)}


def contains_phrase(text: str, phrase: str) -> bool:
    return bool(_phrase_re(phrase.lower()).search(text.lower()))


# ---------------------------------------------------------------- sentences

_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_ELIGIBILITY_CUE = re.compile(
    r"eligib|who can apply|can apply|may apply|open to|applicants? (?:must|should|shall)|"
    r"intended for|meant for|are invited|invites? (?:proposals|applications)|only for|exclusively for"
)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]


def eligibility_text(text: str) -> str:
    return " ".join(s for s in sentences(text) if _ELIGIBILITY_CUE.search(s.lower()))


# ---------------------------------------------------------------- dates

_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}(?:st|nd|rd|th)?[\s\-]+" + _MONTH + r",?[\s\-]+\d{4}"
    r"|" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}"
    r"|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4})",
    re.I,
)
_DEADLINE_CUE = re.compile(
    r"deadline|last date|closing date|closes? on|close date|due date|apply by|submission date|"
    r"submit(?:ted)? (?:by|before|on or before)|on or before|till|until|ends on|valid till",
    re.I,
)


def parse_date(s: str, dayfirst: bool = True) -> date | None:
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s.strip(), flags=re.I)
    try:
        return dateparser.parse(s, dayfirst=dayfirst, fuzzy=False).date()
    except (ValueError, OverflowError, TypeError):
        return None


def extract_deadline(text: str, dayfirst: bool = True) -> date | None:
    """First date that appears within 80 characters after a deadline cue."""
    for cue in _DEADLINE_CUE.finditer(text):
        window = text[cue.end(): cue.end() + 80]
        m = DATE_RE.search(window)
        if m:
            d = parse_date(m.group(1), dayfirst=dayfirst)
            if d:
                return d
    return None


# ---------------------------------------------------------------- money

_CURRENCY = {
    "₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "rupees": "INR", "rupee": "INR",
    "$": "USD", "usd": "USD", "us$": "USD", "dollars": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "gbp": "GBP", "pounds": "GBP",
}
_MULT = {
    "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "crore": 1e7, "crores": 1e7, "cr": 1e7,
    "thousand": 1e3, "k": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9,
}
_NUM = r"(\d[\d,]*(?:\.\d+)?)"
_MULT_RE = r"(lakhs?|lacs?|crores?|cr|thousand|million|mn|billion|bn|k\b|m\b)"
_PREFIX_RE = re.compile(r"(₹|rs\.?|inr|us\$|usd|\$|€|eur|£|gbp)\s*" + _NUM + r"(?:\s*" + _MULT_RE + r")?", re.I)
_SUFFIX_RE = re.compile(_NUM + r"\s*" + _MULT_RE + r"?\s*(rupees?|inr|usd|dollars|euros?|eur|pounds|gbp)\b", re.I)


def extract_amounts(text: str) -> list[tuple[float, str]]:
    found: list[tuple[float, str]] = []
    for m in _PREFIX_RE.finditer(text):
        cur, num, mult = m.group(1), m.group(2), m.group(3)
        found.append((_to_value(num, mult), _CURRENCY[cur.lower()]))
    for m in _SUFFIX_RE.finditer(text):
        num, mult, cur = m.group(1), m.group(2), m.group(3)
        found.append((_to_value(num, mult), _CURRENCY[cur.lower()]))
    return [f for f in found if f[0] > 0]


def _to_value(num: str, mult: str | None) -> float:
    try:
        v = float(num.replace(",", ""))
    except ValueError:
        return 0.0
    return v * _MULT.get((mult or "").lower(), 1.0)


def extract_max_amount(text: str) -> tuple[float | None, str | None]:
    """Largest amount in the currency the text uses most often."""
    amounts = extract_amounts(text)
    if not amounts:
        return None, None
    currency = Counter(c for _, c in amounts).most_common(1)[0][0]
    return max(v for v, c in amounts if c == currency), currency


# ---------------------------------------------------------------- ages

_ORG_CONTEXT = re.compile(r"incorporat|registered|registration|established|company|startup|start-up|enterprise", re.I)
_ORG_AGE_RES = [
    re.compile(r"(?:incorporat\w*|registered|registration|establish\w*)[^.;]{0,80}?"
               r"(?:not (?:be )?(?:more|older) than|less than|within(?: the last)?|up to|upto|under|"
               r"not exceed(?:ing)?)\s+(\d{1,2})\s*years", re.I),
    re.compile(r"(?:not (?:be )?(?:more|older) than|less than|up to|upto|under)\s+(\d{1,2})\s*years?\s*(?:old\s*)?"
               r"(?:from|since)\s*(?:the\s*)?(?:date of\s*)?(?:its\s*)?(?:incorporation|registration|establishment)",
               re.I),
]
_AGE_MAX_RE = re.compile(
    r"(?:below|under|less than|not (?:be )?(?:more|older) than|up to|upto|maximum age(?: of| limit of)?|"
    r"upper age limit(?: of| is)?|age limit(?: of| is)?|not exceed(?:ing)?)\s+(?:the age of\s+)?(\d{2})\s*(?:years|yrs)",
    re.I,
)
_AGE_MIN_RE = re.compile(
    r"(?:at least|minimum age(?: of| is)?|above|over)\s+(?:the age of\s+)?(\d{2})\s*(?:years|yrs)"
    r"|(\d{2})\s*(?:years|yrs)\s*(?:of age\s*)?(?:or|and)\s*(?:above|older|more)",
    re.I,
)
_AGE_RANGE_RE = re.compile(
    r"(?:aged?|age group(?: of)?|ages? (?:of|between)|between(?: the ages? of)?)\s+(\d{2})\s*(?:-|–|to|and)\s*(\d{2})",
    re.I,
)


def extract_org_age_max(text: str) -> int | None:
    for rx in _ORG_AGE_RES:
        m = rx.search(text)
        if m:
            return int(m.group(1))
    return None


def extract_person_age(text: str) -> tuple[int | None, int | None]:
    """(min, max) applicant age from sentences that talk about people, not firms."""
    age_min = age_max = None
    for s in sentences(text):
        if _ORG_CONTEXT.search(s) and not re.search(r"\bage\b|\baged\b", s, re.I):
            continue
        if re.search(r"incorporat|registration|established", s, re.I):
            continue
        if age_min is None and age_max is None:
            r = _AGE_RANGE_RE.search(s)
            if r:
                age_min, age_max = int(r.group(1)), int(r.group(2))
                continue
        if age_max is None:
            m = _AGE_MAX_RE.search(s)
            if m:
                age_max = int(m.group(1))
        if age_min is None:
            m = _AGE_MIN_RE.search(s)
            if m:
                age_min = int(m.group(1) or m.group(2))
    return age_min, age_max


# ---------------------------------------------------------------- women-only

_RESTRICTIVE = re.compile(r"\bonly\b|exclusively|\bled by\b|-led\b|\bowned by\b|\bfor women\b|\bwomen (?:entrepreneurs|scientists|researchers)\b", re.I)


def extract_women_only(title: str, elig: str) -> bool | None:
    for s in [title] + sentences(elig):
        if any(contains_phrase(s, p) for p in vocab.WOMEN_PHRASES) and _RESTRICTIVE.search(s):
            return True
    if any(contains_phrase(title, p) for p in vocab.WOMEN_PHRASES):
        return True
    return None


# ---------------------------------------------------------------- main entry point

def enrich(opp: Opportunity, dayfirst: bool = True, default_countries: list[str] | None = None) -> Opportunity:
    """Fill the structured fields of opp from its title, summary and text.

    Fields a scraper already filled (for example a deadline returned by an API)
    are kept.
    """
    full = "\n".join(x for x in (opp.title, opp.summary, opp.text) if x)
    elig = eligibility_text(full)
    focus = f"{opp.title}\n{elig}"

    if opp.deadline is None:
        opp.deadline = extract_deadline(full, dayfirst=dayfirst)
    if opp.amount_max is None:
        opp.amount_max, opp.currency = extract_max_amount(full)
    if not opp.applicant_types:
        opp.applicant_types = match_vocab(focus, vocab.APPLICANT_TYPES)
    if not opp.countries:
        opp.countries = match_vocab(focus, vocab.COUNTRIES) or set(default_countries or [])
    if not opp.regions:
        opp.regions = match_vocab(elig, vocab.REGIONS)
    if not opp.sectors:
        opp.sectors = match_vocab(full, vocab.SECTORS)
    if opp.women_only is None:
        opp.women_only = extract_women_only(opp.title, elig)
    if opp.age_min is None and opp.age_max is None:
        opp.age_min, opp.age_max = extract_person_age(elig or full)
    if opp.org_age_max_years is None:
        opp.org_age_max_years = extract_org_age_max(full)
    return opp
