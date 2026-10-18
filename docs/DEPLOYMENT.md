# Deployment Guide — Render

This guide takes Ocean Sentinel from repository to a single public HTTPS URL that
serves the dashboard, the API, the ML artifacts and the background workers, backed
by a managed Postgres instance.

## 1. Architecture

```
ESP32 (HTTPS + device token)
   │  POST /api/v1/hardware/telemetry
   ▼
┌─────────────────────────────────────────────┐ Render Web Service (ocean-sentinel)  │
│  One container, built from deploy/Dockerfile │                                       │
│                                              │                                       │
│  Stage 1  node:22-slim  → npm ci + Vite build│  (empty VITE_API_BASE_URL →          │
│             frontend/  → frontend_dist/      │   same-origin /api/v1 calls)          │
│                                              │                                       │
│  Stage 2  python:3.12-slim                   │                                       │
│     • CPU-only PyTorch (no CUDA)             │                                       │
│     • backend/  +  models/artifacts/ (baked) │                                       │
│     • static dashboard mounted at /          │                                       │
│     • alembic upgrade head  (on start)       │                                       │
│     • uvicorn app.main:app   (port $PORT)    │                                       │
│     • automatic_runner + auto_inference      │                                       │
│       workers start in FastAPI lifespan      │                                       │
└──────────────────────────────────────────────┘                                       │
   │
   │  DATABASE_URL (managed credentials, injected)
   ▼
Render PostgreSQL (ocean-sentinel-db)
```

Key properties:

- **One public URL.** The dashboard is served by FastAPI from `/`, so the frontend
  calls `/api/v1/...` on the same origin. No CORS configuration is needed and no
  `localhost:8000` string ever reaches the browser bundle.
- **One process.** `numInstances: 1` is mandatory — the AI inference workers live in
  the application process, so scaling instances would duplicate inference.
- **Secrets never ship in the Git repo or the browser bundle.** `DEVICE_TOKEN` and
  `DATABASE_URL` are injected by Render; the token only exists in the firmware config
  (which is git-ignored) and the server environment.

## 2. Prerequisites (manual — outside this repository)

1. Create a Render account at <https://render.com> (email + payment method).
   Render's free web tier has been discontinued; budget for **Starter (~$7/mo)** or
   **Standard (~$25/mo)** for the web service plus the cost of managed Postgres.
   A `standard` instance is recommended: model loading plus `torch`/`shap` need
   roughly **2 GB RAM**, and `starter` (512 MB) is likely to be OOM-killed during
   `alembic upgrade head`.
2. Verify GitHub access for `LimnishaChangkakati/Ocean-Sentinel-FINAL` in the Render
   dashboard (Render → **New + → Blueprint**).

## 3. Deploy from the blueprint

```bash
# Render dashboard → New + → Blueprint → connect the GitHub repository
```

Render reads [`render.yaml`](../render.yaml) at the repository root and creates:

| Resource          | Type     | Notes                                          |
| ----------------- | -------- | ---------------------------------------------- |
| `ocean-sentinel`  | Web      | Docker, `./deploy/Dockerfile`, context `./`     |
| `ocean-sentinel-db` | Postgres | `ipAllowList: []`, DB name `ocean_sentinel`     |

The web service picks up:

- `plan: standard`, `numInstances: 1`
- `healthCheckPath: /api/v1/health`
- `autoDeploy: true` → pushing to `main` redeploys
- `DATABASE_URL` wired automatically to the Postgres resource (`sync: true`)

After the first deploy (the initial build installs the ML stack, so expect several
minutes), the service URL — e.g. `https://ocean-sentinel-xxxx.onrender.com` — is
your single public dashboard address.

## 4. Environment variables

Set automatically from `render.yaml`:

| Variable              | Source                          | Secret? |
| --------------------- | ------------------------------- | ------- |
| `DATABASE_URL`        | Postgres resource (`sync: true`) | yes     |
| `DEVICE_TOKEN`        | `generateValue: true`           | **yes — do not commit the value** |
| `ENVIRONMENT`         | `production`                    | no      |
| `DEBUG`               | `false`                         | no      |
| `LOG_LEVEL`           | `INFO`                          | no      |
| `FRONTEND_DIST`       | `/app/frontend_dist`            | no      |
| `CORS_ALLOW_ORIGINS`  | left empty (same-origin)        | no      |

