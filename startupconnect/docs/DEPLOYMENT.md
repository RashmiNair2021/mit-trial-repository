# Deployment guide

The supported deployment is the Docker Compose stack in `deploy/` (see diagram `08-deployment`). It runs on a
single VM, for example a university server with 4 vCPU and 8–16 GB RAM, with no GPU.

## Services

| Service | Image | Role |
|---|---|---|
| `db` | `pgvector/pgvector:pg16` | PostgreSQL 16 + pgvector (HNSW cosine index on chunk embeddings) |
| `redis` | `redis:7-alpine` | Celery broker/result backend |
| `backend` | `startupconnect-backend` | FastAPI (uvicorn). On start: waits for the DB, runs `alembic upgrade head`, optionally seeds |
| `worker` | same image, `worker` role | Celery worker: notification cycle, source collection, re-indexing |
| `beat` | same image, `beat` role | Celery beat: hourly notification cycle; periodic due-source collection |
| `frontend` | `startupconnect-frontend` | nginx serving the built SPA, proxying `/api/` to the backend, security headers + CSP |
| `ollama` | `ollama/ollama` (profile `llm`) | Optional local LLM and embeddings |

The documents volume (`/data/storage`) holds uploaded and fetched source documents, stored by SHA-256.
The database volume holds everything else.

## First deployment

1. `cp deploy/.env.example deploy/.env` and set every `CHANGE-ME`. **Never commit `.env`.**
2. Decide the data mode:
   - `SC_DATA_MODE=demo`: synthetic schemes and demo accounts with a **published password**. Use it only for
     demos on a private network.
   - `SC_DATA_MODE=production`: reference data only, no demo accounts, and demo records are hidden. Create the
     first administrator with the CLI. It asks for the password interactively and never takes it as an argument:
     ```bash
     docker compose exec backend python -m app.seed.create_user --email admin@your-university.example --name "Platform Admin" --role admin
     ```
     Run the same command with `--role reviewer` or `--role institution_admin` for other staff. Running it for an
     existing email changes that account's role.
3. Set `SC_PUBLIC_BASE_URL` and `SC_FRONTEND_ORIGIN` to the public HTTPS URL. These drive email links and CORS.
4. Configure SMTP (`SC_SMTP_*`) to send verification, reset and reminder emails. Without it, emails are recorded
   in **Admin → Monitoring → Outbox** only. Set `SC_REQUIRE_EMAIL_VERIFICATION=true` for the pilot.
5. `docker compose up -d --build` and check `GET /api/meta/health`.

## HTTPS

nginx in the frontend container listens on HTTP only. Put a TLS-terminating reverse proxy in front of it, such as
the university load balancer, Caddy or nginx with Let's Encrypt, and forward to `HTTP_PORT`. uvicorn runs with
`--proxy-headers` so client IPs reach the rate limiter. Add `Strict-Transport-Security` at the TLS proxy.

## Migrations

Schema changes are Alembic revisions in `backend/migrations/versions`. The `backend` container applies them at
start-up. Manual commands:

```bash
docker compose run --rm backend migrate
```
```bash
docker compose exec backend alembic current
```

For DBAs who prefer SQL, `backend/migrations/sql/0001_initial_schema.postgresql.sql` is the offline export of
revision 0001.

## Backups

```bash
docker compose exec db pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > startupconnect-$(date +%F).dump
```

Also back up the `documents` volume, because it holds the source evidence for verified schemes. Test restores
regularly.

## Scaling and operations notes

- The rate limiter is **in-memory per backend process** (`--workers 1`). Running several replicas multiplies the
  limits. Move it to Redis before scaling out (see Known limitations).
- The LLM is the slowest component. Keep `SC_LLM_TIMEOUT_SECONDS` modest; the assistant falls back to template
  answers on timeout.
- Logs go to stdout (`docker compose logs -f backend worker`). Admin → Monitoring shows ingestion logs, change
  alerts, expired schemes and the email outbox.
- Retention settings (`SC_RETENTION_*_DAYS`) document the intended retention periods. Automated purging is on the
  roadmap.

## Building behind a TLS-inspecting proxy

Pass the proxy CA as a BuildKit secret. It is mounted only for the install step and not stored in the image:

```bash
docker build --secret id=extra_ca,src=/path/to/ca.crt -t startupconnect-backend:latest backend
```
```bash
docker build --secret id=extra_ca,src=/path/to/ca.crt -t startupconnect-frontend:latest frontend
```
```bash
cd deploy && docker compose up -d --no-build
```

## Verified in this repository

The Compose stack was built and started; health returned `database: ok (postgresql)`, and migrations plus the seed
ran. nginx served the SPA with the CSP header, and the Playwright persona suite passed 8/8 against
`http://localhost:8080`. Ollama was **not** exercised in that run; see Known limitations.
