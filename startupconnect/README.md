# StartupConnect — Your Gateway to Startup Opportunities

*From Ideas to Opportunities.* StartupConnect helps students, faculty researchers and startup founders find
government schemes, grants, incubation, accelerator, loan/equity and export-promotion support. It checks their
**preliminary** eligibility, tracks deadlines and prepares applications. Applications themselves are always
submitted on the funding authority's **official portal**.

> **StartupConnect provides preliminary eligibility guidance. The respective funding authority makes the final eligibility and funding decision.**

> **Demonstration data.** The repository ships with **synthetic** schemes (names start with "Demo", organisations
> are marked "(synthetic)", links point to `example.org`). They are invented for testing and are **not real funding
> opportunities**. Real schemes enter only through the ingestion → human verification workflow (see the
> [admin manual](docs/manuals/ADMIN_MANUAL.md)).

## What it does

| Philosophy step | Features |
|---|---|
| **Discover** | Natural-language and filtered search (hybrid BM25 + vector retrieval), Explore page, AI assistant with citations, comparison of up to 4 opportunities |
| **Qualify** | Deterministic rule engine with three indicators (Potentially Eligible / More Information Needed / Not Eligible), the reason for each criterion, follow-up questions, a document checklist |
| **Apply** | Application tracker (kanban + list), deadline calendar with `.ics` export, reminders 30/15/7/3/1 days before, links to official portals |
| **Grow** | Lifecycle-stage (TRL-mapped) recommendations, multiple projects per account, institution analytics (aggregated, consent-based) |

Twelve user-facing pages plus authentication and a full admin console (scheme editor, verification queue with
diff/evidence, source registry with robots.txt checks, manual upload, change/expiry monitoring, rule tester,
users/roles, audit log, ranking weights).

## Architecture in one paragraph

React 18 + TypeScript + Vite + Tailwind (shadcn-style components), Recharts and FullCalendar on the front end.
FastAPI is a modular monolith on the back end, using SQLAlchemy 2 and Alembic over **PostgreSQL 16 + pgvector**
(SQLite works for development and tests). Celery + Redis run schedules, with an in-process scheduler as a laptop
fallback. **Ollama** (`qwen2.5:3b`, `nomic-embed-text`) sits behind a provider abstraction. Everything except
free-text generation works with the LLM switched off: search, eligibility, ranking, reminders, and the assistant
falling back to answers built from templates over verified records. Diagrams are in [docs/DIAGRAMS.md](docs/DIAGRAMS.md).

## Quick start (Docker — recommended, also on Windows)

```bash
cd deploy
cp .env.example .env        # edit every CHANGE-ME value
docker compose up -d --build
```

Open http://localhost:8080. With `SC_DATA_MODE=demo` the seed creates demo accounts (password
`Demo@StartupConnect1`, printed by the seed; **change or disable for any real deployment**):

| Account | Role |
|---|---|
| `ananya.demo@startupconnect.example` | user (student persona) |
| `meera.demo@startupconnect.example` | user (faculty persona) |
| `arjun.demo@startupconnect.example` | user (founder persona) |
| `admin@startupconnect.example` | admin |
| `reviewer@startupconnect.example` | reviewer |
| `incubation@startupconnect.example` | institution admin |

Optional local LLM (CPU only, ~3 GB RAM for the 3B model):

```bash
docker compose --profile llm up -d
```

```bash
docker compose exec ollama ollama pull qwen2.5:3b
```

```bash
docker compose exec ollama ollama pull nomic-embed-text
```

Then run **Admin → Overview → Rebuild search index** so stored vectors use the new embedding model.

Step-by-step Windows instructions, including running without Docker: [docs/INSTALL_WINDOWS.md](docs/INSTALL_WINDOWS.md).

## Development (without Docker)

```bash
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed.seed                            # SQLite by default; idempotent
SC_LLM_PROVIDER=none SC_EMBEDDING_PROVIDER=hash uvicorn app.main:app --reload
```

```bash
cd frontend
npm ci
npm run dev                                        # http://localhost:5173 (proxies /api to :8000)
```

## Tests and evaluation

| Suite | Command | Last result in this repo |
|---|---|---|
| Backend (pytest, 65 tests) | `cd backend && pytest -q` | 65 passed on SQLite and on PostgreSQL 16 + pgvector |
| Frontend unit (Vitest, 12 tests) | `cd frontend && npm test` | 12 passed |
| End-to-end personas (Playwright, 8 tests) | `cd frontend && npx playwright test --trace off` (stack running) | 8 passed against Vite dev and the Docker stack |
| Evaluation (retrieval, eligibility, assistant, latency) | `cd backend && python -m evaluation.run_eval` | see [docs/EVALUATION.md](docs/EVALUATION.md) |

To run pytest against PostgreSQL, set `SC_TEST_DATABASE_URL` to an empty test database.

## Repository layout

```
backend/   FastAPI app (app/api, app/services/{retrieval,eligibility,recommendation,ingestion,llm,notifications}),
           Alembic migrations, seed data, tests, evaluation/
frontend/  React app (src/pages, src/components, src/lib), Vitest tests, Playwright e2e/
deploy/    docker-compose.yml and .env.example
docs/      manuals, API reference, database dictionary, diagrams, evaluation, traceability, limitations, roadmap
```

## Documentation

- [Windows installation](docs/INSTALL_WINDOWS.md) · [Deployment](docs/DEPLOYMENT.md)
- [User manual](docs/manuals/USER_MANUAL.md) · [Admin manual](docs/manuals/ADMIN_MANUAL.md)
- [Architecture](docs/architecture/ARCHITECTURE.md) · [Diagrams](docs/DIAGRAMS.md) · [API](docs/api/API.md) · [Data dictionary](docs/database/DATA_DICTIONARY.md)
- [Security & privacy](docs/SECURITY_PRIVACY.md) · [Evaluation](docs/EVALUATION.md)
- [Requirements traceability](docs/TRACEABILITY.md) · [Assumptions](docs/ASSUMPTIONS.md) · [Known limitations](docs/KNOWN_LIMITATIONS.md) · [Roadmap](docs/ROADMAP.md)

## Responsible use

- Eligibility indicators and match scores are **guidance, not a probability of approval**.
- The platform never asks for Aadhaar, PAN, bank details or government-portal passwords.
- Innovation descriptions are private by default; nothing is sent to an external LLM without explicit consent
  (the default configuration uses a local model only).
- The project was designed with India's Digital Personal Data Protection Act, 2023 in mind, but **no legal
  compliance is claimed**; a legal review is required before a production launch.
