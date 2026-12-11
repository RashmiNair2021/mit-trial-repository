# Data dictionary

Generated from the SQLAlchemy models by `backend/scripts/gen_db_docs.py`; do not edit by hand.
Types are shown as PostgreSQL types (JSON columns are JSONB on PostgreSQL and JSON on SQLite; `VECTOR(768)` requires pgvector).

## `email_outbox`

Every outgoing email (status sent / failed / logged when SMTP is not configured).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `to_email` | VARCHAR(255) | no |  |  |
| `subject` | VARCHAR(300) | no |  |  |
| `body` | TEXT | no |  |  |
| `status` | VARCHAR(20) | no |  | 'queued' |
| `error` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `sent_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |

## `funding_organisations`

Ministries, agencies, state bodies and international funders.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `name` | VARCHAR(255) | no | unique |  |
| `short_name` | VARCHAR(60) | yes |  |  |
| `org_type` | VARCHAR(40) | no |  |  |
| `level` | VARCHAR(20) | no |  |  |
| `country` | VARCHAR(80) | no |  | 'India' |
| `state` | VARCHAR(80) | yes |  |  |
| `website_url` | VARCHAR(500) | yes |  |  |
| `verification_status` | VARCHAR(30) | no |  | 'unverified' |
| `is_demo` | BOOLEAN | no |  | False |
| `notes` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `innovation_sectors`

Controlled sector vocabulary with matching keywords.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `code` | VARCHAR(40) | no | PK |  |
| `name` | VARCHAR(80) | no |  |  |
| `keywords` | JSON/JSONB | no |  |  |

## `innovation_stages`

The six lifecycle stages with indicative TRL ranges.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `code` | VARCHAR(40) | no | PK |  |
| `name` | VARCHAR(80) | no |  |  |
| `sort_order` | INTEGER | no |  |  |
| `description` | TEXT | no |  | '' |
| `trl_min` | INTEGER | yes |  |  |
| `trl_max` | INTEGER | yes |  |  |
| `typical_support` | JSON/JSONB | no |  |  |

## `institutions`

Universities / incubation centres users can be affiliated with.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `name` | VARCHAR(255) | no | indexed |  |
| `institution_type` | VARCHAR(40) | no |  | 'university' |
| `country` | VARCHAR(80) | no |  | 'India' |
| `state` | VARCHAR(80) | yes |  |  |
| `district` | VARCHAR(80) | yes |  |  |
| `is_demo` | BOOLEAN | no |  | False |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `permissions`

Permission codes checked by the API (e.g. schemes.verify).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `code` | VARCHAR(60) | no | unique |  |
| `description` | VARCHAR(255) | no |  | '' |

## `roles`

RBAC roles (user, institution_admin, reviewer, admin).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `name` | VARCHAR(40) | no | unique |  |
| `description` | VARCHAR(255) | no |  | '' |

## `scheme_categories`

Support categories (grant, incubation, IP support ...).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `code` | VARCHAR(40) | no | PK |  |
| `name` | VARCHAR(80) | no |  |  |
| `description` | VARCHAR(255) | no |  | '' |

## `role_permissions`

Many-to-many link between roles and permissions.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `role_id` | INTEGER | no | PK, FK → roles.id ON DELETE CASCADE |  |
| `permission_id` | INTEGER | no | PK, FK → permissions.id ON DELETE CASCADE |  |

## `source_registry`

Official sources (URL, type, crawl frequency, robots/terms status). Only verified + active sources are collected.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `name` | VARCHAR(255) | no |  |  |
| `organisation_id` | INTEGER | yes | FK → funding_organisations.id ON DELETE SET NULL |  |
| `url` | VARCHAR(1000) | no |  |  |
| `source_type` | VARCHAR(20) | no |  | 'html' |
| `level` | VARCHAR(20) | no |  | 'national' |
| `crawl_frequency_hours` | INTEGER | no |  | 168 |
| `active` | BOOLEAN | no |  | False |
| `verification_status` | VARCHAR(30) | no |  | 'unverified' |
| `robots_allowed` | BOOLEAN | yes |  |  |
| `last_checked_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |
| `last_hash` | VARCHAR(64) | yes |  |  |
| `last_status` | VARCHAR(40) | yes |  |  |
| `terms_notes` | TEXT | yes |  |  |
| `notes` | TEXT | yes |  |  |
| `is_demo` | BOOLEAN | no |  | False |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `users`

