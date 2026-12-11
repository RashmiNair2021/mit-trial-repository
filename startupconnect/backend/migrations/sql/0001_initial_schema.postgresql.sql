BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE email_outbox (
    id SERIAL NOT NULL, 
    to_email VARCHAR(255) NOT NULL, 
    subject VARCHAR(300) NOT NULL, 
    body TEXT NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    error TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    sent_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id)
);

CREATE TABLE funding_organisations (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    short_name VARCHAR(60), 
    org_type VARCHAR(40) NOT NULL, 
    level VARCHAR(20) NOT NULL, 
    country VARCHAR(80) NOT NULL, 
    state VARCHAR(80), 
    website_url VARCHAR(500), 
    verification_status VARCHAR(30) NOT NULL, 
    is_demo BOOLEAN NOT NULL, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE TABLE innovation_sectors (
    code VARCHAR(40) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    keywords JSONB NOT NULL, 
    PRIMARY KEY (code)
);

CREATE TABLE innovation_stages (
    code VARCHAR(40) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    sort_order INTEGER NOT NULL, 
    description TEXT NOT NULL, 
    trl_min INTEGER, 
    trl_max INTEGER, 
    typical_support JSONB NOT NULL, 
    PRIMARY KEY (code)
);

CREATE TABLE institutions (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    institution_type VARCHAR(40) NOT NULL, 
    country VARCHAR(80) NOT NULL, 
    state VARCHAR(80), 
    district VARCHAR(80), 
    is_demo BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_institutions_name ON institutions (name);

CREATE TABLE permissions (
    id SERIAL NOT NULL, 
    code VARCHAR(60) NOT NULL, 
    description VARCHAR(255) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code)
);

CREATE TABLE roles (
    id SERIAL NOT NULL, 
    name VARCHAR(40) NOT NULL, 
    description VARCHAR(255) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE TABLE scheme_categories (
    code VARCHAR(40) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    description VARCHAR(255) NOT NULL, 
    PRIMARY KEY (code)
);

CREATE TABLE role_permissions (
    role_id INTEGER NOT NULL, 
    permission_id INTEGER NOT NULL, 
    PRIMARY KEY (role_id, permission_id), 
    FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE, 
    FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE
);

CREATE TABLE source_registry (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    organisation_id INTEGER, 
    url VARCHAR(1000) NOT NULL, 
    source_type VARCHAR(20) NOT NULL, 
    level VARCHAR(20) NOT NULL, 
    crawl_frequency_hours INTEGER NOT NULL, 
    active BOOLEAN NOT NULL, 
    verification_status VARCHAR(30) NOT NULL, 
    robots_allowed BOOLEAN, 
    last_checked_at TIMESTAMP WITH TIME ZONE, 
    last_hash VARCHAR(64), 
    last_status VARCHAR(40), 
    terms_notes TEXT, 
    notes TEXT, 
    is_demo BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(organisation_id) REFERENCES funding_organisations (id) ON DELETE SET NULL
);

CREATE TABLE users (
    id SERIAL NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    role_id INTEGER NOT NULL, 
    institution_id INTEGER, 
    email_verified BOOLEAN NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_demo BOOLEAN NOT NULL, 
    consent_privacy_at TIMESTAMP WITH TIME ZONE, 
    consent_version VARCHAR(20), 
    consent_external_llm BOOLEAN NOT NULL, 
    consent_institution_analytics BOOLEAN NOT NULL, 
    active_project_id INTEGER, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    last_login_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id) ON DELETE SET NULL, 
    FOREIGN KEY(role_id) REFERENCES roles (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE audit_logs (
    id SERIAL NOT NULL, 
    actor_id INTEGER, 
    action VARCHAR(80) NOT NULL, 
    entity_type VARCHAR(60), 
    entity_id VARCHAR(60), 
    details JSONB NOT NULL, 
    ip_address VARCHAR(64), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE TABLE auth_tokens (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    purpose VARCHAR(30) NOT NULL, 
    token_hash VARCHAR(128) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    used_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (token_hash)
);

CREATE INDEX ix_auth_tokens_user_id ON auth_tokens (user_id);

CREATE TABLE ingestion_logs (
    id SERIAL NOT NULL, 
    run_id VARCHAR(40) NOT NULL, 
    source_id INTEGER, 
    url VARCHAR(1000), 
    status VARCHAR(30) NOT NULL, 
    http_status INTEGER, 
    content_hash VARCHAR(64), 
    changed BOOLEAN NOT NULL, 
    items_found INTEGER NOT NULL, 
    message TEXT, 
    started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    finished_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(source_id) REFERENCES source_registry (id) ON DELETE SET NULL
);

CREATE INDEX ix_ingestion_logs_run_id ON ingestion_logs (run_id);

CREATE TABLE innovation_profiles (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    applicant_type VARCHAR(40), 
    country VARCHAR(80), 
    state VARCHAR(80), 
    district VARCHAR(80), 
    institution_name VARCHAR(255), 
    has_institutional_affiliation BOOLEAN, 
    age INTEGER, 
    onboarding_completed BOOLEAN NOT NULL, 
    extra_facts JSONB NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id)
);

CREATE TABLE innovation_projects (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    description TEXT, 
    problem_statement TEXT, 
    proposed_solution TEXT, 
    technology_used TEXT, 
    stage_code VARCHAR(40), 
    trl INTEGER, 
    support_needed JSONB NOT NULL, 
    funding_requirement_inr NUMERIC(16, 2), 
    startup_registered BOOLEAN, 
    dpiit_recognised BOOLEAN, 
    incorporation_date DATE, 
    team_size INTEGER, 
    annual_revenue_inr NUMERIC(16, 2), 
    previous_funding_inr NUMERIC(16, 2), 
    previous_govt_grant BOOLEAN, 
    patent_status VARCHAR(40), 
    has_customers BOOLEAN, 
    exports_or_intl_customers BOOLEAN, 
    available_documents JSONB NOT NULL, 
    extra_facts JSONB NOT NULL, 
    is_private BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(stage_code) REFERENCES innovation_stages (code), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_innovation_projects_user_id ON innovation_projects (user_id);

CREATE TABLE notification_preferences (
    user_id INTEGER NOT NULL, 
    in_app BOOLEAN NOT NULL, 
    email BOOLEAN NOT NULL, 
    deadline_offsets JSONB NOT NULL, 
    deadline_reminders BOOLEAN NOT NULL, 
    new_matches BOOLEAN NOT NULL, 
    eligibility_changes BOOLEAN NOT NULL, 
    funding_changes BOOLEAN NOT NULL, 
    window_opening BOOLEAN NOT NULL, 
    saved_changes BOOLEAN NOT NULL, 
    missing_documents BOOLEAN NOT NULL, 
    PRIMARY KEY (user_id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE schemes (
    id SERIAL NOT NULL, 
    scheme_code VARCHAR(30) NOT NULL, 
    name VARCHAR(300) NOT NULL, 
    organisation_id INTEGER, 
    source_id INTEGER, 
    summary TEXT, 
    description TEXT, 
    official_url VARCHAR(1000), 
    application_url VARCHAR(1000), 
    country VARCHAR(80) NOT NULL, 
    geographic_scope VARCHAR(20) NOT NULL, 
    eligible_states JSONB NOT NULL, 
    eligible_countries JSONB NOT NULL, 
    accepts_indian_applicants BOOLEAN, 
    applicant_types JSONB NOT NULL, 
    support_types JSONB NOT NULL, 
    funding_type VARCHAR(30), 
    funding_min NUMERIC(18, 2), 
    funding_max NUMERIC(18, 2), 
    currency VARCHAR(3), 
    funding_notes TEXT, 
    trl_min INTEGER, 
    trl_max INTEGER, 
    eligibility_text TEXT, 
    exclusion_criteria JSONB NOT NULL, 
    required_documents JSONB NOT NULL, 
    application_procedure JSONB NOT NULL, 
    opens_at DATE, 
    closes_at DATE, 
    deadline_type VARCHAR(20) NOT NULL, 
    application_status VARCHAR(20) NOT NULL, 
    contact JSONB NOT NULL, 
    lifecycle_status VARCHAR(20) NOT NULL, 
    verification_status VARCHAR(30) NOT NULL, 
    last_verified_at TIMESTAMP WITH TIME ZONE, 
    verified_by_id INTEGER, 
    current_version_id INTEGER, 
    is_demo BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(organisation_id) REFERENCES funding_organisations (id) ON DELETE SET NULL, 
    FOREIGN KEY(source_id) REFERENCES source_registry (id) ON DELETE SET NULL, 
    FOREIGN KEY(verified_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (scheme_code)
);

CREATE INDEX ix_schemes_application_status ON schemes (application_status);

CREATE INDEX ix_schemes_closes_at ON schemes (closes_at);

CREATE INDEX ix_schemes_is_demo ON schemes (is_demo);

CREATE INDEX ix_schemes_lifecycle_status ON schemes (lifecycle_status);

CREATE INDEX ix_schemes_name ON schemes (name);

CREATE INDEX ix_schemes_verification_status ON schemes (verification_status);

CREATE INDEX ix_schemes_visible ON schemes (lifecycle_status, verification_status, is_demo);

CREATE TABLE search_logs (
    id SERIAL NOT NULL, 
    user_id INTEGER, 
    query TEXT, 
    filters JSONB NOT NULL, 
    mode VARCHAR(20) NOT NULL, 
    results_count INTEGER NOT NULL, 
    latency_ms FLOAT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE system_settings (
    key VARCHAR(80) NOT NULL, 
    value JSONB NOT NULL, 
    updated_by_id INTEGER, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (key), 
    FOREIGN KEY(updated_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE application_tracking (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    project_id INTEGER, 
    status VARCHAR(30) NOT NULL, 
    notes TEXT, 
    applied_on DATE, 
    reported_outcome_amount NUMERIC(16, 2), 
    history JSONB NOT NULL, 
    source VARCHAR(30) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id, scheme_id)
);

CREATE INDEX ix_application_tracking_user_id ON application_tracking (user_id);

CREATE TABLE chat_sessions (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    project_id INTEGER, 
    title VARCHAR(200) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_sessions_user_id ON chat_sessions (user_id);

CREATE TABLE feedback (
    id SERIAL NOT NULL, 
    user_id INTEGER, 
    scheme_id INTEGER, 
    kind VARCHAR(40) NOT NULL, 
    rating INTEGER NOT NULL, 
    comment TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE notifications (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    kind VARCHAR(40) NOT NULL, 
    title VARCHAR(300) NOT NULL, 
    body TEXT NOT NULL, 
    scheme_id INTEGER, 
    link VARCHAR(500), 
    dedupe_key VARCHAR(255) NOT NULL, 
    read_at TIMESTAMP WITH TIME ZONE, 
    email_status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (dedupe_key)
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE project_sectors (
    project_id INTEGER NOT NULL, 
    sector_code VARCHAR(40) NOT NULL, 
    PRIMARY KEY (project_id, sector_code), 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE CASCADE, 
    FOREIGN KEY(sector_code) REFERENCES innovation_sectors (code)
);

CREATE TABLE reminders (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    offset_days INTEGER, 
    target_date DATE NOT NULL, 
    remind_on DATE NOT NULL, 
    note VARCHAR(300), 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id, scheme_id, kind, target_date, offset_days, remind_on)
);

CREATE INDEX ix_reminders_remind_on ON reminders (remind_on);

CREATE INDEX ix_reminders_user_id ON reminders (user_id);

CREATE TABLE saved_opportunities (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    project_id INTEGER, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id, scheme_id)
);

CREATE INDEX ix_saved_opportunities_user_id ON saved_opportunities (user_id);

CREATE TABLE scheme_category_links (
    scheme_id INTEGER NOT NULL, 
    category_code VARCHAR(40) NOT NULL, 
    PRIMARY KEY (scheme_id, category_code), 
    FOREIGN KEY(category_code) REFERENCES scheme_categories (code), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE
);

CREATE TABLE scheme_documents (
    id SERIAL NOT NULL, 
    scheme_id INTEGER, 
    source_id INTEGER, 
    title VARCHAR(300) NOT NULL, 
    doc_type VARCHAR(30) NOT NULL, 
    url VARCHAR(1000), 
    file_path VARCHAR(500), 
    mime_type VARCHAR(100), 
    sha256 VARCHAR(64), 
    text_content TEXT, 
    page_count INTEGER, 
    is_demo BOOLEAN NOT NULL, 
    fetched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(source_id) REFERENCES source_registry (id) ON DELETE SET NULL
);

CREATE INDEX ix_scheme_documents_scheme_id ON scheme_documents (scheme_id);

CREATE INDEX ix_scheme_documents_sha256 ON scheme_documents (sha256);

CREATE TABLE scheme_sectors (
    scheme_id INTEGER NOT NULL, 
    sector_code VARCHAR(40) NOT NULL, 
    PRIMARY KEY (scheme_id, sector_code), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(sector_code) REFERENCES innovation_sectors (code)
);

CREATE TABLE scheme_stages (
    scheme_id INTEGER NOT NULL, 
    stage_code VARCHAR(40) NOT NULL, 
    PRIMARY KEY (scheme_id, stage_code), 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(stage_code) REFERENCES innovation_stages (code)
);

CREATE TABLE chat_messages (
    id SERIAL NOT NULL, 
    session_id INTEGER NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    content TEXT NOT NULL, 
    citations JSONB NOT NULL, 
    meta JSONB NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_messages_session_id ON chat_messages (session_id);

CREATE TABLE scheme_source_evidence (
    id SERIAL NOT NULL, 
    scheme_id INTEGER, 
    document_id INTEGER, 
    field_name VARCHAR(60) NOT NULL, 
    quote TEXT NOT NULL, 
    page INTEGER, 
    url VARCHAR(1000), 
    captured_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES scheme_documents (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE
);

CREATE INDEX ix_scheme_source_evidence_scheme_id ON scheme_source_evidence (scheme_id);

CREATE TABLE verification_requests (
    id SERIAL NOT NULL, 
    scheme_id INTEGER, 
    source_id INTEGER, 
    document_id INTEGER, 
    request_type VARCHAR(20) NOT NULL, 
    proposed JSONB NOT NULL, 
    diff JSONB NOT NULL, 
    change_types JSONB NOT NULL, 
    evidence JSONB NOT NULL, 
    warnings JSONB NOT NULL, 
    extraction_method VARCHAR(30), 
    duplicate_of_scheme_id INTEGER, 
    status VARCHAR(20) NOT NULL, 
    reviewer_id INTEGER, 
    review_notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    reviewed_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES scheme_documents (id) ON DELETE SET NULL, 
    FOREIGN KEY(duplicate_of_scheme_id) REFERENCES schemes (id) ON DELETE SET NULL, 
    FOREIGN KEY(reviewer_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(source_id) REFERENCES source_registry (id) ON DELETE SET NULL
);

CREATE INDEX ix_verification_requests_scheme_id ON verification_requests (scheme_id);

CREATE INDEX ix_verification_requests_status ON verification_requests (status);

CREATE TABLE scheme_eligibility_rules (
    id SERIAL NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    rule_key VARCHAR(60) NOT NULL, 
    label VARCHAR(300) NOT NULL, 
    mandatory BOOLEAN NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    expression JSONB NOT NULL, 
    evidence_id INTEGER, 
    sort_order INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(evidence_id) REFERENCES scheme_source_evidence (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    UNIQUE (scheme_id, rule_key)
);

CREATE INDEX ix_scheme_eligibility_rules_scheme_id ON scheme_eligibility_rules (scheme_id);

CREATE TABLE scheme_versions (
    id SERIAL NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    version_no INTEGER NOT NULL, 
    snapshot JSONB NOT NULL, 
    rules_snapshot JSONB NOT NULL, 
    change_summary JSONB NOT NULL, 
    created_by_id INTEGER, 
    verification_request_id INTEGER, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(verification_request_id) REFERENCES verification_requests (id) ON DELETE SET NULL, 
    UNIQUE (scheme_id, version_no)
);

CREATE INDEX ix_scheme_versions_scheme_id ON scheme_versions (scheme_id);

CREATE TABLE document_chunks (
    id SERIAL NOT NULL, 
    scheme_id INTEGER NOT NULL, 
    scheme_version_id INTEGER, 
    document_id INTEGER, 
    chunk_index INTEGER NOT NULL, 
    section VARCHAR(200), 
    page INTEGER, 
    text TEXT NOT NULL, 
    source_url VARCHAR(1000), 
    embedding VECTOR(768), 
    embedding_model VARCHAR(80), 
    is_demo BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES scheme_documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_version_id) REFERENCES scheme_versions (id) ON DELETE SET NULL
);

CREATE INDEX ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX ix_document_chunks_scheme_id ON document_chunks (scheme_id);

CREATE TABLE eligibility_assessments (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    project_id INTEGER, 
    scheme_id INTEGER NOT NULL, 
    scheme_version_id INTEGER, 
    status VARCHAR(30) NOT NULL, 
    result JSONB NOT NULL, 
    facts_snapshot JSONB NOT NULL, 
    engine_version VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_version_id) REFERENCES scheme_versions (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_assess_user_scheme ON eligibility_assessments (user_id, scheme_id);

CREATE INDEX ix_eligibility_assessments_user_id ON eligibility_assessments (user_id);

CREATE TABLE recommendations (
    id SERIAL NOT NULL, 
    run_id VARCHAR(40) NOT NULL, 
    user_id INTEGER NOT NULL, 
    project_id INTEGER, 
    scheme_id INTEGER NOT NULL, 
    scheme_version_id INTEGER, 
    assessment_id INTEGER, 
    score FLOAT NOT NULL, 
    rank INTEGER NOT NULL, 
    eligibility_status VARCHAR(30) NOT NULL, 
    components JSONB NOT NULL, 
    reasons JSONB NOT NULL, 
    weights_snapshot JSONB NOT NULL, 
    query TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assessment_id) REFERENCES eligibility_assessments (id) ON DELETE SET NULL, 
    FOREIGN KEY(project_id) REFERENCES innovation_projects (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_id) REFERENCES schemes (id) ON DELETE CASCADE, 
    FOREIGN KEY(scheme_version_id) REFERENCES scheme_versions (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_recommendations_run_id ON recommendations (run_id);

CREATE INDEX ix_recommendations_user_id ON recommendations (user_id);

ALTER TABLE users ADD CONSTRAINT fk_user_active_project FOREIGN KEY(active_project_id) REFERENCES innovation_projects (id) ON DELETE SET NULL;

ALTER TABLE schemes ADD CONSTRAINT fk_scheme_current_version FOREIGN KEY(current_version_id) REFERENCES scheme_versions (id) ON DELETE SET NULL;

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

