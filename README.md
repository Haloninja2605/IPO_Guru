# IPO Guru

Interactive pre-IPO financial analysis, AI-assisted review, and reporting platform.
The application is being delivered in six milestones; this repository currently
implements Milestone 3 (asynchronous RHP ingestion, structured AI extraction,
deterministic analysis, guardrails, and audit exports).

## Architecture

- `backend/`: Flask API, SQLAlchemy models, JWT authentication, PDF parsing, and
  Celery tasks, a validated five-skill IPO analysis pipeline, and audit exports.
- `frontend/`: Vue 3 SPA with Vue Router, Pinia, Axios, Bootstrap, and RHP upload
  progress/history.
- `docker-compose.yml`: local PostgreSQL and Redis services.

## Prerequisites

- Python 3.12+
- Node.js 22.12+ and npm
- Docker Desktop (or separately managed PostgreSQL and Redis)

## Start local services

From the repository root, run the launcher in PowerShell:

```powershell
.\start.ps1
```

The launcher starts PostgreSQL and Redis with Docker Compose, prepares the
backend environment and database, opens separate Celery worker, Flask, and Vite
terminal windows, and launches the browser at `http://127.0.0.1:5173`. It requires
Python 3.12+, Node.js 22.12+, npm, and Docker Desktop. On first run it copies
`backend/.env.example` to `backend/.env`; replace the placeholder secrets before
using any non-local environment.

## Run the API

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app run.py init-db
flask --app run.py run --debug
```

The API listens on `http://localhost:5000`; `GET /api/health` is available for
readiness checks. Authentication endpoints are under `/api/auth`.

## Run the frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

The SPA runs on `http://localhost:5173`. Vite proxies `/api` requests to Flask.
The protected dashboard supports RHP uploads, asynchronous progress, and
per-user analysis history, structured verdicts, and audit downloads.

## Milestone 3 analysis

Set `GEMINI_API_KEY` in `backend/.env` to enable structured RHP extraction and
the RHP-derived company/risk profile. The worker sends extracted prospectus
excerpts and offer metadata to the Google Gemini API; do not include private
documents that you are not authorized to share with that provider. The risk
profile does not perform live sanctions screening. Finance calculations are
deterministic Python; the verdict labels are rubric outputs, not investment
advice or a prediction of listing performance. Verify figures and regulatory
interpretations against the source prospectus and current rules.

Completed runs save a structured report in the analysis record and a plain-text
audit file under `backend/exports/` by default. `GET /api/rhp/<analysis_id>/audit`
returns the caller-owned audit file after authentication.

## Authentication API

- `POST /api/auth/register` — create an account with full name, email,
  investor horizon, password, and required terms acceptance.
- `POST /api/auth/login` — return access and refresh JWTs.
- `POST /api/auth/refresh` — exchange a refresh JWT for a new access JWT.
- `POST /api/auth/logout` — revoke the current access JWT and, when provided,
  the matching refresh JWT in Redis.
- `GET /api/auth/me` — return the authenticated user's profile.

Send access tokens as `Authorization: Bearer <access-token>`. The frontend
stores its session tokens in browser local storage to persist across reloads.
Logout revokes both stored tokens. For production, serve the SPA over HTTPS and
consider moving refresh tokens to secure, HttpOnly cookies.

## RHP ingestion API

- `POST /api/rhp/upload` — upload a PDF (up to 60 MB) with optional company,
  segment, price-band, and lot-size fields; returns `202` with analysis and task
  IDs.
- `GET /api/tasks/<task_id>` — retrieve progress for a task owned by the caller.
- `GET /api/rhp/history` — list the caller's 50 most recent analyses.
- `GET /api/rhp/<analysis_id>` — retrieve the caller's parsed RHP details.
- `GET /api/rhp/<analysis_id>/audit` — download the caller's generated `.txt`
  audit report.

Celery uses Redis database 1 as its broker and database 2 for task results.
`REDIS_URL` continues to use database 0 for JWT revocation. The local launcher
starts a Celery worker with the Windows-compatible `solo` pool. Milestone 3
uses the configured Gemini model for two structured extraction/profile skills
and deterministic Python for calculations, guardrails, verdicts, and audit
generation.

## Tests

```powershell
cd backend
python -m pip install -r requirements.txt
python -m pytest
```

Tests use an in-memory SQLite database, mocked Redis, and an in-memory Celery
broker; they do not need Docker services.