To read a value locally without printing it:

```bash
# after copying it into your local shell environment (never into Git)
printf 'DEVICE_TOKEN length: %s\n' "${#DEVICE_TOKEN}"
```

Also keep the firmware config out of version control: `hardware/esp32/firmware/config.h`
is listed in `.dockerignore` and is not tracked — only `config.example.h` is.

## 5. Firmware: HTTPS + device authentication

The firmware no longer speaks plain HTTP to a LAN IP. Changes in
`hardware/esp32/firmware/firmware.ino`:

- `USE_HTTPS` selects a `WiFiClientSecure` transport; `backendTlsBegin()` loads the
  ISRG Root X1 root CA embedded in `config.example.h` (`ROOT_CA`).
- For bring-up only, setting `USE_HTTPS 0` or commenting out `ROOT_CA` falls back to
  an insecure TLS handshake (`setInsecure()`, with a clear boot-time warning).
- `backendAuth()` adds `X-Device-Token: <DEVICE_TOKEN>` to every request: telemetry
  POST, command poll GET, command ack. The server compares it with
  `secrets.compare_digest`, so a missing/wrong token yields **401**.
- `backendBase()` builds `https://<BACKEND_HOST>:<BACKEND_PORT>` from `USE_HTTPS`.

### Configure

Copy the example and edit it — this file is yours, never committed:

```bash
cd hardware/esp32/firmware
cp config.example.h config.h
```

```c
#define USE_HTTPS        1
#define BACKEND_HOST     "your-service.onrender.com"  // no scheme, no /api path
#define BACKEND_PORT     443
#define DEVICE_TOKEN     "<DEVICE_TOKEN from the Render environment>"
```

### Flash (when the board is connected)

```bash
cd hardware/esp32/firmware
arduino-cli compile --fqbn esp32:esp32:d32ed pro .   # adjust FQBN to your board
arduino-cli upload  -p /dev/ttyUSB0 --fqbn esp32:esp32:d32ed pro .
```

The device logs its endpoint and TLS mode at boot:

```
[net] backend=https://your-service.onrender.com:443 tls=ca-auth=yes
[net] connected, ip=..., rssi=-45
```

Then watch the dashboard: the device must turn **online** within seconds of the
first accepted packet.

## 6. Verification status

### Verified locally (this session, against the actual container)

Run with `deploy/Dockerfile` + a throwaway Postgres and the legacy
`postgres://` scheme (which `normalize_database_url()` rewrites):

| # | Check | Result |
|---|-------|--------|
| 1 | Image builds (frontend + API + artifacts in one image) | pass |
| 2 | Migrations auto-apply to head `f3b8d1a47c92`, 15 tables | pass |
| 3 | Health `GET /api/v1/health` → 200 | pass |
| 4 | Dashboard served at `/` (`index.html` + `id="root"`) | pass |
| 5 | Telemetry **without** token → 401 | pass |
| 6 | Telemetry with correct `X-Device-Token` → 201, row persisted | pass |
| 7 | Telemetry with wrong token → 401 | pass |
| 8 | Device visible through dashboard API (`online`, sequence) | pass |
| 9 | All four model-insight endpoints → 200 (production artifacts loaded) | pass |
| 10 | Background workers started (`automatic_runner`, `auto_inference`) | pass |
| 11 | Service restart → data persists, workers restart, 401 still enforced | pass |
| 12 | Stale device → `online=false`; new authenticated packet → `online=true` | pass |
| 13 | Frontend build with cloud base: zero `localhost:8000` in bundles | pass |
| 14 | `pytest` 230 passed; ruff/black/mypy at pre-existing baseline | pass |

### Pending — cannot be claimed without the real system

- **Cloud deployment itself**: needs a Render account (created by the owner) before
  `render.yaml` can be applied. Status: **pending**.
- **Acceptance tests with the physical ESP32** (packet loss, restart/reconnect
  persistence, real sensor values, on-device HTTPS handshake): **pending** — the
  board is not connected yet. Flash and re-run `docs/PROJECT_HANDBOOK.md`
  acceptance cases A–I once it is.

Do not report the system as deployed until the public URL returns the dashboard and
the physical device is online against it.
