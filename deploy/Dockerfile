# syntax=docker/dockerfile:1
#
# Single-image production build: FastAPI backend + Alembic migrations + the
# React dashboard + the trained model artifacts.
#
#   docker build -f deploy/Dockerfile -t ocean-sentinel .
#
# The container serves BOTH the API and the dashboard on ONE port, so a single
# public HTTPS URL is enough (see render.yaml). Migrations are applied on
# start-up, so the database schema follows the image automatically.

# --- Stage 1: build the React dashboard -----------------------------------
FROM node:22-slim AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# An empty base URL makes the dashboard call /api/v1/... on its own origin,
# which is what a single-URL deployment needs.
ARG VITE_API_BASE_URL=
ARG VITE_APP_ENV=production
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL} \
    VITE_APP_ENV=${VITE_APP_ENV}
RUN npm run build

# --- Stage 2: runtime ------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

# System deps: compilers for wheels, libpq for psycopg, libGL/glib for the
# opencv-python wheel the project pins, curl for the container healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential libpq-dev curl libgl1 libglib2.0-0 libsm6 libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
# CPU-only PyTorch first. The torch==2.13.0/torchvision==0.28.0 pins on PyPI
# pull the multi-gigabyte CUDA stack, which a CPU-only cloud instance never
# uses; `==2.13.0` also matches the `2.13.0+cpu` wheels, so the requirements
# install below is satisfied by what lands here.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
    torch==2.13.0 torchvision==0.28.0
RUN pip install --no-cache-dir -r requirements.txt

# Application code. alembic and uvicorn run from /app/backend, matching local dev.
COPY backend/ ./

# Trained artifacts. The registry resolves them relative to the repo root
# (/app/models/artifacts here) and one module also probes /app/backend/models;
# both locations are satisfied from a single copy.
COPY models/artifacts /app/models/artifacts
RUN ln -s /app/models /models \
    && ln -s /app/models /app/backend/models

# Built dashboard, served by FastAPI at "/" (see app/main.py).
COPY --from=frontend /app/dist /app/frontend_dist
ENV FRONTEND_DIST=/app/frontend_dist

RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app/backend /app/models /app/frontend_dist
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD curl -fsS "http://localhost:${PORT:-8000}/api/v1/health" || exit 1

# Apply migrations, then serve API + dashboard on $PORT (Render injects PORT).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
