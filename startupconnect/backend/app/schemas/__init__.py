"""Pydantic request schemas (input validation against controlled vocabularies)."""
from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.vocab import (
    APPLICANT_TYPES,
    DOCUMENT_TYPES,
    FUNDING_TYPES,
    GEO_SCOPES,
    INDIAN_STATES,
    SECTORS,
    STAGE_ORDER,
    SUPPORT_TYPES,
    TRACKER_STATUSES,
)


def _check_subset(values: list[str] | None, allowed, name: str) -> list[str] | None:
    if values is None:
        return None
    bad = [v for v in values if v not in allowed]
    if bad:
        raise ValueError(f"Unknown {name}: {', '.join(bad)}")
    return values


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    full_name: str = Field(min_length=1, max_length=120)
    applicant_type: str | None = None
    institution_name: str | None = Field(None, max_length=255)
    institution_id: int | None = None
    privacy_consent: bool
    institution_analytics_consent: bool = False

    @field_validator("applicant_type")
    @classmethod
    def _at(cls, v):
        if v is not None and v not in APPLICANT_TYPES:
            raise ValueError("Unknown applicant type")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResetIn(TokenIn):
    password: str = Field(max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class OnboardingIn(BaseModel):
    """The five onboarding questions (PDF p.6–7)."""
    applicant_type: str
    sectors: list[str] = Field(min_length=1, max_length=5)
    stage: str
    country: str = Field("India", max_length=80)
    state: str | None = None
    district: str | None = Field(None, max_length=80)
    institution_name: str | None = Field(None, max_length=255)
    has_institutional_affiliation: bool | None = None
    support_needed: list[str] = Field(default_factory=list, max_length=12)
    project_title: str | None = Field(None, max_length=200)

    @field_validator("applicant_type")
    @classmethod
    def _a(cls, v):
        if v not in APPLICANT_TYPES:
            raise ValueError("Unknown applicant type")
        return v

    @field_validator("sectors")
    @classmethod
    def _s(cls, v):
        return _check_subset(v, SECTORS, "sector")

    @field_validator("stage")
    @classmethod
    def _st(cls, v):
        if v not in STAGE_ORDER:
            raise ValueError("Unknown stage")
        return v

    @field_validator("state")
    @classmethod
    def _state(cls, v):
        if v and v not in INDIAN_STATES:
            raise ValueError("Unknown state")
        return v

    @field_validator("support_needed")
    @classmethod
    def _sup(cls, v):
        return _check_subset(v, SUPPORT_TYPES, "support type")


class ProfileIn(BaseModel):
    applicant_type: str | None = None
    country: str | None = Field(None, max_length=80)
    state: str | None = None
    district: str | None = Field(None, max_length=80)
    institution_name: str | None = Field(None, max_length=255)
    has_institutional_affiliation: bool | None = None
    age: int | None = Field(None, ge=10, le=100)

    @field_validator("applicant_type")
    @classmethod
    def _a(cls, v):
        if v is not None and v not in APPLICANT_TYPES:
            raise ValueError("Unknown applicant type")
        return v

    @field_validator("state")
    @classmethod
    def _state(cls, v):
        if v and v not in INDIAN_STATES:
            raise ValueError("Unknown state")
        return v


class ProjectIn(BaseModel):
    title: str | None = Field(None, max_length=200)
    description: str | None = Field(None, max_length=5000)
    problem_statement: str | None = Field(None, max_length=3000)
    proposed_solution: str | None = Field(None, max_length=3000)
    technology_used: str | None = Field(None, max_length=1000)
    sectors: list[str] | None = None
    stage_code: str | None = None
    trl: int | None = Field(None, ge=1, le=9)
    support_needed: list[str] | None = None
    funding_requirement_inr: float | None = Field(None, ge=0, le=1e11)
    startup_registered: bool | None = None
    dpiit_recognised: bool | None = None
    incorporation_date: dt.date | None = None
    team_size: int | None = Field(None, ge=1, le=100000)
    annual_revenue_inr: float | None = Field(None, ge=0, le=1e13)
    previous_funding_inr: float | None = Field(None, ge=0, le=1e13)
    previous_govt_grant: bool | None = None
    patent_status: str | None = None
    has_customers: bool | None = None
    exports_or_intl_customers: bool | None = None
    available_documents: list[str] | None = None

    @field_validator("sectors")
    @classmethod
    def _s(cls, v):
        return _check_subset(v, SECTORS, "sector")

    @field_validator("support_needed")
    @classmethod
    def _sup(cls, v):
        return _check_subset(v, SUPPORT_TYPES, "support type")

    @field_validator("available_documents")
    @classmethod
    def _d(cls, v):
        return _check_subset(v, DOCUMENT_TYPES, "document type")

    @field_validator("stage_code")
    @classmethod
    def _st(cls, v):
        if v is not None and v not in STAGE_ORDER:
            raise ValueError("Unknown stage")
        return v

    @field_validator("patent_status")
    @classmethod
    def _p(cls, v):
        if v is not None and v not in ("none", "idea", "filed", "granted"):
            raise ValueError("Unknown patent status")
        return v

    @field_validator("incorporation_date")
    @classmethod
    def _inc(cls, v):
        if v and v > dt.date.today():
            raise ValueError("Incorporation date cannot be in the future")
        return v


class FactsIn(BaseModel):
    """Progressive profiling answers: {fact: value}."""
    facts: dict[str, Any]
    project_id: int | None = None


class SaveIn(BaseModel):
    scheme_id: int
    project_id: int | None = None
    notes: str | None = Field(None, max_length=1000)
    set_reminders: bool = True


class ReminderIn(BaseModel):
    scheme_id: int
    remind_on: dt.date | None = None
    offsets: list[int] | None = None
    note: str | None = Field(None, max_length=300)

    @field_validator("offsets")
    @classmethod
    def _o(cls, v):
        if v is not None and any(x < 0 or x > 365 for x in v):
            raise ValueError("Offsets must be between 0 and 365 days")
        return v


class TrackerIn(BaseModel):
    scheme_id: int
    project_id: int | None = None
    status: str = "interested"
    notes: str | None = Field(None, max_length=2000)
    applied_on: dt.date | None = None
    reported_outcome_amount: float | None = Field(None, ge=0)

    @field_validator("status")
    @classmethod
    def _s(cls, v):
        if v not in TRACKER_STATUSES:
            raise ValueError("Unknown status")
        return v


class TrackerUpdate(BaseModel):
    status: str | None = None
    notes: str | None = Field(None, max_length=2000)
    applied_on: dt.date | None = None
    reported_outcome_amount: float | None = Field(None, ge=0)

    @field_validator("status")
    @classmethod
    def _s(cls, v):
        if v is not None and v not in TRACKER_STATUSES:
            raise ValueError("Unknown status")
        return v


class PrefsIn(BaseModel):
    in_app: bool | None = None
    email: bool | None = None
    deadline_offsets: list[int] | None = None
    deadline_reminders: bool | None = None
    new_matches: bool | None = None
    eligibility_changes: bool | None = None
    funding_changes: bool | None = None
    window_opening: bool | None = None
    saved_changes: bool | None = None
    missing_documents: bool | None = None

    @field_validator("deadline_offsets")
    @classmethod
    def _o(cls, v):
        if v is not None and (any(x < 0 or x > 365 for x in v) or len(v) > 10):
            raise ValueError("Up to 10 offsets between 0 and 365 days")
        return v


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    project_id: int | None = None


class ChatSessionIn(BaseModel):
    project_id: int | None = None
    title: str | None = Field(None, max_length=200)


class CompareIn(BaseModel):
    scheme_ids: list[int] = Field(min_length=2, max_length=4)
    project_id: int | None = None


class FeedbackIn(BaseModel):
    kind: str = Field(pattern="^(recommendation_useful|explanation_clarity|satisfaction|answer|time_to_discover)$")
    rating: int = Field(ge=1, le=5)
    scheme_id: int | None = None
    comment: str | None = Field(None, max_length=2000)


class ConsentIn(BaseModel):
    external_llm: bool | None = None
    institution_analytics: bool | None = None


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=200)
    confirm: str = Field(pattern="^DELETE$")


