"""Generate the data dictionary (Markdown) and ERD (Mermaid) from the SQLAlchemy models.

Usage:  python -m scripts.gen_db_docs        (from backend/)
Writes: docs/database/DATA_DICTIONARY.md and docs/diagrams/06-erd.mmd
"""
from __future__ import annotations

import pathlib
import re

from sqlalchemy import JSON

import app.models  # noqa: F401
from app.core.database import Base

ROOT = pathlib.Path(__file__).resolve().parents[2]

PURPOSE = {
    "roles": "RBAC roles (user, institution_admin, reviewer, admin).",
    "permissions": "Permission codes checked by the API (e.g. schemes.verify).",
    "role_permissions": "Many-to-many link between roles and permissions.",
    "institutions": "Universities / incubation centres users can be affiliated with.",
    "users": "Accounts. Passwords are bcrypt hashes; consent timestamps and flags are stored here. No Aadhaar/PAN/bank data.",
    "auth_tokens": "Single-use email verification / password reset tokens (only SHA-256 hashes stored).",
    "innovation_sectors": "Controlled sector vocabulary with matching keywords.",
    "innovation_stages": "The six lifecycle stages with indicative TRL ranges.",
    "scheme_categories": "Support categories (grant, incubation, IP support ...).",
    "innovation_profiles": "Per-user applicant facts (type, location, affiliation, age only if a scheme needs it).",
    "innovation_projects": "A user's innovations (several per account). Private by default.",
    "project_sectors": "Many-to-many: project ↔ sector.",
    "funding_organisations": "Ministries, agencies, state bodies and international funders.",
    "source_registry": "Official sources (URL, type, crawl frequency, robots/terms status). Only verified + active sources are collected.",
    "schemes": "Opportunities. Only lifecycle=published and verification=verified rows are visible to users.",
    "scheme_sectors": "Many-to-many: scheme ↔ sector.",
    "scheme_stages": "Many-to-many: scheme ↔ stage.",
    "scheme_category_links": "Many-to-many: scheme ↔ category.",
    "scheme_eligibility_rules": "Machine-readable eligibility/exclusion rules (JSON expression) with source evidence.",
    "scheme_versions": "Immutable snapshots of every published version (fields + rules) with a change summary.",
    "scheme_documents": "Guideline documents (fetched or uploaded) with content hash and extracted text.",
    "scheme_source_evidence": "Verbatim quotes from official documents supporting a field or rule.",
    "document_chunks": "Retrieval chunks with embeddings (pgvector) linked to scheme version and source URL.",
    "eligibility_assessments": "Deterministic eligibility results, traceable to scheme version and engine version.",
    "recommendations": "Ranked recommendations with score components, reasons and weights snapshot.",
    "saved_opportunities": "Bookmarks.",
    "reminders": "Scheduled deadline/custom reminders (rescheduled when deadlines change).",
    "application_tracking": "Self-reported application status with history.",
    "notifications": "In-app notifications; dedupe_key is unique to prevent duplicates.",
    "notification_preferences": "Channel and topic preferences, reminder offsets.",
    "email_outbox": "Every outgoing email (status sent / failed / logged when SMTP is not configured).",
    "chat_sessions": "Assistant conversations.",
    "chat_messages": "Assistant messages with citations and generation metadata.",
    "verification_requests": "Review queue: proposed records/changes with evidence, warnings and reviewer decision.",
    "ingestion_logs": "One row per collection attempt (status, HTTP code, change detected).",
    "audit_logs": "Administrative and privacy-relevant actions (actor, entity, details, IP).",
    "system_settings": "Key/value settings such as ranking weights.",
    "feedback": "Pilot feedback ratings.",
    "search_logs": "Search queries, parsed filters, result counts and latency (for evaluation).",
}


def coltype(c) -> str:
    t = c.type
    if isinstance(t, JSON) or "JSON" in type(t).__name__:
        return "JSON/JSONB"
    name = type(t).__name__
    if name in ("Variant",):
        return "JSON/JSONB"
    s = str(t.compile()) if not hasattr(t, "impl") else str(t)
    try:
        s = t.compile(dialect=__import__("sqlalchemy.dialects.postgresql", fromlist=["dialect"]).dialect())
    except Exception:  # noqa: BLE001
        s = name
    return str(s)


def main() -> None:
    tables = Base.metadata.sorted_tables
    md = ["# Data dictionary", "",
          "Generated from the SQLAlchemy models by `backend/scripts/gen_db_docs.py`; do not edit by hand.",
          "Types are shown as PostgreSQL types (JSON columns are JSONB on PostgreSQL and JSON on SQLite; "
          "`VECTOR(768)` requires pgvector).", ""]
    for t in tables:
        md += [f"## `{t.name}`", "", PURPOSE.get(t.name, ""), "",
               "| Column | Type | Null | Key / reference | Default |", "|---|---|---|---|---|"]
        for c in t.columns:
            keys = []
            if c.primary_key:
                keys.append("PK")
            for fk in c.foreign_keys:
                od = f" ON DELETE {fk.ondelete}" if fk.ondelete else ""
                keys.append(f"FK → {fk.target_fullname}{od}")
            if c.unique:
                keys.append("unique")
            if c.index:
                keys.append("indexed")
            default = ""
            if c.default is not None and getattr(c.default, "is_scalar", False):
                default = repr(c.default.arg)
            elif c.server_default is not None:
                default = "server"
            md.append(f"| `{c.name}` | {coltype(c)} | {'yes' if c.nullable else 'no'} | {', '.join(keys)} | {default} |")
        extra = [f"`{i.name}` ({', '.join(col.name for col in i.columns)}){' unique' if i.unique else ''}"
                 + (f" using {i.dialect_options['postgresql']['using']}" if i.dialect_options["postgresql"].get("using") else "")
                 for i in t.indexes if not (len(i.columns) == 1 and list(i.columns)[0].index)]
        uniq = [f"({', '.join(col.name for col in u.columns)})" for u in t.constraints
                if u.__class__.__name__ == "UniqueConstraint" and len(u.columns) > 1]
        if extra:
            md += ["", "Indexes: " + "; ".join(extra)]
        if uniq:
            md += ["", "Unique together: " + "; ".join(uniq)]
        md.append("")
    (ROOT / "docs/database/DATA_DICTIONARY.md").write_text("\n".join(md))

    er = ["erDiagram"]
    for t in tables:
        er.append(f"    {t.name} {{")
        for c in t.columns:
            ty = re.sub(r"[^A-Za-z0-9_]", "", coltype(c).split("(")[0]) or "TEXT"
            tag = " PK" if c.primary_key else (" FK" if c.foreign_keys else "")
            er.append(f"        {ty} {c.name}{tag}")
        er.append("    }")
    for t in tables:
        for c in t.columns:
            for fk in c.foreign_keys:
                card = "|o--o{" if c.nullable else "||--o{"
                er.append(f"    {fk.column.table.name} {card} {t.name} : \"{c.name}\"")
    (ROOT / "docs/diagrams/06-erd.mmd").write_text("\n".join(er) + "\n")
    print(f"{len(tables)} tables documented")


if __name__ == "__main__":
    main()
