# Security and privacy

> These notes describe the design. **They are not a statement of legal compliance.** The platform was designed with
> India's Digital Personal Data Protection Act, 2023 (DPDP Act) in mind, but a qualified legal review, a privacy
> notice approved by the university and a data-processing record are required before any production use with real
> users.

## Data minimisation

- Collected: name, email, applicant type, institution, state, innovation sector/stage, project details, the
  documents a user says they *have* (checkboxes, not files), and activity (saved items, tracker, reminders, chats).
- **Not collected:** Aadhaar, PAN, bank details, date of birth, caste or other sensitive categories, or
  government-portal credentials. The application has no fields for them. Applications are made on official portals,
  never through StartupConnect.
- Progressive profiling asks a question only when a specific scheme's rule needs it.

## Purpose, consent and user rights (DPDP-aware design)

| Principle | Implementation |
|---|---|
| Notice and consent | Privacy consent recorded at registration with a version (`consent_version`, `consent_privacy_at`) |
| Separate, optional consents | Institution analytics, and sending project data to an external LLM; both off by default and changeable in Settings |
| Access / portability | `GET /api/privacy/export`: JSON of profile, projects, saved items, reminders, tracker, notifications, feedback, searches, chats |
| Erasure | `POST /api/privacy/delete-account` deletes the account and personal records; audit entries are de-identified |
| Purpose limitation | Institution admins see only aggregated counts for consenting users, with groups smaller than 3 suppressed; never project descriptions |
| Retention | Configured periods (`SC_RETENTION_*_DAYS`); automated purging is on the roadmap |
| Grievance contact | **To be named by the university** before launch |

## Confidential innovation data and AI

- Project descriptions are private to their owner by default. Reviewers and admins work with **scheme** data, not
  user projects.
- The default LLM (Ollama) runs on the StartupConnect server, so no data leaves it. If an administrator configures a
  hosted provider, they must set `SC_LLM_IS_EXTERNAL=true`. Without the user's explicit `external_llm` consent, the
  assistant then sends **no project details**, only the question and public scheme records.
- Prompt-injection defences:
  - Retrieved text is wrapped as untrusted data, with control characters and delimiter-spoofing tags stripped.
  - Known injection patterns are flagged.
  - The system prompt forbids following instructions found in documents.
  - Answers are grounding-checked: citation markers must point to provided sources, and numbers must appear in
    them. Otherwise the deterministic template answer is used.
- The assistant never states a probability of approval or guarantees funding, and every answer carries the
  disclaimer.

## Application security

| Area | Control |
|---|---|
| Passwords | bcrypt (12 rounds); minimum 10 characters mixing 3 character classes; reset tokens are single-use and time-limited; no account enumeration on forgot-password |
| Sessions | Signed JWT (HS256) with expiry; stored in `sessionStorage`, not cookies, so CSRF does not apply; cleared when the browser session ends. Tokens carry a fingerprint of the password hash, so a password change or reset signs out every other session; deactivated accounts are rejected on every request |
| Authorisation | Role → permission mapping enforced server-side on every admin/institution endpoint; users can only access their own records |
| Secrets | None hard-coded; everything is read from environment variables. Production refuses to start with the development secret key. `.env` is git-ignored |
| Rate limiting | Per session plus a per-IP ceiling; strict limit on auth endpoints |
| Headers | API: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, CSP `default-src 'none'`, and HSTS in production. SPA (nginx): CSP `default-src 'self'` with no inline scripts |
| Uploads | Admin-only; extension allow-list (PDF/HTML/TXT/MD/JSON); size limit; stored by SHA-256 outside the web root; parsed, never executed |
| Ingestion | Respects robots.txt (unreadable means disallowed); identifies itself; minimum delay between requests; never logs in, never bypasses CAPTCHAs |
| Audit | Admin, review, role, privacy and job actions are written to `audit_logs` |
| Containers | Backend runs as a non-root user; DB and Redis are not published to the host |

## Responsible AI and content integrity

- **Nothing is auto-published**: every extracted scheme passes human verification with evidence quotes.
- Synthetic data is labelled in the UI (**Demo data** badges), in names ("Demo …"), in organisations ("(synthetic)")
  and with example.org URLs. It is hidden when `SC_DATA_MODE=production`.
- Eligibility is decided by deterministic, inspectable rules, not by the LLM.

## Before a production launch

1. Legal review of the privacy notice, consents, retention and DPDP obligations; name a grievance officer.
2. A penetration test, or at least an OWASP ASVS L1 review; enable `SC_REQUIRE_EMAIL_VERIFICATION`.
3. Put TLS in front of the stack and move the rate limiter to Redis if running more than one replica.
4. Configure backups and an incident-response contact.
5. Review each source's terms of use before enabling it.