# ---------------------------------------------------------------- admin
class RuleIn(BaseModel):
    rule_key: str = Field(pattern=r"^[a-z0-9_]{1,60}$")
    label: str = Field(min_length=3, max_length=300)
    mandatory: bool = True
    kind: str = Field("eligibility", pattern="^(eligibility|exclusion)$")
    expression: dict
    evidence_id: int | None = None
    evidence_quote: str | None = Field(None, max_length=2000)
    evidence_url: str | None = Field(None, max_length=1000)


class SchemeIn(BaseModel):
    name: str | None = Field(None, min_length=3, max_length=300)
    organisation_id: int | None = None
    summary: str | None = Field(None, max_length=2000)
    description: str | None = Field(None, max_length=20000)
    official_url: str | None = Field(None, max_length=1000, pattern=r"^https?://")
    application_url: str | None = Field(None, max_length=1000, pattern=r"^https?://")
    country: str | None = None
    geographic_scope: str | None = None
    eligible_states: list[str] | None = None
    eligible_countries: list[str] | None = None
    accepts_indian_applicants: bool | None = None
    applicant_types: list[str] | None = None
    support_types: list[str] | None = None
    funding_type: str | None = None
    funding_min: float | None = Field(None, ge=0)
    funding_max: float | None = Field(None, ge=0)
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    funding_notes: str | None = Field(None, max_length=2000)
    trl_min: int | None = Field(None, ge=1, le=9)
    trl_max: int | None = Field(None, ge=1, le=9)
    eligibility_text: str | None = Field(None, max_length=20000)
    exclusion_criteria: list[str] | None = None
    required_documents: list[dict] | None = None
    application_procedure: list[str] | None = None
    opens_at: dt.date | None = None
    closes_at: dt.date | None = None
    deadline_type: str | None = Field(None, pattern="^(fixed|rolling|unknown)$")
    contact: dict | None = None
    sectors: list[str] | None = None
    stages: list[str] | None = None
    categories: list[str] | None = None
    rules: list[RuleIn] | None = None

    @field_validator("geographic_scope")
    @classmethod
    def _g(cls, v):
        if v is not None and v not in GEO_SCOPES:
            raise ValueError("Unknown scope")
        return v

    @field_validator("applicant_types")
    @classmethod
    def _a(cls, v):
        return _check_subset(v, APPLICANT_TYPES, "applicant type")

    @field_validator("support_types")
    @classmethod
    def _sup(cls, v):
        return _check_subset(v, SUPPORT_TYPES, "support type")

    @field_validator("funding_type")
    @classmethod
    def _f(cls, v):
        if v is not None and v not in FUNDING_TYPES:
            raise ValueError("Unknown funding type")
        return v

    @field_validator("sectors")
    @classmethod
    def _s(cls, v):
        return _check_subset(v, SECTORS, "sector")

    @field_validator("stages")
    @classmethod
    def _st(cls, v):
        return _check_subset(v, STAGE_ORDER, "stage")

    @field_validator("eligible_states")
    @classmethod
    def _es(cls, v):
        return _check_subset(v, INDIAN_STATES, "state")


