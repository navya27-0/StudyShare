# StudyShare — Course-Organized Academic Study Resource Platform

[![CI Status](https://github.com/navya27-0/StudyShare/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/navya27-0/StudyShare/actions/workflows/ci.yml)
[![Backend Tests](https://img.shields.io/badge/Pytest-111%20Tests-blue?style=flat-square&logo=pytest&logoColor=white)](backend/tests/)
[![Frontend Unit](https://img.shields.io/badge/Vitest-16%20Tests-success?style=flat-square&logo=vitest&logoColor=white)](frontend/src/test/)
[![Browser E2E](https://img.shields.io/badge/Playwright-3%20E2E-2EAD33?style=flat-square&logo=playwright&logoColor=white)](frontend/e2e/)
[![Code Coverage](https://img.shields.io/badge/Coverage-87%25-brightgreen?style=flat-square)](backend/tests/)

StudyShare helps university students find the right lecture notes, past exam papers, and lab manuals for their exact syllabus (`Subject -> Unit -> Topic`) without digging through group chats and unindexed folders.

---

## Real Workflow Demo

*Recorded from the live React + FastAPI app: catalog browse -> search `"Dijkstra"` -> open PDF -> check `Faculty verified` status & `Version History`.*

![StudyShare Student Workflow Demo](docs/demo-workflow.gif)

### Why It Is Structured This Way

- **Syllabus Hierarchy (`Subject -> Unit -> Topic`)**: Materials are mapped to courses, units, and topics instead of flat tags or folders.
- **Duplicate Warning & Revision History**: Before uploading a duplicate note, the uploader surfaces similar files in the same course/unit so contributors can publish a new version (`v2`, `v3`) with a changelog rather than fragmenting links.
- **Faculty Verification & Moderation**: Admins verify syllabus-aligned resources, triage reports, soft-delete outdated or abusive files, and record moderation actions in an audit log.
- **SQL-Compiled Ranking ([`backend/app/core/ranking.py`](backend/app/core/ranking.py))**: Compiles Bayesian smoothing, logarithmic net votes, download-weighted engagement (with a passive view cap of 500), a verification bonus, and 30-day recency decay directly into the SQL `ORDER BY` query so a single 5-star vote does not outrank broadly reviewed material.

---

## Quick Start: Local Demo vs. Production Deployment

Local evaluation and production deployment use intentionally different database setups:

### Option A — Local Demo (SQLite + Seed Data)

Best for trying the app locally without Docker or PostgreSQL. Runs on SQLite with seeded courses, sample resources, and demo accounts:

```bash
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

$env:DATABASE_URL="sqlite+aiosqlite:///./studyshare.db"
python -m app.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Open [`http://localhost:5173`](http://localhost:5173).

#### Demo Accounts (Local & CI Only)

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Student Contributor** | `arvind.raman@student.univ.edu` | `StudyShare2024!` | Upload files, create units/topics, add versions |
| **Student Peer** | `sneha.rao@student.univ.edu` | `StudyShare2024!` | Search syllabus, vote, rate 1–5★, bookmark |
| **Faculty Moderator** | `prof.sharma@university.edu` | `StudyShare2024!` | Moderation dashboard, verify/remove resources, audit log |

> [!NOTE]
> Demo seeding is blocked when `ENVIRONMENT=production` unless `ALLOW_PRODUCTION_SEED=True` is explicitly set ([`backend/app/seed.py`](backend/app/seed.py)).

### Option B — CI & Production (PostgreSQL 16 + Alembic Migrations)

- **Local Demo**: Uses SQLite (`test_studyshare.db`) with `alembic upgrade head` and `python -m app.seed` for instant academic demo data.
- **GitHub Actions CI**: Runs `alembic upgrade head` and `python -m app.seed` against PostgreSQL 16 (`backend-ci` and `e2e-ci`) so migrations, live `pg_dump`/`psql` recovery, and browser flows execute against a real seeded database.
- **Production**: Uses PostgreSQL 16 with explicit schema migrations (`alembic upgrade head` via `render.yaml` `preDeployCommand`) and **never runs `app.seed`** (`ENVIRONMENT=production` blocks seeding unless `ALLOW_PRODUCTION_SEED=True`).

- **Docker Compose (Dev & Prod)**: [`infra/docker-compose.yml`](infra/docker-compose.yml) and [`infra/docker-compose.prod.yml`](infra/docker-compose.prod.yml)
- **Render Blueprint**: [`render.yaml`](render.yaml) (FastAPI web service with `preDeployCommand: "cd backend && alembic upgrade head"`, static React site, S3/R2 storage bindings, and containerized daily backup cron)
  - `render.yaml` defaults PostgreSQL to `plan: free` for low-cost portfolio previews (expires after 30 days on Render and omits managed host snapshots). Switch to `plan: starter` or higher for persistent production workloads.

*(Alembic migrations also support `render_as_batch=True` for SQLite in [`backend/alembic/env.py`](backend/alembic/env.py) and are tested against fresh SQLite in `test_alembic_migrations_fresh_sqlite`.)*

---

## First-Load Bundle Splitting & Lite Mode

Routes and heavy secondary views (`AdminDashboardView`, `UploadView`, `ResourceDetailView`, `ProfileView`, `BookmarksView`, `Login`, `Signup`, `AppShell`, `OnboardingModal`) are split with `React.lazy()` in [`frontend/src/App.tsx`](frontend/src/App.tsx) and [`frontend/src/components/layout/AppShell.tsx`](frontend/src/components/layout/AppShell.tsx).

- **Production JS Entry Chunk (`npm run build`)**: Reduced from `527.23 kB` (`138.11 kB` gzip) monolithic bundle to **`276.94 kB` (`87.76 kB` gzip)** entry + **`37.00 kB` (`9.19 kB` gzip)** for `BrowseView`, keeping `AdminDashboardView` (`23.84 kB`) and `UploadView` (`24.63 kB`) out of initial load.
- **Lite Mode (`data-low-bandwidth="true"`)**: When enabled in the header (`LITE`) or `localStorage`, [`frontend/index.html`](frontend/index.html) skips loading external Google Fonts, [`BrowseView.tsx`](frontend/src/pages/BrowseView.tsx) hides secondary banners/carousels and requests 10 items per page instead of 20, and concurrent `/api/resources/taxonomy` fetches are deduplicated in [`taxonomyApi.ts`](frontend/src/services/taxonomyApi.ts).

Measured on local Chrome DevTools **Fast 3G** throttling (1.6 Mbps down / 750 Kbps up / 150 ms RTT, cache disabled, production Vite preview + seeded local FastAPI):

| Mode | Transferred on Fresh Tab | Network Requests | External Font Requests | Time to Usable Catalog |
| :--- | :---: | :---: | :---: | :---: |
| **Standard Mode** | 184.0–212.6 KB | 30 | 4 | 3,066–3,709 ms |
| **Lite Mode** | **132.2 KB** | **26** | **0** | **2,844–3,514 ms** |

---

## Backup & File Recovery

A PostgreSQL `pg_dump` alone only backs up metadata (`resources.file_url`, accounts, ratings) and **does not include uploaded files**.

- **Local / Docker Volume Storage**: [`infra/backup.sh`](infra/backup.sh) creates both a compressed database dump (`*.sql.gz`) and a companion uploads tarball (`*_uploads.tar.gz`) from `UPLOADS_DIR` / the backend container's `/app/uploads`, uploading both to `S3_BACKUP_BUCKET` if configured. [`infra/restore.sh`](infra/restore.sh) restores the SQL dump (`psql -v ON_ERROR_STOP=1`) and extracts the companion `_uploads.tar.gz` so restored records remain downloadable via `/api/resources/{id}/file`.
- **S3 / Cloudflare R2 Storage**: Because `STORAGE_BACKEND=s3` stores binary objects outside Postgres, enable bucket versioning or cross-region replication on the object bucket alongside the daily database backup cron ([`infra/Dockerfile.backup`](infra/Dockerfile.backup)).

---

## Verification & Test Suites (130 Automated Tests)

| Suite | Location | Tests | Notes |
| :--- | :--- | :---: | :--- |
| **Admin & Ranking** | [`backend/tests/test_admin_and_ranking.py`](backend/tests/test_admin_and_ranking.py) | 8 | Role checks, moderation actions, conditional version verification + revision reset, ranking order, cleanup |
| **Auth & Taxonomy** | [`backend/tests/test_auth_taxonomy_and_users.py`](backend/tests/test_auth_taxonomy_and_users.py) | 16 | Signup/login, atomic refresh-token rotation, CSRF origin validation |
| **Interactions** | [`backend/tests/test_interactions.py`](backend/tests/test_interactions.py) | 6 | Upvotes/downvotes, 1–5★ ratings, bookmarks, reports |
| **Resources & Uploads** | [`backend/tests/test_resources.py`](backend/tests/test_resources.py) | 26 | Unit/semester search parsing, atomic download deduplication, `409 Conflict` revision concurrency, multi-format uploads |
| **Security & Contracts** | [`backend/tests/test_security_and_contracts.py`](backend/tests/test_security_and_contracts.py) | 26 | Magic bytes, zip-bomb/path-traversal limits, fail-closed rate limit/revocation |
| **Config Security** | [`backend/tests/test_config_security.py`](backend/tests/test_config_security.py) | 5 | Production startup validation for secrets, DB URL, debug, cookies |
| **S3 & Governed Access** | [`backend/tests/test_storage_s3.py`](backend/tests/test_storage_s3.py) | 10 | Boto3 upload/delete, presigning, remote URL sanitization |
| **Backup & Restore** | [`backend/tests/test_backup_restore_scripts.py`](backend/tests/test_backup_restore_scripts.py) | 13 | Script syntax, required manifest + checksums, `ON_ERROR_STOP=1`, SQLite Alembic upgrade, v1/v2 uploads recovery (2 live `pg_dump`/`psql` tests run on PostgreSQL CI) |
| **E2E API Smoke Flow** | [`backend/tests/test_live_smoke_flow.py`](backend/tests/test_live_smoke_flow.py) | 1 | Signup -> login -> refresh -> upload -> inline/attachment download -> admin moderation |
| **Frontend Unit (Vitest)** | [`frontend/src/test/`](frontend/src/test/) | 16 | `httpClient` (6), `DuplicateWarning` (3), `AuthContext` (2), `LiteMode` (2), `ResourceTypeSelector` (2), `StudentFlowGuide` (1) |
| **Browser E2E (Playwright)** | [`frontend/e2e/studyshare.spec.ts`](frontend/e2e/studyshare.spec.ts) | 3 | Real Chrome against live FastAPI + Vite preview: search/PDF/history, Lite Mode, and 3-role upload -> verify -> v2 -> peer review |

### Running Checks Locally

```bash
# Backend lint, format & tests (from backend/)
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
$env:DATABASE_URL="sqlite+aiosqlite:///./studyshare.db"
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m pytest tests/ -v --cov=app --cov-config=.coveragerc

# Frontend lint, unit tests & production build (from frontend/)
npm run lint
npm run test
npm run build

# Browser E2E (requires running backend on port 8000 with CORS allowing http://localhost:4179)
npm run test:e2e
```

---

## Architecture & Security Reference

### System Architecture

```mermaid
flowchart TD
    subgraph Client ["Client Layer (React 19 + Vite)"]
        SPA["Route-Split SPA (App.tsx)"]
        AppShell["AppShell & Syllabus Tree"]
        TokenStore["In-Memory + sessionStorage Access Token"]
        SPA --> AppShell
        SPA --> TokenStore
    end

    subgraph Gateway ["Gateway & Controls"]
        CORS["CORS, CSRF Origin Check & Security Headers"]
        RateLimiter["DB-Backed Login Limiter & Token Revocation"]
        CORS --> RateLimiter
    end

    subgraph Backend ["FastAPI Backend"]
        AuthRouter["/api/auth (bcrypt + PyJWT)"]
        ResourceRouter["/api/resources (Taxonomy, Search, Governed /file)"]
        UsersRouter["/api/users (Profiles, Bookmarks, Activity)"]
        AdminRouter["/api/admin (Moderation & Audit Log)"]
        RankingCompiler["SQL Ranking (_AgeInDays & Bayesian Avg)"]
        FileValidator["Storage Engine (Magic Bytes, Archive Limits, SHA-256)"]

        RateLimiter --> AuthRouter
        RateLimiter --> ResourceRouter
        RateLimiter --> UsersRouter
        RateLimiter --> AdminRouter
        ResourceRouter --> RankingCompiler
        ResourceRouter --> FileValidator
    end

    subgraph Data ["Persistence"]
        DB[("PostgreSQL 16 (Prod/CI) / SQLite (Local Demo)")]
        Storage[("Local Disk Volume or Private S3 / R2 Bucket")]
    end

    SPA -->|"Bearer Access Token"| CORS
    SPA -.->|"HttpOnly Refresh Cookie (SameSite=Lax/None)"| AuthRouter
    AuthRouter --> DB
    ResourceRouter --> DB
    UsersRouter --> DB
    AdminRouter --> DB
    FileValidator --> Storage
```

### Mathematical Ranking Model

Implemented in [`backend/app/core/ranking.py`](backend/app/core/ranking.py) and compiled directly into SQL for both PostgreSQL and SQLite:

$$\mathrm{RankingScore} = \left(2.0 \cdot R_{\mathrm{adj}} + V_{\mathrm{net}} + E + B_{\mathrm{auth}}\right) \times D_{\mathrm{recency}}$$

1. **Bayesian Adjusted Rating ($R_{\mathrm{adj}}$)**: Smooths star ratings toward prior $m = 3.5$ with weight $C = 3$:

$$R_{\mathrm{adj}} = \frac{n_{\mathrm{ratings}} \cdot \bar{r} + 3.0 \times 3.5}{n_{\mathrm{ratings}} + 3.0}$$

2. **Logarithmic Net Votes ($V_{\mathrm{net}}$)**: Signed log scaling of community upvotes minus downvotes:

$$V_{\mathrm{net}} = \mathrm{sign}(v) \cdot \ln(1 + |v|) \cdot 1.5$$

3. **Bounded Engagement ($E$)**: Downloads weighted at $1.5\times$ and passive views weighted at $0.15\times$ capped at $500$ views:

$$E = \ln\left(1 + 1.5 \cdot \mathrm{downloads} + 0.15 \cdot \min(\mathrm{views}, 500)\right)$$

4. **Syllabus Verification Bonus ($B_{\mathrm{auth}}$)**: $+2.0$ for faculty-verified materials (`is_verified = True`).
5. **Recency Decay ($D_{\mathrm{recency}}$)**: Power-law curve over a 30-day baseline:

$$D_{\mathrm{recency}} = \frac{1}{\left(1 + \frac{\mathrm{age\ days}}{30}\right)^{0.4}}$$

### Governed File Delivery & Access-Token Storage

- **Governed File Access**: All non-link document endpoints sanitize `file_url` to `/api/resources/{id}/file`. Downloads issue `Content-Disposition: attachment` (or `inline` for the detail viewer's `<iframe>`), check `is_deleted` before returning files or 1-hour S3 presigned URLs, and keep `S3_PUBLIC_DOMAIN` unset by default so deleted/moderated files cannot be fetched directly.
- **Token Storage**: Access tokens live in memory + tab-scoped `sessionStorage`; refresh tokens live strictly in `HttpOnly` cookies (`path="/api/auth"`) rotated on every `/api/auth/refresh` call with `jti` revocation checks.
