"""Plain data classes shared by every stage of the pipeline."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any


@dataclass
class Opportunity:
    """One funding call, as found by a scraper and enriched by the extractor."""

    title: str
    url: str
    source: str
    summary: str = ""
    text: str = ""  # full page text used for extraction (not written to reports)

    # Structured facts. None / empty set means "the call does not say".
    deadline: date | None = None
    amount_max: float | None = None
    currency: str | None = None
    applicant_types: set[str] = field(default_factory=set)
    countries: set[str] = field(default_factory=set)
    regions: set[str] = field(default_factory=set)
    sectors: set[str] = field(default_factory=set)
    women_only: bool | None = None
    age_min: int | None = None
    age_max: int | None = None
    org_age_max_years: int | None = None

    relevance: int = 0  # how many query keywords the call mentions
    matched_keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("text", None)
        for k, v in d.items():
            if isinstance(v, set):
                d[k] = sorted(v)
            elif isinstance(v, date):
                d[k] = v.isoformat()
        return d


@dataclass
class RuleResult:
    rule_id: str
    description: str
    severity: str  # "hard" or "soft"
    outcome: str  # "PASS", "FAIL" or "UNKNOWN"
    reason: str


@dataclass
class Decision:
    opportunity: Opportunity
    verdict: str  # "ELIGIBLE", "NOT ELIGIBLE" or "NEEDS REVIEW"
    score: int  # soft rules passed, used for ranking only
    results: list[RuleResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "score": self.score,
            "opportunity": self.opportunity.to_dict(),
            "rules": [asdict(r) for r in self.results],
        }