class SourceIn(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    url: str = Field(max_length=1000, pattern=r"^https?://")
    organisation_id: int | None = None
    source_type: str = Field("html", pattern="^(html|pdf|rss|api|manual)$")
    level: str = Field("national", pattern="^(national|state|international)$")
    crawl_frequency_hours: int = Field(168, ge=1, le=24 * 90)
    active: bool = False
    verification_status: str = Field("unverified", pattern="^(unverified|verified|rejected)$")
    terms_notes: str | None = Field(None, max_length=4000)
    notes: str | None = Field(None, max_length=4000)


class OrganisationIn(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    short_name: str | None = Field(None, max_length=60)
    org_type: str = Field(max_length=40)
    level: str = Field(pattern="^(national|state|international)$")
    country: str = "India"
    state: str | None = None
    website_url: str | None = Field(None, pattern=r"^https?://")
    verification_status: str = Field("unverified", pattern="^(unverified|verified|rejected)$")
    notes: str | None = None


class ReviewIn(BaseModel):
    notes: str | None = Field(None, max_length=4000)
    payload: dict | None = None


class UserAdminIn(BaseModel):
    role: str | None = Field(None, pattern="^(user|institution_admin|reviewer|admin)$")
    is_active: bool | None = None
    institution_id: int | None = None


class WeightsIn(BaseModel):
    eligibility: float = Field(ge=0, le=100)
    sector: float = Field(ge=0, le=100)
    stage: float = Field(ge=0, le=100)
    funding: float = Field(ge=0, le=100)
    geography: float = Field(ge=0, le=100)
    deadline: float = Field(ge=0, le=100)
    support: float = Field(ge=0, le=100)


class RuleTestIn(BaseModel):
    rules: list[RuleIn]
    facts: dict[str, Any] = Field(default_factory=dict)