Accounts. Passwords are bcrypt hashes; consent timestamps and flags are stored here. No Aadhaar/PAN/bank data.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `email` | VARCHAR(255) | no | unique, indexed |  |
| `password_hash` | VARCHAR(255) | no |  |  |
| `full_name` | VARCHAR(120) | no |  | '' |
| `role_id` | INTEGER | no | FK → roles.id |  |
| `institution_id` | INTEGER | yes | FK → institutions.id ON DELETE SET NULL |  |
| `email_verified` | BOOLEAN | no |  | False |
| `is_active` | BOOLEAN | no |  | True |
| `is_demo` | BOOLEAN | no |  | False |
| `consent_privacy_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |
| `consent_version` | VARCHAR(20) | yes |  |  |
| `consent_external_llm` | BOOLEAN | no |  | False |
| `consent_institution_analytics` | BOOLEAN | no |  | False |
| `active_project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE SET NULL |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `last_login_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |

## `audit_logs`

Administrative and privacy-relevant actions (actor, entity, details, IP).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `actor_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL, indexed |  |
| `action` | VARCHAR(80) | no | indexed |  |
| `entity_type` | VARCHAR(60) | yes |  |  |
| `entity_id` | VARCHAR(60) | yes |  |  |
| `details` | JSON/JSONB | no |  |  |
| `ip_address` | VARCHAR(64) | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no | indexed |  |

## `auth_tokens`

Single-use email verification / password reset tokens (only SHA-256 hashes stored).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `purpose` | VARCHAR(30) | no |  |  |
| `token_hash` | VARCHAR(128) | no | unique |  |
| `expires_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `used_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `ingestion_logs`

One row per collection attempt (status, HTTP code, change detected).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `run_id` | VARCHAR(40) | no | indexed |  |
| `source_id` | INTEGER | yes | FK → source_registry.id ON DELETE SET NULL |  |
| `url` | VARCHAR(1000) | yes |  |  |
| `status` | VARCHAR(30) | no |  |  |
| `http_status` | INTEGER | yes |  |  |
| `content_hash` | VARCHAR(64) | yes |  |  |
| `changed` | BOOLEAN | no |  | False |
| `items_found` | INTEGER | no |  | 0 |
| `message` | TEXT | yes |  |  |
| `started_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `finished_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |

## `innovation_profiles`

Per-user applicant facts (type, location, affiliation, age only if a scheme needs it).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, unique |  |
| `applicant_type` | VARCHAR(40) | yes |  |  |
| `country` | VARCHAR(80) | yes |  |  |
| `state` | VARCHAR(80) | yes |  |  |
| `district` | VARCHAR(80) | yes |  |  |
| `institution_name` | VARCHAR(255) | yes |  |  |
| `has_institutional_affiliation` | BOOLEAN | yes |  |  |
| `age` | INTEGER | yes |  |  |
| `onboarding_completed` | BOOLEAN | no |  | False |
| `extra_facts` | JSON/JSONB | no |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `innovation_projects`

A user's innovations (several per account). Private by default.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `title` | VARCHAR(200) | no |  | 'My innovation' |
| `description` | TEXT | yes |  |  |
| `problem_statement` | TEXT | yes |  |  |
| `proposed_solution` | TEXT | yes |  |  |
| `technology_used` | TEXT | yes |  |  |
| `stage_code` | VARCHAR(40) | yes | FK → innovation_stages.code |  |
| `trl` | INTEGER | yes |  |  |
| `support_needed` | JSON/JSONB | no |  |  |
| `funding_requirement_inr` | NUMERIC(16, 2) | yes |  |  |
| `startup_registered` | BOOLEAN | yes |  |  |
| `dpiit_recognised` | BOOLEAN | yes |  |  |
| `incorporation_date` | DATE | yes |  |  |
| `team_size` | INTEGER | yes |  |  |
| `annual_revenue_inr` | NUMERIC(16, 2) | yes |  |  |
| `previous_funding_inr` | NUMERIC(16, 2) | yes |  |  |
| `previous_govt_grant` | BOOLEAN | yes |  |  |
| `patent_status` | VARCHAR(40) | yes |  |  |
| `has_customers` | BOOLEAN | yes |  |  |
| `exports_or_intl_customers` | BOOLEAN | yes |  |  |
| `available_documents` | JSON/JSONB | no |  |  |
| `extra_facts` | JSON/JSONB | no |  |  |
| `is_private` | BOOLEAN | no |  | True |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `notification_preferences`

