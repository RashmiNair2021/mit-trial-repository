# Requirements traceability matrix

Sources:
- **PDF**: "StartupConnect — From Ideas to Opportunities" (16 pages).
- **Brief**: the development specification.

Status values:
- ✅ implemented and tested;
- ◐ implemented, partly verified;
- ○ not implemented (see [ROADMAP.md](ROADMAP.md)).

| ID | Requirement (source) | Implementation | Verification | Status |
|---|---|---|---|---|
| R1 | Single trusted gateway to national, state, institutional and global opportunities (PDF p.3–5) | Scheme repository with `scope` national / state / institutional / international and organisation types; Explore | `test_api.py` explore/filter tests; e2e landing search | ✅ |
| R2 | Serve students, faculty, founders, institutions (PDF p.2, p.12) | `applicant_type` in profiles and rules; roles user / institution_admin / reviewer / admin | Persona e2e tests (Ananya, Dr. Meera, Arjun, institution admin) | ✅ |
| R3 | User journey: tell us → recommendations → eligibility → stay informed (PDF p.6–9) | Onboarding, Dashboard, SchemeDetail, Calendar/Notifications | e2e Ananya journey | ✅ |
| R4 | Five-question onboarding plus progressive profiling (Brief) | `Onboarding.tsx` (5 steps), `POST /api/onboarding`, follow-up questions → `POST /api/profile/facts` | e2e follow-up step; `test_api.py` | ✅ |
| R5 | Multiple projects per account (Brief) | `innovation_projects`, active project, Profile page CRUD | `test_api.py` projects | ✅ |
| R6 | Six lifecycle stages with TRL mapping (PDF p.10, Brief) | `core/vocab.py` STAGES (Idea → Global Expansion, TRL 1–9), journey visual | Vitest component test; API vocab | ✅ |
| R7 | Three eligibility indicators with explanations (PDF p.8) | `services/eligibility/engine.py`, three-valued logic, badges with the brief's wording | `test_eligibility_engine.py`; evaluation: 40 cases, accuracy 1.000, 0 critical errors | ✅ |
| R8 | Required disclaimer verbatim; no approval probability (Brief) | `DISCLAIMER` in eligibility, assistant and UI; score labelled as profile fit | Evaluation disclaimer rate 1.000; e2e checks the text | ✅ |
| R9 | Ranking weights 35/20/15/10/10/5/5, admin-tunable (Brief) | `recommendation/ranker.py`, Admin → People → Weights | `test_ai_components.py` | ✅ |
| R10 | Natural-language search, hybrid retrieval (BM25 + dense + RRF + rerank) (Brief) | `services/retrieval/*`, five modes | Evaluation compares 5 approaches | ✅ |
| R11 | Local LLM via Ollama (qwen2.5:3b, nomic-embed-text) behind an abstraction; core works without it (Brief) | `services/llm/provider.py`, hash-embedding and template fallbacks | Fallback path tested and evaluated; **Ollama path not exercised in the build environment** | ◐ |
| R12 | AI assistant with citations, no hallucinated facts (PDF p.7, Brief) | `services/assistant.py`, `[S#]` citations, grounding check, relevance gate, injection guard | Evaluation: citation validity 1.0, 0/220 unsupported numbers, OOS 1.0, injection 0 | ◐ (template mode measured; LLM mode not) |
| R13 | Compare up to 4 opportunities (Brief) | `POST /api/compare` (2–4), Compare page | e2e compare; API validation | ✅ |
| R14 | Deadline calendar, ICS export (PDF p.9) | FullCalendar page, `/api/calendar/export.ics`, per-scheme `.ics` | e2e ICS download | ✅ |
| R15 | Reminders 30/15/7/3/1 days, in-app + email (PDF p.9, Brief) | `notifications/service.py`, Celery beat / in-process scheduler, SMTP or outbox | `test_ingestion_notifications.py` | ✅ |
| R16 | Application tracker (Brief) | `application_tracking`, kanban + list | e2e tracker status change | ✅ |
| R17 | Apply only on official portals; never collect portal credentials (Brief) | "Apply on official portal" external link; no credential fields | Code review; e2e checklist text | ✅ |
| R18 | Trust workflow: Collect → Check official sources → Verify → Publish → Monitor → Update/Retire (PDF p.13) | Ingestion pipeline, verification queue with evidence and diff, versioning, change alerts, expiry, archive/retire | `test_ingestion_notifications.py`; e2e review queue | ✅ |
| R19 | Respect robots.txt and terms; no auth/CAPTCHA bypass; manual upload; hashing and versioning; no auto-publish (Brief) | `ingestion/fetch.py`, `pipeline.py`, Upload tab | Ingestion tests (robots-blocked, duplicate hash, pending review) | ✅ |
| R20 | No fabricated data; synthetic data clearly labelled (Brief) | `is_demo`, "Demo …" names, example.org URLs, badges, `SC_DATA_MODE` | Vitest badge test; seed review | ✅ |
| R21 | Twelve pages, all controls working (Brief) | Landing, Auth, Onboarding/Profile, Dashboard, Explore, Scheme details, Compare, Assistant, Calendar, Tracker, Notifications/Settings, Institution, Admin | Browser sweep with no console errors or failed calls; 8 e2e tests | ✅ |
| R22 | Institution analytics (PDF p.12) | `/api/institution/analytics`, consent-based, groups smaller than 3 suppressed | e2e institution admin; API test | ✅ |
| R23 | Admin console (PDF p.16) | Schemes, Review, Sources, Upload, Monitoring, Rule tester, People | e2e admin; manual sweep of 13 tabs | ✅ |
| R24 | Security: RBAC, hashing, no hard-coded secrets, rate limiting, audit (Brief) | `core/security.py`, `middleware.py`, `audit_logs` | `test_api.py` RBAC; `test_rate_limit.py` | ✅ |
| R25 | Privacy: DPDP-aware, minimal data, private projects, consent for external LLM, export/delete (Brief) | Consents, export, delete, external-LLM gating | API tests; [SECURITY_PRIVACY.md](SECURITY_PRIVACY.md) (no compliance claim) | ◐ (legal review pending) |
| R26 | Stack: React/TS/Vite/Tailwind, FastAPI, PostgreSQL + pgvector, Celery/Redis, Recharts, FullCalendar (Brief) | As specified | Docker stack run | ✅ |
| R27 | Runs on a Windows laptop, no GPU (Brief) | Docker Compose; native SQLite mode; in-process scheduler | Linux container verified; **Windows not tested by the developer** | ◐ |
| R28 | DB deliverables: ERD, migrations, data dictionary, seed (Brief) | Alembic 0001 + SQL export, `DATA_DICTIONARY.md`, `06-erd`, idempotent seed | `alembic upgrade/check/downgrade` on PostgreSQL | ✅ |
| R29 | Ten diagrams (Brief) | [DIAGRAMS.md](DIAGRAMS.md) | Rendered to SVG | ✅ |
| R30 | Tests: unit, integration, e2e personas (Brief) | 65 pytest, 12 Vitest, 8 Playwright | All passing (see README) | ✅ |
| R31 | Evaluation of retrieval, eligibility, RAG, system; compare 5 retrieval approaches; only measured results (Brief) | `backend/evaluation/` | [EVALUATION.md](EVALUATION.md) | ✅ (with stated limits) |
| R32 | Documentation set (Brief) | README, Windows install, user/admin manuals, deployment, API, limitations, roadmap, this matrix, assumptions | — | ✅ |
| R33 | Rollout phases 1–5 (PDF p.14) | Phases 1–3 built; phase 4 (university pilot) ready to start; phase 5 (expansion) on the roadmap | — | ◐ |
