# IPO Guru

Interactive pre-IPO financial analysis, AI-assisted review, and reporting platform.
The application is being delivered in six milestones; this repository currently
implements Milestone 6 (production hardening, automated tests, and containerized
deployment) on top of asynchronous RHP analysis, the interactive dashboard, and
Excel/Power BI reporting.

## Architecture

- `backend/`: Flask API, SQLAlchemy models, JWT authentication, PDF parsing,
  PDF sanitization, Celery tasks, the validated IPO analysis pipeline, and
  secured report exports.
- `frontend/`: Vue 3 SPA with Vue Router, Pinia, Axios, Bootstrap, and RHP upload
  progress/history, interactive analysis charts, and report-export controls.
- `docker-compose.yml`: PostgreSQL, Redis, Gunicorn API, Celery worker, and
  Nginx-served frontend.

## Prerequisites

- Python 3.12+
- Node.js 22.12+ and npm
- Docker Desktop (or separately managed PostgreSQL and Redis)

## Start local services

From the repository root, run the launcher in PowerShell:

```powershell
.\start.ps1
```

The launcher starts only PostgreSQL and Redis with Docker Compose, prepares the
backend environment and database, opens separate Celery worker, Flask, and Vite
terminal windows, and launches the browser at `http://127.0.0.1:5173`. It requires
Python 3.12+, Node.js 22.12+, npm, and Docker Desktop. On first run it copies
`backend/.env.example` to `backend/.env`; replace the placeholder secrets before
using any non-local environment.

## Production-style Docker deployment

The root Compose file also defines the complete five-service application. It
keeps PostgreSQL 17 and the existing `postgres_data` volume so a local database
created by earlier versions is not downgraded or discarded. The backend and
Celery worker share named upload/export volumes; only the frontend is published
on port 80. PostgreSQL and Redis remain bound to localhost for local development.

Create the ignored Docker environment file and replace every placeholder with
unique values before launching. Use URL-safe characters in the database and
Redis passwords because the Compose configuration embeds them in connection
URLs.

```powershell
Copy-Item .env.docker.example .env.docker
# Edit .env.docker: set strong database/Redis passwords and Flask/JWT secrets.
docker compose --env-file .env.docker up --build -d
docker compose ps
```

Open `http://localhost`. The backend initializes the schema after PostgreSQL
passes its health check; `/api/health` then checks both PostgreSQL and Redis.
View service output with `docker compose logs -f backend celery_worker`. Use
`docker compose down` to stop the stack without deleting persistent data; do not
add `-v` unless you intend to remove the database and uploaded/exported files.
The Docker environment file is ignored by Git. Keep the Power BI dataset/report
IDs blank until those resources are created.

For local development, `.\start.ps1` starts only PostgreSQL and Redis before
launching Flask, Celery, and Vite separately. Redis is published to host port
6380 so it does not conflict with a locally installed Redis already using 6379;
the launcher applies that port to its backend/worker processes without changing
the user's secret-bearing `backend/.env`.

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

## Analysis pipeline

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

## Excel and Power BI exports

Completed analyses can be exported from the report view as a formula-driven
five-sheet Excel workbook or a ZIP kit containing six CSV tables, a Power Query
loader, a PBIP descriptor, and import notes. Report generation runs through
Celery. Export artifacts are scoped to the owning user and analysis.

The optional live Power BI publish/embed flow uses a Microsoft Entra service
principal. Configure `POWERBI_TENANT_ID`, `POWERBI_CLIENT_ID`,
`POWERBI_CLIENT_SECRET`, `POWERBI_WORKSPACE_ID`, `POWERBI_DATASET_ID`, and
`POWERBI_REPORT_ID` in the local `backend/.env`. The target dataset must have a
`Fact_Analysis` table matching the exported fields, and the service principal
must have the required workspace permissions. Without complete configuration,
the Power BI kit remains available as a local-import fallback. Never commit
service-principal credentials.

Reports API routes:

- `GET /api/reports/<analysis_id>` — list the caller-owned export artifacts.
- `POST /api/reports/<analysis_id>/excel` — queue an `.xlsx` workbook export.
- `POST /api/reports/<analysis_id>/powerbi-kit` — queue the CSV/Power Query ZIP.
- `POST /api/reports/<analysis_id>/txt` — regenerate the structured `.txt` audit.
- `GET /api/reports/tasks/<task_id>?analysis_id=<analysis_id>` — check export task
  status and receive its artifact download URL.
- `GET /api/reports/<analysis_id>/artifacts/<artifact_id>` — download an owned
  export artifact.
- `GET /api/reports/powerbi/status` and
  `POST /api/reports/<analysis_id>/powerbi-push` — check optional configuration,
  publish the analysis row, and receive a view-only embed token.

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

## Security and health checks

Registration, login, upload, and report-generation endpoints have stricter
Redis-backed rate limits; the default limit is 200 requests per hour. The health
endpoint is exempt so frequent container probes do not consume request quotas.
Uploads are checked for a real PDF structure, encryption, active actions, and a
configurable page ceiling before an analysis row is created or work is queued.
The API and Nginx set `X-Content-Type-Options`, `X-Frame-Options`,
`Referrer-Policy`, and `Permissions-Policy`. The health response reports
independent database and Redis checks.

## Tests

```powershell
cd backend
python -m pip install -r requirements.txt
python -m pytest
```

Tests use an in-memory SQLite database, mocked Redis, and an in-memory Celery
broker; they do not need Docker services.

Run the frontend unit tests and production build:

```powershell
cd frontend
npm ci
npm run test:unit
npm run build
```

The Playwright workflow test mocks external API responses and exercises account
registration, login, PDF upload, analysis review, and report exports. Install
Chromium once, then run it:

```powershell
npx playwright install chromium
npm run test:e2e
```