Channel and topic preferences, reminder offsets.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `user_id` | INTEGER | no | PK, FK → users.id ON DELETE CASCADE |  |
| `in_app` | BOOLEAN | no |  | True |
| `email` | BOOLEAN | no |  | False |
| `deadline_offsets` | JSON/JSONB | no |  |  |
| `deadline_reminders` | BOOLEAN | no |  | True |
| `new_matches` | BOOLEAN | no |  | True |
| `eligibility_changes` | BOOLEAN | no |  | True |
| `funding_changes` | BOOLEAN | no |  | True |
| `window_opening` | BOOLEAN | no |  | True |
| `saved_changes` | BOOLEAN | no |  | True |
| `missing_documents` | BOOLEAN | no |  | True |

## `schemes`

Opportunities. Only lifecycle=published and verification=verified rows are visible to users.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_code` | VARCHAR(30) | no | unique |  |
| `name` | VARCHAR(300) | no | indexed |  |
| `organisation_id` | INTEGER | yes | FK → funding_organisations.id ON DELETE SET NULL |  |
| `source_id` | INTEGER | yes | FK → source_registry.id ON DELETE SET NULL |  |
| `summary` | TEXT | yes |  |  |
| `description` | TEXT | yes |  |  |
| `official_url` | VARCHAR(1000) | yes |  |  |
| `application_url` | VARCHAR(1000) | yes |  |  |
| `country` | VARCHAR(80) | no |  | 'India' |
| `geographic_scope` | VARCHAR(20) | no |  | 'national' |
| `eligible_states` | JSON/JSONB | no |  |  |
| `eligible_countries` | JSON/JSONB | no |  |  |
| `accepts_indian_applicants` | BOOLEAN | yes |  |  |
| `applicant_types` | JSON/JSONB | no |  |  |
| `support_types` | JSON/JSONB | no |  |  |
| `funding_type` | VARCHAR(30) | yes |  |  |
| `funding_min` | NUMERIC(18, 2) | yes |  |  |
| `funding_max` | NUMERIC(18, 2) | yes |  |  |
| `currency` | VARCHAR(3) | yes |  |  |
| `funding_notes` | TEXT | yes |  |  |
| `trl_min` | INTEGER | yes |  |  |
| `trl_max` | INTEGER | yes |  |  |
| `eligibility_text` | TEXT | yes |  |  |
| `exclusion_criteria` | JSON/JSONB | no |  |  |
| `required_documents` | JSON/JSONB | no |  |  |
| `application_procedure` | JSON/JSONB | no |  |  |
| `opens_at` | DATE | yes |  |  |
| `closes_at` | DATE | yes | indexed |  |
| `deadline_type` | VARCHAR(20) | no |  | 'unknown' |
| `application_status` | VARCHAR(20) | no | indexed | 'unknown' |
| `contact` | JSON/JSONB | no |  |  |
| `lifecycle_status` | VARCHAR(20) | no | indexed | 'draft' |
| `verification_status` | VARCHAR(30) | no | indexed | 'unverified' |
| `last_verified_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |
| `verified_by_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `current_version_id` | INTEGER | yes | FK → scheme_versions.id ON DELETE SET NULL |  |
| `is_demo` | BOOLEAN | no | indexed | False |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Indexes: `ix_schemes_visible` (lifecycle_status, verification_status, is_demo)

## `search_logs`

Search queries, parsed filters, result counts and latency (for evaluation).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `query` | TEXT | yes |  |  |
| `filters` | JSON/JSONB | no |  |  |
| `mode` | VARCHAR(20) | no |  |  |
| `results_count` | INTEGER | no |  | 0 |
| `latency_ms` | FLOAT | no |  | 0 |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `system_settings`

Key/value settings such as ranking weights.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `key` | VARCHAR(80) | no | PK |  |
| `value` | JSON/JSONB | no |  |  |
| `updated_by_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `application_tracking`

