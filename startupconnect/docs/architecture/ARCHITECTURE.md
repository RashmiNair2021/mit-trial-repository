# Architecture

See diagram 1 ([architecture](../diagrams/01-architecture.mmd)) and diagram 8 ([deployment](../diagrams/08-deployment.mmd)).

## Principles

1. **Verified data only.** Users see only published scheme versions that a human approved. Synthetic data is
   flagged everywhere it appears.
2. **Deterministic core, optional AI.** Search, eligibility, ranking, reminders and the assistant's fallback all work
   with no LLM. The LLM only phrases answers, and its output is grounding-checked.
3. **Runs on a laptop.** CPU only. SQLite plus the in-process scheduler for development; PostgreSQL + pgvector,
   Redis and Celery in Docker.
4. **Modular monolith.** One FastAPI process with clear service boundaries, so a module can be split out later if
   needed.

## Backend modules (`backend/app`)

| Module | Responsibility |
|---|---|
| `api/` | HTTP layer: auth, profile, opportunities, activity, assistant, institution, admin, meta. Pydantic schemas in `schemas/` |
| `core/` | Configuration (env `SC_*`), database/session, security (bcrypt, JWT, RBAC permissions), middleware (rate limit, security headers, timing), controlled vocabularies (sectors, stages/TRL, states, funding types, documents) |
| `models/` | 39 SQLAlchemy tables (see the [data dictionary](../database/DATA_DICTIONARY.md)) |
| `services/retrieval/` | Chunking and indexing (`indexer`); query understanding (`query`, which extracts sector, stage, state, funding and applicant type from natural language); BM25 + pgvector search fused with RRF (`hybrid`); `rerank` (lexical by default, optional cross-encoder) |
| `services/eligibility/` | Rule engine: JSON expression trees, three-valued (Kleene) logic, per-criterion explanations, follow-up questions, missing documents |
| `services/recommendation/` | Seven-factor weighted ranking (35/20/15/10/10/5/5, admin-tunable) with explanations |
| `services/llm/` | Provider abstraction (Ollama or none), embedders (Ollama `nomic-embed-text` or the deterministic hash fallback), prompts, injection guard and grounding check |
| `services/assistant.py` | Conversational RAG: intent → retrieval → relevance gate → LLM or template answer → citations, follow-ups, disclaimer |
| `services/ingestion/` | Polite fetch (robots.txt, user agent, delay, CAPTCHA detection), parsing (PDF/HTML/text), field extraction with evidence, deduplication by SHA-256 and name/URL, verification requests |
| `services/notifications/` | Reminder scheduling (30/15/7/3/1 days), notification cycle, email outbox/SMTP |
| `services/schemes.py`, `calendar.py`, `audit.py` | Versioning and publishing, ICS generation, audit log |
| `workers/` | Celery app and beat schedule (notification cycle, due sources, re-index) |
| `seed/` | Reference data, synthetic demo data, `create_user` CLI |

## Request flow examples

- **Search** (`GET /api/schemes?q=…`):
  1. Parse the query into structured filters.
  2. Run BM25 over chunk text and cosine similarity over pgvector (HNSW index), restricted to the active embedding
     model.
  3. Fuse the two result lists with RRF (k=60).
  4. Rerank the top candidates.
  5. Group by scheme and apply filters.
  6. Evaluate eligibility for the signed-in user.
  7. In `full` mode, blend relevance with eligibility and deadline.
- **Eligibility** (`GET /api/schemes/{id}/eligibility`):
  1. Build facts from the user's profile and active project.
  2. Evaluate each rule: true, false or unknown.
  3. Combine the rules into the indicator:
     - any mandatory eligibility rule false, or any exclusion rule true → **Not Eligible**;
     - otherwise any unknown → **More Information Needed**;
     - otherwise → **Potentially Eligible**.
  4. Return explanations, follow-up questions, missing documents and the disclaimer.
- **Assistant**: see diagram 10. With the LLM down, the parse/retrieve/eligibility steps are unchanged and a
  template composes the answer from verified fields.

## Front end (`frontend/src`)

React 18 + TypeScript + Vite, Tailwind with shadcn-style primitives (`components/ui.tsx`), domain components
(`components/domain.tsx`: scheme cards, eligibility badges, disclaimer, journey), Recharts (`components/charts.tsx`)
and FullCalendar.
- Auth state lives in `lib/auth.tsx`, with the bearer token kept in sessionStorage.
- `lib/api.ts` is a typed fetch wrapper.
- Pages are in `pages/`, with the admin console split into `pages/admin/*`.
- In development, Vite proxies `/api` to the backend; in Docker, nginx does.

## Data stores

- **PostgreSQL 16 + pgvector** holds all relational data and the `document_chunks.embedding vector(768)` column,
  with an HNSW cosine index.
- **Filesystem volume** holds source documents, addressed by SHA-256.
- **Redis** is the Celery broker only; no user data is kept there.
- SQLite is supported for development and tests. Vectors are stored as JSON there and similarity is computed in
  Python.
