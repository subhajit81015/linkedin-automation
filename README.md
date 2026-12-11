# LinkedIn Scheduled Publishing Backend

A reliable Python backend that connects a user's LinkedIn member account via OAuth 2.0, schedules text-only posts in PostgreSQL, and publishes them through LinkedIn's official Posts API (`POST /rest/posts`).

> **Status:** Task 1/12 (Repository reconnaissance and minimal FastAPI skeleton). Additional endpoints, PostgreSQL/Alembic persistence, worker, Docker Compose, and full documentation are added incrementally across Tasks 2–12.

## Current Scope (Task 1)
- Python 3.12+ (`3.13` pinned in `.python-version`) managed with `uv` (`pyproject.toml` + `uv.lock`).
- Minimal FastAPI skeleton with `GET /api/v1/health/live`.
- Typed configuration (`Settings`) with strict production validation (`APP_ENV=production`).
- Environment template (`.env.example`) and `.gitignore` (never commit `.env` or secrets).

## Prerequisites
- Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (`C:\Users\subha\.local\bin\uv.exe` on Windows if not yet on `PATH`)
- `curl.exe` (`C:\WINDOWS\system32\curl.exe` on Windows — note that bare `curl` in PowerShell is an alias for `Invoke-WebRequest`, so use `curl.exe`)
- Docker (used starting in Task 2 for PostgreSQL and Task 11 for full Compose)

## Local Setup & Startup (`uv`)
1. Sync dependencies and create/update `.venv`:
   ```powershell
   uv sync
   ```
   *(If `uv` is not on your current shell `PATH`, restart your terminal or run `& "$env:USERPROFILE\.local\bin\uv.exe" sync`.)*
2. Copy `.env.example` to `.env` and fill in local values as needed (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
3. Start the FastAPI development server:
   ```powershell
   uv run uvicorn linkedin_scheduler.main:app --host 127.0.0.1 --port 8000
   ```
   Full URLs once running:
   - Liveness endpoint: `http://127.0.0.1:8000/api/v1/health/live` (or `http://localhost:8000/api/v1/health/live`)
   - Swagger UI docs: `http://127.0.0.1:8000/api/v1/docs`
   - OpenAPI schema: `http://127.0.0.1:8000/api/v1/openapi.json`
4. Verify liveness using `curl.exe` (`C:\WINDOWS\system32\curl.exe`):
   ```powershell
   C:\WINDOWS\system32\curl.exe -i -H "Accept: application/json" http://127.0.0.1:8000/api/v1/health/live
   ```

## Running Tests
```powershell
uv run pytest -q
```

## Task Documentation & Evidence
- Task diagrams and notes: `docs/tasks/`
- Test matrix and run evidence workbook: `docs/evidence/linkedin_scheduler_test_workbook.xlsx`
