# Installing StartupConnect on a Windows laptop (no GPU needed)

Two options. **Option A (Docker)** is the closest to production and needs the fewest manual steps.
**Option B (native)** needs no Docker and runs on SQLite. Use it for development or on a low-RAM machine.

Minimum: Windows 10/11 64-bit, 8 GB RAM (16 GB if you also run the local LLM), 10 GB free disk.

---

## Option A — Docker Desktop

1. Install **Docker Desktop** for Windows (WSL 2 backend) and start it.
2. Install **Git for Windows**. In *PowerShell*:
   ```powershell
   git clone <your-repository-url>
   cd <repository>\startupconnect\deploy
   copy .env.example .env
   notepad .env
   ```
3. In `.env`, replace every `CHANGE-ME` value:
   - `POSTGRES_PASSWORD`: any long random string.
   - `SC_SECRET_KEY`: generate one with
     `python -c "import secrets; print(secrets.token_urlsafe(48))"`, or type 50+ random characters.
   - Without the local LLM, set `SC_LLM_PROVIDER=none` and `SC_EMBEDDING_PROVIDER=hash`.
4. Start the stack:
   ```powershell
   docker compose up -d --build
   ```
   The first build downloads the base images and packages (several minutes). The backend container waits for
   PostgreSQL, runs the Alembic migrations and seeds the reference/demo data.
5. Open **http://localhost:8080**. Check health at http://localhost:8080/api/meta/health.

**Optional local AI (CPU):**
```powershell
docker compose --profile llm up -d
```
```powershell
docker compose exec ollama ollama pull qwen2.5:3b
```
```powershell
docker compose exec ollama ollama pull nomic-embed-text
```
Set `SC_LLM_PROVIDER=ollama` and `SC_EMBEDDING_PROVIDER=ollama` in `.env`, then run `docker compose up -d`.
Sign in as admin and run **Admin → Overview → Rebuild search index**. On a laptop CPU expect answers in roughly 10–60 s.
Search and eligibility do not wait for the LLM.

**Behind a corporate/university TLS-inspecting proxy** the image build may fail with "certificate verify
failed". Build with the proxy's CA certificate as a build secret; it is not stored in the image:
```powershell
docker build --secret id=extra_ca,src=C:\path\to\proxy-ca.crt -t startupconnect-backend:latest ..\backend
```
```powershell
docker build --secret id=extra_ca,src=C:\path\to\proxy-ca.crt -t startupconnect-frontend:latest ..\frontend
```
```powershell
docker compose up -d --no-build
```

Stop with `docker compose down`. Data stays in Docker volumes; `docker compose down -v` deletes it.

---

## Option B — native (Python + Node, SQLite)

1. Install **Python 3.12** (tick *Add python.exe to PATH*) and **Node.js 20 LTS**.
2. Backend, in PowerShell:
   ```powershell
   cd <repository>\startupconnect\backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m app.seed.seed
   ```
   If PowerShell blocks the activation script, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
3. Create `backend\.env` (optional; these are the defaults that matter on a laptop):
   ```
   SC_LLM_PROVIDER=none
   SC_EMBEDDING_PROVIDER=hash
   SC_ENABLE_INPROCESS_SCHEDULER=true
   ```
   The in-process scheduler sends deadline reminders without Redis/Celery. Celery does not officially support
   Windows, so use this setting there.
4. Start the API:
   ```powershell
   uvicorn app.main:app --port 8000
   ```
5. Frontend, in a second PowerShell window:
   ```powershell
   cd <repository>\startupconnect\frontend
   npm ci
   npm run dev
   ```
   Open **http://localhost:5173**.

**Optional: Ollama for Windows.** Install it from ollama.com and run `ollama pull qwen2.5:3b` and
`ollama pull nomic-embed-text`. Then set `SC_LLM_PROVIDER=ollama` and `SC_EMBEDDING_PROVIDER=ollama` and restart
uvicorn. Finally run **Admin → Overview → Rebuild search index**.

**Optional: PostgreSQL instead of SQLite.** Install PostgreSQL 16 with the pgvector extension, create a database,
and set `SC_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/startupconnect`. Then run
`alembic upgrade head` before seeding.

## Running the tests on Windows

```powershell
cd backend; pytest -q
```
```powershell
cd frontend; npm test
```
```powershell
cd frontend; npx playwright install chromium; npx playwright test --trace off
```
The Playwright suite needs both servers running with the demo seed loaded.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Port 8080/5173/8000 already in use | Change `HTTP_PORT` in `.env`, or use `npm run dev -- --port 5174` / `uvicorn ... --port 8001` (then set `VITE_API_PROXY`) |
| Assistant says "LLM offline" | Expected when `SC_LLM_PROVIDER=none`; answers come from verified records with citations |
| Search results feel keyword-like | Hash embeddings are active; enable Ollama embeddings and re-index |
| `RuntimeError: SC_SECRET_KEY must be set` | `SC_ENVIRONMENT=production` refuses the default key; set a strong `SC_SECRET_KEY` |
| Too many requests (429) | The rate limiter allows 300 requests/min per session and 15 auth attempts/min per IP; wait one minute |
