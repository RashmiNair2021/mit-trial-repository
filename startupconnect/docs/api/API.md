# API reference

- **Machine-readable spec:** [`openapi.json`](openapi.json) (OpenAPI 3.1), exported from the FastAPI app.
  A running backend also serves it at `/openapi.json`, with interactive docs at `/docs` and `/redoc`.
- Regenerate it from `backend/`:
  `SC_ENVIRONMENT=test python -c "import json; from app.main import app; json.dump(app.openapi(), open('../docs/api/openapi.json','w'), indent=1)"`.

## Conventions

- Base path `/api`, with JSON in and out. Errors use the form `{"detail": "..."}`.
- **Authentication:** `POST /api/auth/login` returns `{access_token, token_type: "bearer", user}`. Send
  `Authorization: Bearer <token>` on later requests. Tokens expire after `SC_ACCESS_TOKEN_MINUTES` (120 by default).
- **Authorisation:** role-based permissions. Admin endpoints check one permission each (e.g. `schemes.manage`,
  `schemes.verify`, `ingestion.run`, `users.manage`, `analytics.institution`) and answer **403** without it.
- **Rate limits:** 300 requests/min per signed-in session (or per IP when anonymous), a 1,200/min ceiling per IP,
  and 15/min per IP for the auth POST endpoints. Over the limit you get **429** with a `Retry-After` header.
- **Eligibility results** always include the disclaimer text. `match_score` (0–100) is a profile-fit score, **not**
  a probability of approval.

## Endpoints (91 operations)

### Auth (`/api/auth`)
| Method | Path | Purpose |
|---|---|---|
| POST | `/register` | Create account (privacy consent required, optional institution-analytics consent) |
| POST | `/login` | Obtain bearer token |
| GET | `/me` | Current user, role, permissions, consents |
| POST | `/verify-email`, `/resend-verification` | Email verification |
| POST | `/forgot-password`, `/reset-password` | Password reset (same response whether or not the email exists) |
| POST | `/change-password` | Change password (requires the current password) |

### Profile and projects
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/onboarding` | Five-question onboarding; creates profile and first project |
| GET / PUT | `/api/profile` | Read / update profile |
| POST | `/api/profile/facts` | Answer eligibility follow-up questions (progressive profiling) |
| GET / POST | `/api/projects` | List / create projects |
| GET / PUT / DELETE | `/api/projects/{pid}` | Project CRUD |
| POST | `/api/projects/{pid}/activate` | Set the active project |

### Opportunities
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/schemes` | Explore / search. `q` (natural language), filters `sector`, `stage`, `state`, `scope`, `applicant_type`, `funding_type`, `support_type`, `category`, `min_amount`/`max_amount`, `status`, `eligibility_status`, `deadline_before`/`deadline_after`, `include_closed`, `sort`, `mode` (`keyword`, `vector`, `hybrid`, `hybrid_rerank`, `full`), paging. Returns the parsed query and results with eligibility for the signed-in user |
| GET | `/api/schemes/{sid}` | Full verified record, organisation, documents, official URL |
| GET | `/api/schemes/{sid}/eligibility` | Per-criterion evaluation, indicator, follow-up questions, disclaimer |
| GET | `/api/schemes/{sid}/checklist` | Required documents vs. documents available in the active project |
| GET | `/api/schemes/{sid}/versions` | Verified version history |
| GET | `/api/schemes/{sid}/ics` | Deadline as an iCalendar file |
| POST | `/api/compare` | Side-by-side comparison of 2–4 schemes (`{scheme_ids: [...], project_id?}`) |
| GET | `/api/recommendations` | Ranked recommendations with score breakdown and reasons |
| GET | `/api/dashboard` | Dashboard bundle (recommendations, deadlines, saved, notifications, journey) |

### Activity
| Method | Path | Purpose |
|---|---|---|
| GET / POST / DELETE | `/api/saved`, `/api/saved/{scheme_id}` | Saved opportunities |
| GET / POST / DELETE | `/api/reminders`, `/api/reminders/{rid}` | Reminders |
| GET / POST / PATCH / DELETE | `/api/applications`, `/api/applications/{tid}` | Application tracker |
| GET | `/api/calendar/events`, `/api/calendar/export.ics` | Calendar feed / export |
| GET | `/api/notifications` · POST `/{nid}/read` · POST `/read-all` | Notifications |
| GET / PUT | `/api/notification-preferences` | Channels and reminder offsets |
| PUT | `/api/privacy/consent` | External-LLM and institution-analytics consent |
| GET | `/api/privacy/export` | Export of all personal data |
| POST | `/api/privacy/delete-account` | Delete account (password required) |
| POST | `/api/feedback` | Feedback on results and answers |

### Assistant (`/api/assistant`)
| Method | Path | Purpose |
|---|---|---|
| GET | `/status` | LLM availability and mode |
| GET / POST | `/sessions` | List / create conversations |
| GET / DELETE | `/sessions/{sid}` | Read / delete a conversation |
| POST | `/sessions/{sid}/messages` | Ask. Returns the assistant message `{id, role, content, citations[], meta}`. `meta` holds `mode` (`llm` or `template`), `follow_up_questions`, `recommended`, `verified_facts`, `query_coverage`, `disclaimer`, `demo_data_used` and `latency_ms`. Citation markers in `content` look like `[S1]` |

### Institution
| GET | `/api/institution/analytics` | Aggregated, consent-based analytics for the admin's institution, with small cells (fewer than 3) suppressed |
|---|---|---|

### Admin (`/api/admin`)
| Area | Endpoints |
|---|---|
| Schemes | `GET/POST /schemes`, `GET/PUT /schemes/{sid}`, `POST /schemes/{sid}/submit`, `POST /schemes/{sid}/{archive or retire or restore or reverify}` |
| Verification | `GET /verification`, `GET /verification/{vid}`, `POST /verification/{vid}/approve`, `/request-changes`, `/reject` |
| Sources | `GET/POST /sources`, `PUT /sources/{sid}`, `POST /sources/{sid}/check-robots`, `POST /sources/{sid}/run` |
| Documents | `POST /documents/upload` (PDF/HTML/TXT/MD/JSON, ≤ `SC_MAX_UPLOAD_MB`) |
| Organisations | `GET/POST /organisations`, `PUT /organisations/{oid}` |
| Monitoring | `GET /changes`, `/expired`, `/ingestion-logs`, `/outbox` |
| Jobs | `POST /jobs/{run-cycle or reindex or run-due-sources}` |
| Rules | `POST /rules/test` |
| People | `GET /users`, `PATCH /users/{uid}`, `GET /audit` |
| Settings | `GET/PUT /settings/weights`, `GET /analytics` |

### Meta
`GET /api/meta/health` (DB, LLM and embedding status) · `GET /api/meta/stats` · `GET /api/meta/vocab` (sectors,
stages, states, funding types, documents).
