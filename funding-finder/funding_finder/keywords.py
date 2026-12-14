"""Turn a spoken request (already translated to English) into search keywords
and profile hints. Rule-based and deterministic: no model is involved.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import vocab
from .extract import _phrase_re, match_vocab


@dataclass
class Query:
    text: str
    keywords: list[str]  # ordered by first appearance in the request
    sectors: set[str] = field(default_factory=set)
    applicant_types: set[str] = field(default_factory=set)
    countries: set[str] = field(default_factory=set)
    regions: set[str] = field(default_factory=set)
    women: bool = False

    def profile_hints(self) -> dict:
        hints: dict = {}
        if self.applicant_types:
            hints["applicant_types"] = sorted(self.applicant_types)
        if len(self.countries - {"global"}) == 1:
            hints["country"] = next(iter(self.countries - {"global"}))
        if len(self.regions) == 1:
            hints["region"] = next(iter(self.regions))
        if self.women:
            hints["woman_led"] = True
        return hints


_TOKEN = re.compile(r"[a-z][a-z0-9\-\.]*[a-z0-9]|[a-z]")


def _vocab_phrases_found(low: str) -> list[tuple[int, str]]:
    """(position, phrase) for every vocabulary phrase found in the text."""
    hits = []
    for table in (vocab.SECTORS, vocab.APPLICANT_TYPES, vocab.COUNTRIES, vocab.REGIONS):
        for phrases in table.values():
            for p in phrases:
                m = _phrase_re(p).search(low)
                if m:
                    hits.append((m.start(), p))
    return hits


def extract_query(text: str, max_keywords: int = 12) -> Query:
    low = text.lower()

    # 1. Known multi-word domain phrases first, longest match wins on overlap.
    hits = sorted(_vocab_phrases_found(low), key=lambda h: (h[0], -len(h[1])))
    covered: list[tuple[int, int]] = []
    ordered: list[tuple[int, str]] = []
    for pos, phrase in hits:
        end = pos + len(phrase)
        if any(pos < e and end > s for s, e in covered):
            continue
        covered.append((pos, end))
        ordered.append((pos, phrase))

    # 2. Remaining content words not inside a matched phrase.
    for m in _TOKEN.finditer(low):
        word = m.group(0).strip(".-")
        if len(word) < 3 or word in vocab.STOPWORDS or word.isdigit():
            continue
        if any(m.start() < e and m.end() > s for s, e in covered):
            continue
        ordered.append((m.start(), word))

    keywords: list[str] = []
    for _, kw in sorted(ordered):
        if kw not in keywords:
            keywords.append(kw)

    women = any(_phrase_re(p).search(low) for p in vocab.WOMEN_PHRASES)
    return Query(
        text=text,
        keywords=keywords[:max_keywords],
        sectors=match_vocab(text, vocab.SECTORS),
        applicant_types=match_vocab(text, vocab.APPLICANT_TYPES),
        countries=match_vocab(text, vocab.COUNTRIES),
        regions=match_vocab(text, vocab.REGIONS),
        women=women,
    )


def relevance(text: str, keywords: list[str]) -> list[str]:
    """Keywords (or their vocabulary synonyms) that occur in text."""
    low = text.lower()
    matched = []
    for kw in keywords:
        variants = {kw}
        for table in (vocab.SECTORS, vocab.APPLICANT_TYPES):
            for phrases in table.values():
                if kw in phrases:
                    variants.update(phrases)
        if any(_phrase_re(v).search(low) for v in variants):
            matched.append(kw)
    return matched