Self-reported application status with history.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE |  |
| `project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE SET NULL |  |
| `status` | VARCHAR(30) | no |  | 'interested' |
| `notes` | TEXT | yes |  |  |
| `applied_on` | DATE | yes |  |  |
| `reported_outcome_amount` | NUMERIC(16, 2) | yes |  |  |
| `history` | JSON/JSONB | no |  |  |
| `source` | VARCHAR(30) | no |  | 'self_reported' |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Unique together: (user_id, scheme_id)

## `chat_sessions`

Assistant conversations.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE SET NULL |  |
| `title` | VARCHAR(200) | no |  | 'New conversation' |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `feedback`

Pilot feedback ratings.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE SET NULL |  |
| `kind` | VARCHAR(40) | no |  |  |
| `rating` | INTEGER | no |  |  |
| `comment` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `notifications`

In-app notifications; dedupe_key is unique to prevent duplicates.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `kind` | VARCHAR(40) | no |  |  |
| `title` | VARCHAR(300) | no |  |  |
| `body` | TEXT | no |  | '' |
| `scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE CASCADE |  |
| `link` | VARCHAR(500) | yes |  |  |
| `dedupe_key` | VARCHAR(255) | no | unique |  |
| `read_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |
| `email_status` | VARCHAR(20) | no |  | 'not_requested' |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `project_sectors`

Many-to-many: project ↔ sector.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `project_id` | INTEGER | no | PK, FK → innovation_projects.id ON DELETE CASCADE |  |
| `sector_code` | VARCHAR(40) | no | PK, FK → innovation_sectors.code |  |

## `reminders`

Scheduled deadline/custom reminders (rescheduled when deadlines change).

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE |  |
| `kind` | VARCHAR(20) | no |  | 'deadline' |
| `offset_days` | INTEGER | yes |  |  |
| `target_date` | DATE | no |  |  |
| `remind_on` | DATE | no | indexed |  |
| `note` | VARCHAR(300) | yes |  |  |
| `status` | VARCHAR(20) | no |  | 'scheduled' |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Unique together: (user_id, scheme_id, kind, target_date, offset_days, remind_on)

## `saved_opportunities`

Bookmarks.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE |  |
| `project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE SET NULL |  |
| `notes` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Unique together: (user_id, scheme_id)

## `scheme_category_links`

Many-to-many: scheme ↔ category.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `scheme_id` | INTEGER | no | PK, FK → schemes.id ON DELETE CASCADE |  |
| `category_code` | VARCHAR(40) | no | PK, FK → scheme_categories.code |  |

## `scheme_documents`

Guideline documents (fetched or uploaded) with content hash and extracted text.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `source_id` | INTEGER | yes | FK → source_registry.id ON DELETE SET NULL |  |
| `title` | VARCHAR(300) | no |  |  |
| `doc_type` | VARCHAR(30) | no |  | 'guideline' |
| `url` | VARCHAR(1000) | yes |  |  |
| `file_path` | VARCHAR(500) | yes |  |  |
| `mime_type` | VARCHAR(100) | yes |  |  |
| `sha256` | VARCHAR(64) | yes | indexed |  |
| `text_content` | TEXT | yes |  |  |
| `page_count` | INTEGER | yes |  |  |
| `is_demo` | BOOLEAN | no |  | False |
| `fetched_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `scheme_sectors`

Many-to-many: scheme ↔ sector.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `scheme_id` | INTEGER | no | PK, FK → schemes.id ON DELETE CASCADE |  |
| `sector_code` | VARCHAR(40) | no | PK, FK → innovation_sectors.code |  |

## `scheme_stages`

Many-to-many: scheme ↔ stage.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `scheme_id` | INTEGER | no | PK, FK → schemes.id ON DELETE CASCADE |  |
| `stage_code` | VARCHAR(40) | no | PK, FK → innovation_stages.code |  |

## `chat_messages`

Assistant messages with citations and generation metadata.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `session_id` | INTEGER | no | FK → chat_sessions.id ON DELETE CASCADE, indexed |  |
| `role` | VARCHAR(20) | no |  |  |
| `content` | TEXT | no |  |  |
| `citations` | JSON/JSONB | no |  |  |
| `meta` | JSON/JSONB | no |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `scheme_source_evidence`

Verbatim quotes from official documents supporting a field or rule.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `document_id` | INTEGER | yes | FK → scheme_documents.id ON DELETE SET NULL |  |
| `field_name` | VARCHAR(60) | no |  |  |
| `quote` | TEXT | no |  |  |
| `page` | INTEGER | yes |  |  |
| `url` | VARCHAR(1000) | yes |  |  |
| `captured_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

## `verification_requests`

