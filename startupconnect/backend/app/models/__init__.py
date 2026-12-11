"""SQLAlchemy ORM models.

Design notes
------------
* PostgreSQL is the source of truth; JSON columns become JSONB there and the
  embedding column becomes a pgvector ``vector``. On SQLite (dev/test
  fallback) they degrade to JSON.
* Controlled vocabularies with their own attributes (stages, sectors,
  categories) are lookup tables joined through association tables. Short
  closed lists without attributes (applicant types, support types) are stored
  as validated JSON arrays — see docs/database/data_dictionary.md.
* Every recommendation and eligibility assessment stores the exact
  ``scheme_version_id`` it was computed against (traceability requirement).
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.core.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")
EmbeddingType = Vector(get_settings().embedding_dim).with_variant(JSON(), "sqlite")


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _ts(**kw):
    return mapped_column(DateTime(timezone=True), default=utcnow, **kw)


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------
role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)  # user, institution_admin, reviewer, admin
    description: Mapped[str] = mapped_column(String(255), default="")
    permissions: Mapped[list["Permission"]] = relationship(secondary=role_permissions, lazy="selectin")


class Permission(Base):
    __tablename__ = "permissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str] = mapped_column(String(255), default="")


class Institution(Base):
    __tablename__ = "institutions"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    institution_type: Mapped[str] = mapped_column(String(40), default="university")
    country: Mapped[str] = mapped_column(String(80), default="India")
    state: Mapped[str | None] = mapped_column(String(80))
    district: Mapped[str | None] = mapped_column(String(80))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = _ts()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120), default="")
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id", ondelete="SET NULL"))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_privacy_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(20))
    consent_external_llm: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_institution_analytics: Mapped[bool] = mapped_column(Boolean, default=False)
    active_project_id: Mapped[int | None] = mapped_column(
        ForeignKey("innovation_projects.id", ondelete="SET NULL", use_alter=True, name="fk_user_active_project")
    )
    created_at: Mapped[dt.datetime] = _ts()
    last_login_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship(lazy="selectin")
    institution: Mapped[Institution | None] = relationship(lazy="selectin")
    profile: Mapped["InnovationProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class AuthToken(Base):
    """Single-use tokens for email verification and password reset (hash only)."""

    __tablename__ = "auth_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(30))
    token_hash: Mapped[str] = mapped_column(String(128), unique=True)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = _ts()


# ---------------------------------------------------------------------------
# Taxonomies
# ---------------------------------------------------------------------------
class InnovationStage(Base):
    __tablename__ = "innovation_stages"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    sort_order: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    trl_min: Mapped[int | None] = mapped_column(Integer)
    trl_max: Mapped[int | None] = mapped_column(Integer)
    typical_support: Mapped[list] = mapped_column(JSONType, default=list)


class InnovationSector(Base):
    __tablename__ = "innovation_sectors"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    keywords: Mapped[list] = mapped_column(JSONType, default=list)


class SchemeCategory(Base):
    __tablename__ = "scheme_categories"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(255), default="")


scheme_sectors = Table(
    "scheme_sectors",
    Base.metadata,
    Column("scheme_id", ForeignKey("schemes.id", ondelete="CASCADE"), primary_key=True),
    Column("sector_code", ForeignKey("innovation_sectors.code"), primary_key=True),
)
scheme_stages = Table(
    "scheme_stages",
    Base.metadata,
    Column("scheme_id", ForeignKey("schemes.id", ondelete="CASCADE"), primary_key=True),
    Column("stage_code", ForeignKey("innovation_stages.code"), primary_key=True),
)
scheme_category_links = Table(
    "scheme_category_links",
    Base.metadata,
    Column("scheme_id", ForeignKey("schemes.id", ondelete="CASCADE"), primary_key=True),
    Column("category_code", ForeignKey("scheme_categories.code"), primary_key=True),
)
project_sectors = Table(
    "project_sectors",
    Base.metadata,
    Column("project_id", ForeignKey("innovation_projects.id", ondelete="CASCADE"), primary_key=True),
    Column("sector_code", ForeignKey("innovation_sectors.code"), primary_key=True),
)


# ---------------------------------------------------------------------------
# Innovation profiles and projects
# ---------------------------------------------------------------------------
class InnovationProfile(Base):
    """Person-level answers (who / where). Project-level facts live on projects."""

    __tablename__ = "innovation_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    applicant_type: Mapped[str | None] = mapped_column(String(40))
    country: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[str | None] = mapped_column(String(80))
    district: Mapped[str | None] = mapped_column(String(80))
    institution_name: Mapped[str | None] = mapped_column(String(255))
    has_institutional_affiliation: Mapped[bool | None] = mapped_column(Boolean)
    age: Mapped[int | None] = mapped_column(Integer)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    # free-form facts collected by progressive profiling (validated keys only)
    extra_facts: Mapped[dict] = mapped_column(JSONType, default=dict)
    updated_at: Mapped[dt.datetime] = _ts(onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class InnovationProject(Base):
    __tablename__ = "innovation_projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="My innovation")
    description: Mapped[str | None] = mapped_column(Text)
    problem_statement: Mapped[str | None] = mapped_column(Text)
    proposed_solution: Mapped[str | None] = mapped_column(Text)
    technology_used: Mapped[str | None] = mapped_column(Text)
    stage_code: Mapped[str | None] = mapped_column(ForeignKey("innovation_stages.code"))
    trl: Mapped[int | None] = mapped_column(Integer)  # None = unknown
    support_needed: Mapped[list] = mapped_column(JSONType, default=list)
    funding_requirement_inr: Mapped[float | None] = mapped_column(Numeric(16, 2))
    startup_registered: Mapped[bool | None] = mapped_column(Boolean)
    dpiit_recognised: Mapped[bool | None] = mapped_column(Boolean)
    incorporation_date: Mapped[dt.date | None] = mapped_column(Date)
    team_size: Mapped[int | None] = mapped_column(Integer)
    annual_revenue_inr: Mapped[float | None] = mapped_column(Numeric(16, 2))
    previous_funding_inr: Mapped[float | None] = mapped_column(Numeric(16, 2))
    previous_govt_grant: Mapped[bool | None] = mapped_column(Boolean)
    patent_status: Mapped[str | None] = mapped_column(String(40))  # none, idea, filed, granted
    has_customers: Mapped[bool | None] = mapped_column(Boolean)
    exports_or_intl_customers: Mapped[bool | None] = mapped_column(Boolean)
    available_documents: Mapped[list] = mapped_column(JSONType, default=list)
    extra_facts: Mapped[dict] = mapped_column(JSONType, default=dict)
    is_private: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = _ts()
    updated_at: Mapped[dt.datetime] = _ts(onupdate=utcnow)

    sectors: Mapped[list[InnovationSector]] = relationship(secondary=project_sectors, lazy="selectin")


# ---------------------------------------------------------------------------
# Organisations, sources, schemes
# ---------------------------------------------------------------------------
class FundingOrganisation(Base):
    __tablename__ = "funding_organisations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    short_name: Mapped[str | None] = mapped_column(String(60))
    org_type: Mapped[str] = mapped_column(String(40))
    level: Mapped[str] = mapped_column(String(20))  # national | state | international
    country: Mapped[str] = mapped_column(String(80), default="India")
    state: Mapped[str | None] = mapped_column(String(80))
    website_url: Mapped[str | None] = mapped_column(String(500))
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()


class SourceRegistry(Base):
    __tablename__ = "source_registry"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    organisation_id: Mapped[int | None] = mapped_column(ForeignKey("funding_organisations.id", ondelete="SET NULL"))
    url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(20), default="html")  # html, pdf, rss, api, manual
    level: Mapped[str] = mapped_column(String(20), default="national")
    crawl_frequency_hours: Mapped[int] = mapped_column(Integer, default=168)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    robots_allowed: Mapped[bool | None] = mapped_column(Boolean)
    last_checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_hash: Mapped[str | None] = mapped_column(String(64))
    last_status: Mapped[str | None] = mapped_column(String(40))
    terms_notes: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = _ts()

    organisation: Mapped[FundingOrganisation | None] = relationship(lazy="selectin")


class Scheme(Base):
    __tablename__ = "schemes"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    organisation_id: Mapped[int | None] = mapped_column(ForeignKey("funding_organisations.id", ondelete="SET NULL"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id", ondelete="SET NULL"))
    summary: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    official_url: Mapped[str | None] = mapped_column(String(1000))
    application_url: Mapped[str | None] = mapped_column(String(1000))
    country: Mapped[str] = mapped_column(String(80), default="India")
    geographic_scope: Mapped[str] = mapped_column(String(20), default="national")  # national|state|international
    eligible_states: Mapped[list] = mapped_column(JSONType, default=list)  # empty = all
    eligible_countries: Mapped[list] = mapped_column(JSONType, default=list)  # empty = all
    accepts_indian_applicants: Mapped[bool | None] = mapped_column(Boolean)
    applicant_types: Mapped[list] = mapped_column(JSONType, default=list)
    support_types: Mapped[list] = mapped_column(JSONType, default=list)
    funding_type: Mapped[str | None] = mapped_column(String(30))  # grant, loan, equity, prize, non_financial, mixed
    funding_min: Mapped[float | None] = mapped_column(Numeric(18, 2))
    funding_max: Mapped[float | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    funding_notes: Mapped[str | None] = mapped_column(Text)
    trl_min: Mapped[int | None] = mapped_column(Integer)
    trl_max: Mapped[int | None] = mapped_column(Integer)
    eligibility_text: Mapped[str | None] = mapped_column(Text)
    exclusion_criteria: Mapped[list] = mapped_column(JSONType, default=list)
    required_documents: Mapped[list] = mapped_column(JSONType, default=list)  # [{code,name,mandatory}]
    application_procedure: Mapped[list] = mapped_column(JSONType, default=list)  # ordered steps
    opens_at: Mapped[dt.date | None] = mapped_column(Date)
    closes_at: Mapped[dt.date | None] = mapped_column(Date, index=True)
    deadline_type: Mapped[str] = mapped_column(String(20), default="unknown")  # fixed|rolling|unknown
    application_status: Mapped[str] = mapped_column(String(20), default="unknown", index=True)
    contact: Mapped[dict] = mapped_column(JSONType, default=dict)
    lifecycle_status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified", index=True)
    last_verified_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("scheme_versions.id", use_alter=True, name="fk_scheme_current_version", ondelete="SET NULL")
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[dt.datetime] = _ts()
    updated_at: Mapped[dt.datetime] = _ts(onupdate=utcnow)

    organisation: Mapped[FundingOrganisation | None] = relationship(lazy="selectin")
    sectors: Mapped[list[InnovationSector]] = relationship(secondary=scheme_sectors, lazy="selectin")
    stages: Mapped[list[InnovationStage]] = relationship(secondary=scheme_stages, lazy="selectin")
    categories: Mapped[list[SchemeCategory]] = relationship(secondary=scheme_category_links, lazy="selectin")
    rules: Mapped[list["SchemeEligibilityRule"]] = relationship(
        back_populates="scheme", cascade="all, delete-orphan", lazy="selectin",
        order_by="SchemeEligibilityRule.sort_order",
    )

    __table_args__ = (Index("ix_schemes_visible", "lifecycle_status", "verification_status", "is_demo"),)


class SchemeEligibilityRule(Base):
    """One criterion. ``expression`` is a JSON rule tree (see eligibility/engine.py)."""

    __tablename__ = "scheme_eligibility_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    rule_key: Mapped[str] = mapped_column(String(60))
    label: Mapped[str] = mapped_column(String(300))
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    kind: Mapped[str] = mapped_column(String(20), default="eligibility")  # eligibility | exclusion
    expression: Mapped[dict] = mapped_column(JSONType)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_source_evidence.id", ondelete="SET NULL"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    scheme: Mapped[Scheme] = relationship(back_populates="rules")
    evidence: Mapped["SchemeSourceEvidence | None"] = relationship(lazy="selectin")

    __table_args__ = (UniqueConstraint("scheme_id", "rule_key"),)


class SchemeVersion(Base):
    __tablename__ = "scheme_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSONType)
    rules_snapshot: Mapped[list] = mapped_column(JSONType, default=list)
    change_summary: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verification_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("verification_requests.id", ondelete="SET NULL")
    )
    created_at: Mapped[dt.datetime] = _ts()

    __table_args__ = (UniqueConstraint("scheme_id", "version_no"),)


class SchemeDocument(Base):
    __tablename__ = "scheme_documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300))
    doc_type: Mapped[str] = mapped_column(String(30), default="guideline")
    url: Mapped[str | None] = mapped_column(String(1000))
    file_path: Mapped[str | None] = mapped_column(String(500))
    mime_type: Mapped[str | None] = mapped_column(String(100))
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    text_content: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int | None] = mapped_column(Integer)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[dt.datetime] = _ts()


class SchemeSourceEvidence(Base):
    __tablename__ = "scheme_source_evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_documents.id", ondelete="SET NULL"))
    field_name: Mapped[str] = mapped_column(String(60))
    quote: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(String(1000))
    captured_at: Mapped[dt.datetime] = _ts()


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    scheme_version_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_versions.id", ondelete="SET NULL"))
    document_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_documents.id", ondelete="CASCADE"))
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    section: Mapped[str | None] = mapped_column(String(200))
    page: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    embedding: Mapped[Any] = mapped_column(EmbeddingType, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(80))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = _ts()
    # HNSW approximate-nearest-neighbour index (cosine) for dense retrieval; PostgreSQL + pgvector only.
    __table_args__ = (
        Index("ix_document_chunks_embedding_hnsw", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}).ddl_if(dialect="postgresql"),
    )


# ---------------------------------------------------------------------------
# Intelligence outputs (traceable to scheme versions)
# ---------------------------------------------------------------------------
class EligibilityAssessment(Base):
    __tablename__ = "eligibility_assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("innovation_projects.id", ondelete="CASCADE"))
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    scheme_version_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_versions.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(30))
    result: Mapped[dict] = mapped_column(JSONType)
    facts_snapshot: Mapped[dict] = mapped_column(JSONType, default=dict)
    engine_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[dt.datetime] = _ts()

    __table_args__ = (Index("ix_assess_user_scheme", "user_id", "scheme_id"),)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(40), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("innovation_projects.id", ondelete="CASCADE"))
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    scheme_version_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_versions.id", ondelete="SET NULL"))
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("eligibility_assessments.id", ondelete="SET NULL"))
    score: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)
    eligibility_status: Mapped[str] = mapped_column(String(30))
    components: Mapped[dict] = mapped_column(JSONType)
    reasons: Mapped[list] = mapped_column(JSONType, default=list)
    weights_snapshot: Mapped[dict] = mapped_column(JSONType, default=dict)
    query: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()


# ---------------------------------------------------------------------------
# User activity
# ---------------------------------------------------------------------------
class SavedOpportunity(Base):
    __tablename__ = "saved_opportunities"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("innovation_projects.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()
    __table_args__ = (UniqueConstraint("user_id", "scheme_id"),)


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="deadline")  # deadline | opening | custom
    offset_days: Mapped[int | None] = mapped_column(Integer)
    target_date: Mapped[dt.date] = mapped_column(Date)  # the deadline/opening date it was scheduled for
    remind_on: Mapped[dt.date] = mapped_column(Date, index=True)
    note: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled|sent|cancelled
    created_at: Mapped[dt.datetime] = _ts()
    __table_args__ = (UniqueConstraint("user_id", "scheme_id", "kind", "target_date", "offset_days", "remind_on"),)


class ApplicationTracking(Base):
    __tablename__ = "application_tracking"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("innovation_projects.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(30), default="interested")
    notes: Mapped[str | None] = mapped_column(Text)
    applied_on: Mapped[dt.date | None] = mapped_column(Date)
    reported_outcome_amount: Mapped[float | None] = mapped_column(Numeric(16, 2))
    history: Mapped[list] = mapped_column(JSONType, default=list)
    source: Mapped[str] = mapped_column(String(30), default="self_reported")
    created_at: Mapped[dt.datetime] = _ts()
    updated_at: Mapped[dt.datetime] = _ts(onupdate=utcnow)
    __table_args__ = (UniqueConstraint("user_id", "scheme_id"),)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"))
    link: Mapped[str | None] = mapped_column(String(500))
    dedupe_key: Mapped[str] = mapped_column(String(255), unique=True)
    read_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    email_status: Mapped[str] = mapped_column(String(20), default="not_requested")
    created_at: Mapped[dt.datetime] = _ts()


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    in_app: Mapped[bool] = mapped_column(Boolean, default=True)
    email: Mapped[bool] = mapped_column(Boolean, default=False)
    deadline_offsets: Mapped[list] = mapped_column(JSONType, default=lambda: [30, 15, 7, 3, 1])
    deadline_reminders: Mapped[bool] = mapped_column(Boolean, default=True)
    new_matches: Mapped[bool] = mapped_column(Boolean, default=True)
    eligibility_changes: Mapped[bool] = mapped_column(Boolean, default=True)
    funding_changes: Mapped[bool] = mapped_column(Boolean, default=True)
    window_opening: Mapped[bool] = mapped_column(Boolean, default=True)
    saved_changes: Mapped[bool] = mapped_column(Boolean, default=True)
    missing_documents: Mapped[bool] = mapped_column(Boolean, default=True)


class EmailOutbox(Base):
    __tablename__ = "email_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    to_email: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|sent|failed|logged
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()
    sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("innovation_projects.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), default="New conversation")
    created_at: Mapped[dt.datetime] = _ts()
    messages: Mapped[list["ChatMessage"]] = relationship(
        cascade="all, delete-orphan", order_by="ChatMessage.id", lazy="selectin"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSONType, default=list)
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[dt.datetime] = _ts()


# ---------------------------------------------------------------------------
# Verification, ingestion, audit
# ---------------------------------------------------------------------------
class VerificationRequest(Base):
    __tablename__ = "verification_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id", ondelete="SET NULL"))
    document_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_documents.id", ondelete="SET NULL"))
    request_type: Mapped[str] = mapped_column(String(20))  # new|update|manual|reverify|retire
    proposed: Mapped[dict] = mapped_column(JSONType, default=dict)
    diff: Mapped[dict] = mapped_column(JSONType, default=dict)
    change_types: Mapped[list] = mapped_column(JSONType, default=list)
    evidence: Mapped[list] = mapped_column(JSONType, default=list)
    warnings: Mapped[list] = mapped_column(JSONType, default=list)
    extraction_method: Mapped[str | None] = mapped_column(String(30))
    duplicate_of_scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    review_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()
    reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(40), index=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id", ondelete="SET NULL"))
    url: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(30))  # success|unchanged|blocked_robots|error|manual
    http_status: Mapped[int | None] = mapped_column(Integer)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    changed: Mapped[bool] = mapped_column(Boolean, default=False)
    items_found: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[dt.datetime] = _ts()
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(60))
    details: Mapped[dict] = mapped_column(JSONType, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = _ts(index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONType)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[dt.datetime] = _ts(onupdate=utcnow)


class Feedback(Base):
    """University pilot feedback (usefulness, clarity, satisfaction)."""

    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(40))  # recommendation_useful|explanation_clarity|satisfaction|answer
    rating: Mapped[int] = mapped_column(Integer)  # 1..5
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _ts()


class SearchLog(Base):
    __tablename__ = "search_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    query: Mapped[str | None] = mapped_column(Text)
    filters: Mapped[dict] = mapped_column(JSONType, default=dict)
    mode: Mapped[str] = mapped_column(String(20))
    results_count: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0)
    created_at: Mapped[dt.datetime] = _ts()
