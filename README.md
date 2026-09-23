# Ocean Sentinel

AI-fused maritime anomaly detection: **rogue wave detection**, **geomagnetic anomaly detection**, and **maritime communication anomaly detection**, fused into a single risk index, with computer vision applied to ocean/sea-state conditions as a fourth signal.

This is **Sprint 1: the production-quality foundation**. No AI models or business logic are implemented yet — that begins in Sprint 2 per the roadmap in the SDD.

> Full architecture, data flow, model justification, and roadmap:  
> [`docs/OceanSentinel_SDD.md`](docs/OceanSentinel_SDD.md) — treat it as the single source of truth for design decisions.

## Repository

**GitHub:** (https://github.com/nattyix/Ocean-FYP)

---

## Architecture Summary

Four independent, separately-testable detection engines behind a FastAPI backend, fused into one risk index, surfaced through a React dashboard:

```text
React (Vite) dashboard  →  FastAPI REST API  →  Rogue Wave / Geomagnetic /
                                               Communication / Sea-State CV engines
                                            →  Fusion & Risk Index Engine
                                            →  PostgreSQL
```

Every pillar is honest about what's real vs. simulated (see SDD §0 and §12) — real NOAA buoy and geomagnetic data with physics-based ground truth for two pillars, explicitly simulated data for the communication pillar (no public dataset exists), and real imagery with synthetic augmentation for rare extreme sea states.

## Folder Structure

```text
ocean-sentinel/
├── frontend/           React 19 + TypeScript + Vite dashboard ("The Watch")
├── backend/            FastAPI REST API
├── shared/             Cross-service contracts (OpenAPI schema, shared constants) — Sprint 2+
├── docs/               Software Design Document (source of truth)
├── infrastructure/     Docker/nginx config shared across services
├── datasets/           Real + simulated data per pillar (gitignored, see datasets/README.md)
├── models/             Trained model artifacts (gitignored, see models/README.md)
├── tests/              Cross-service integration tests — added once end-to-end behavior exists
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## Tech Stack

**Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, React Router, Framer Motion, Zustand (UI state), TanStack Query (server state), React Three Fiber (installed, unused until a 3D scene is designed).

**Backend:** FastAPI, SQLAlchemy 2.0, PostgreSQL, Alembic, Pydantic v2, Redis (configuration only in Sprint 1 — no live caching yet).

**Infrastructure:** Docker, Docker Compose, GitHub Actions, pre-commit, Ruff + Black + mypy (Python), ESLint + Prettier (TypeScript).

## Installation

Prerequisites: Node.js 22+, Python 3.12+, Docker & Docker Compose.

```bash
git clone https://github.com/nattyix/Ocean-FYP.git ocean-sentinel
cd ocean-sentinel

# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
cd ..

# Frontend
cd frontend
npm install
cp .env.example .env
cd ..

# Root
cp .env.example .env
```

## Running Locally

### Option A — Docker Compose

Recommended because it matches CI/deployment:

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend health: http://localhost:8000/api/v1/health
- API docs (Swagger): http://localhost:8000/api/v1/docs
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

### Option B — Run Services Directly

Faster for local iteration:

```bash
# Terminal 1 — backend
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload

# Terminal 2 — frontend
cd frontend
npm run dev
```

The backend's health endpoint works even without a running Postgres instance — the database engine connects lazily on first query, not at startup (see `backend/app/db/session.py`).

## Development Workflow

1. Create a branch off `main`.
2. Install `pre-commit`:
   ```bash
   pip install pre-commit
   pre-commit install
   ```
   Formatting and lint checks will then run automatically on commit.
3. Make changes and run the relevant checks locally before pushing.
4. Open a PR — GitHub Actions runs backend lint/type-check/test, frontend lint/type-check/build, and a Docker image build on every push and PR to `main`.
5. Architecture changes go through the SDD (`docs/OceanSentinel_SDD.md`) first, not directly into code — keep the design document and implementation in sync.

## Coding Standards

### Backend (Python)

- `ruff check app tests` — linting
- `black app tests` — formatting
- `mypy app` — strict type checking (`app/` runs under `strict = true`)
- `pytest` — tests, colocated in `backend/tests/`
- Business logic lives in `app/services/`, not in route handlers (`app/api/`) — routers stay thin.
- Raise typed exceptions from `app/core/exceptions.py` rather than `HTTPException` directly, so status-code decisions stay in one place.

### Frontend (TypeScript)

- `npm run lint` — ESLint (flat config, zero warnings allowed)
- `npm run format:check` / `npm run format` — Prettier
- `npm run typecheck` — strict TypeScript, no implicit `any`
- `npm run build` — production build (also type-checks via `tsc -b`)
- Server state (API data) lives in TanStack Query; UI-only state (sidebar collapse, selection) lives in the Zustand store — don't duplicate one system's job in the other.
- Shared UI primitives (`Card`, `MetricCard`, `Alert`, `Loading`) live in `src/components/ui/` and should be composed, not re-implemented per page.

### General

- No placeholder files beyond what's documented in each folder's `README.md`.
- Real vs. simulated data must stay explicitly labeled at the schema level (see `is_simulated` / `is_augmented` columns in the SDD's database schema, §9) — never silently blended.