Review queue: proposed records/changes with evidence, warnings and reviewer decision.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `source_id` | INTEGER | yes | FK → source_registry.id ON DELETE SET NULL |  |
| `document_id` | INTEGER | yes | FK → scheme_documents.id ON DELETE SET NULL |  |
| `request_type` | VARCHAR(20) | no |  |  |
| `proposed` | JSON/JSONB | no |  |  |
| `diff` | JSON/JSONB | no |  |  |
| `change_types` | JSON/JSONB | no |  |  |
| `evidence` | JSON/JSONB | no |  |  |
| `warnings` | JSON/JSONB | no |  |  |
| `extraction_method` | VARCHAR(30) | yes |  |  |
| `duplicate_of_scheme_id` | INTEGER | yes | FK → schemes.id ON DELETE SET NULL |  |
| `status` | VARCHAR(20) | no | indexed | 'pending' |
| `reviewer_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `review_notes` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
| `reviewed_at` | TIMESTAMP WITH TIME ZONE | yes |  |  |

## `scheme_eligibility_rules`

Machine-readable eligibility/exclusion rules (JSON expression) with source evidence.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `rule_key` | VARCHAR(60) | no |  |  |
| `label` | VARCHAR(300) | no |  |  |
| `mandatory` | BOOLEAN | no |  | True |
| `kind` | VARCHAR(20) | no |  | 'eligibility' |
| `expression` | JSON/JSONB | no |  |  |
| `evidence_id` | INTEGER | yes | FK → scheme_source_evidence.id ON DELETE SET NULL |  |
| `sort_order` | INTEGER | no |  | 0 |

Unique together: (scheme_id, rule_key)

## `scheme_versions`

Immutable snapshots of every published version (fields + rules) with a change summary.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `version_no` | INTEGER | no |  |  |
| `snapshot` | JSON/JSONB | no |  |  |
| `rules_snapshot` | JSON/JSONB | no |  |  |
| `change_summary` | JSON/JSONB | no |  |  |
| `created_by_id` | INTEGER | yes | FK → users.id ON DELETE SET NULL |  |
| `verification_request_id` | INTEGER | yes | FK → verification_requests.id ON DELETE SET NULL |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Unique together: (scheme_id, version_no)

## `document_chunks`

Retrieval chunks with embeddings (pgvector) linked to scheme version and source URL.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE, indexed |  |
| `scheme_version_id` | INTEGER | yes | FK → scheme_versions.id ON DELETE SET NULL |  |
| `document_id` | INTEGER | yes | FK → scheme_documents.id ON DELETE CASCADE |  |
| `chunk_index` | INTEGER | no |  | 0 |
| `section` | VARCHAR(200) | yes |  |  |
| `page` | INTEGER | yes |  |  |
| `text` | TEXT | no |  |  |
| `source_url` | VARCHAR(1000) | yes |  |  |
| `embedding` | VECTOR(768) | yes |  |  |
| `embedding_model` | VARCHAR(80) | yes |  |  |
| `is_demo` | BOOLEAN | no |  | False |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Indexes: `ix_document_chunks_embedding_hnsw` (embedding) using hnsw

## `eligibility_assessments`

Deterministic eligibility results, traceable to scheme version and engine version.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE CASCADE |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE |  |
| `scheme_version_id` | INTEGER | yes | FK → scheme_versions.id ON DELETE SET NULL |  |
| `status` | VARCHAR(30) | no |  |  |
| `result` | JSON/JSONB | no |  |  |
| `facts_snapshot` | JSON/JSONB | no |  |  |
| `engine_version` | VARCHAR(20) | no |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |

Indexes: `ix_assess_user_scheme` (user_id, scheme_id)

## `recommendations`

Ranked recommendations with score components, reasons and weights snapshot.

| Column | Type | Null | Key / reference | Default |
|---|---|---|---|---|
| `id` | INTEGER | no | PK |  |
| `run_id` | VARCHAR(40) | no | indexed |  |
| `user_id` | INTEGER | no | FK → users.id ON DELETE CASCADE, indexed |  |
| `project_id` | INTEGER | yes | FK → innovation_projects.id ON DELETE CASCADE |  |
| `scheme_id` | INTEGER | no | FK → schemes.id ON DELETE CASCADE |  |
| `scheme_version_id` | INTEGER | yes | FK → scheme_versions.id ON DELETE SET NULL |  |
| `assessment_id` | INTEGER | yes | FK → eligibility_assessments.id ON DELETE SET NULL |  |
| `score` | FLOAT | no |  |  |
| `rank` | INTEGER | no |  |  |
| `eligibility_status` | VARCHAR(30) | no |  |  |
| `components` | JSON/JSONB | no |  |  |
| `reasons` | JSON/JSONB | no |  |  |
| `weights_snapshot` | JSON/JSONB | no |  |  |
| `query` | TEXT | yes |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | no |  |  |
