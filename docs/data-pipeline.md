# Ocean Sentinel — Data Pipeline (Sprint 2)

This document covers the data engineering foundation built in Sprint 2: ingestion,
validation, preprocessing, feature engineering, storage, and the APIs that expose it.
No AI models are trained against this data yet — that begins in Sprint 3, once every
pillar's dataset is clean, structured, and validated.

## Supported Datasets

| Pillar | Source | Real or Simulated | Ingestion Client |
|---|---|---|---|
| Wave | NOAA National Data Buoy Center (NDBC), `realtime2` text feeds | **Real** | `app/services/ingestion/ndbc_client.py` |
| Geomagnetic | EMAG2 global anomaly grid (static, downloaded once) | **Real** (anomaly values); intensity is a placeholder pending an IGRF reference model in Sprint 3 | `app/services/ingestion/emag2_loader.py` |
| Communication | No public dataset exists | **Simulated**, explicitly and reproducibly (seeded) | `app/services/ingestion/comm_simulator.py` |
| Ocean Imagery | Local labeled image directories (satellite/sea-state) | **Real** source imagery; rare extreme states may be augmented | `app/services/ingestion/image_dataset_organizer.py` |

### A note on network access

`ndbc_client.py` and the EMAG2/imagery sources require outbound internet access to
run for real (NOAA NDBC, NOAA/NCEI, and wherever imagery is sourced from). Sprint
2's automated tests do **not** hit these live endpoints — `parse_ndbc_text` and
`load_emag2_csv` are unit-tested against small fixture files under `backend/fixtures/`,
and `scripts/seed_fixtures.py` runs the *real* pipeline code (ingestion → cleaning →
outlier handling → feature engineering → storage) against that fixture data so the
whole chain is verified without needing live network access in CI or this sandbox.
Every fixture-seeded row is tagged `is_fixture=True` (or `is_simulated=True` for
communication, which is always simulated regardless of source) so it's never
confused with real ingested data — see `GET /api/v1/datasets/status`, which reports
`fixtureRowCount` separately from `rowCount`.

## Import Workflow

```
Raw source (NDBC text / EMAG2 CSV / simulator / image folder)
        │
        ▼
Ingestion client — parses/generates records as plain dicts
        │
        ▼
Preprocessing (app/services/preprocessing/)
    - normalize_ndbc_sentinels / normalize_coordinates / normalize_timestamp
    - drop_duplicate_records
    - null_out_of_range (plausibility checks, not anomaly detection)
        │
        ▼
Storage — get_or_create_station, then bulk_insert of raw measurements
        │
        ▼
Feature engineering (app/services/features/)
    - rolling means/std, rate-of-change, wave energy, reliability score, etc.
        │
        ▼
Storage — bulk_insert of engineered feature rows (separate table from raw)
        │
        ▼
Every step times itself and logs through PipelineRun
    (app/services/monitoring/pipeline_logger.py)
```

This orchestration lives in `app/services/pipeline.py` as one `run_*_pipeline`
function per pillar (`run_wave_pipeline`, `run_geomagnetic_pipeline`,
`run_communication_pipeline`). Each function is deliberately decoupled from *how*
raw records were obtained — it accepts already-fetched records, so the same
pipeline code runs identically whether the records came from a live NDBC fetch,
a fixture file, or (in tests) an in-memory list.

To seed fixture data locally:

```bash
cd backend
python -m scripts.seed_fixtures
```

## Folder Structure (additions since Sprint 1)

```
backend/
├── app/
│   ├── api/v1/
│   │   ├── dependencies.py          # shared pagination query-param dependency
│   │   └── endpoints/
│   │       ├── wave.py
│   │       ├── geomagnetic.py
│   │       ├── communication.py
│   │       ├── images.py
│   │       ├── datasets.py          # GET /datasets/status
│   │       └── health_data.py       # GET /health/data
│   ├── models/                      # SQLAlchemy ORM: sensor, wave, geomagnetic,
│   │                                 # communication, image, anomaly
│   ├── schemas/                     # Pydantic read/response models per pillar
│   └── services/
│       ├── ingestion/               # NDBC client, EMAG2 loader, comm simulator,
│       │                            # image dataset organizer
│       ├── preprocessing/           # cleaning, normalization, outliers, quality
│       ├── features/                # temporal, wave, geomagnetic, communication,
│       │                            # spatial feature engineering
│       ├── monitoring/              # pipeline_logger (timing + structured logs)
│       ├── storage.py               # get_or_create_station, bulk_insert
│       ├── pipeline.py              # per-pillar orchestration
│       └── dataset_status.py        # backs /datasets/status and /health/data
├── alembic/versions/                # sprint2 migration: 9 new tables
├── fixtures/                        # sample NDBC + EMAG2 files for dev/test
├── scripts/seed_fixtures.py
└── tests/
    ├── services/                    # unit tests per service module
    ├── test_wave_api.py
    └── test_datasets_api.py

frontend/src/pages/                  # temporary dataset-inspection pages:
    WaveDashboardPage.tsx, GeomagneticDashboardPage.tsx,
    CommunicationDashboardPage.tsx, ImageGalleryPage.tsx,
    DataQualityDashboardPage.tsx
```

## Database Schema

Nine tables were added this sprint (see `alembic/versions/..._sprint2_*.py` for the
exact migration, or `docs/OceanSentinel_SDD.md` §9 for the originally-designed
shape — this implementation matches it with minor additions, e.g. `sensor_metadata`
as a shared station table across all four pillars):

- `sensor_metadata` — shared station/buoy/relay/imagery-source registry
- `wave_measurements` / `wave_features`
- `geomagnetic_measurements` / `geomagnetic_features`
- `communication_events` / `communication_features`
- `ocean_images`
- `anomaly_events` — evaluation-only ground truth (real Draupner/storm-catalogue
  events + simulated injected comm anomalies), never read at inference
- `prediction_history` — fused risk index snapshots; empty until Sprint 3+

Run migrations with:

```bash
cd backend
alembic upgrade head
```

## Feature Engineering Strategy

Each pillar's raw measurements are kept immutable; engineered features are stored
in a separate `*_features` table (versioned via `feature_version`) so features can
be recomputed without mutating source data — matching the SDD's original design
decision.

| Pillar | Features | Module |
|---|---|---|
| Wave | rolling mean/std of wave height, wave energy (H²·T approximation), pressure trend, wind trend | `wave_features.py` |
| Geomagnetic | deviation from quiet-day baseline intensity, Kp rate-of-change, rolling mean intensity | `geomagnetic_features.py` |
| Communication | composite reliability score (packet loss + latency blended, then multiplicatively penalized by link-down state), rolling dropout rate | `communication_features.py` |
| Shared | rolling mean/std, rate-of-change-per-hour, cyclic hour-of-day encoding, haversine distance | `temporal.py`, `spatial.py` |

Spatial features beyond basic distance (e.g. "distance to nearest shore" or "MPA
zone proximity" from the SDD) are deferred to Sprint 3+, once those reference
datasets (coastlines, protected-area boundaries) are actually sourced — Sprint 2
ships the general-purpose `haversine_distance_km` primitive those will build on.

## Data Quality & Monitoring

`GET /api/v1/health/data` runs three checks per pillar against whatever's currently
in the database: non-empty, no duplicate keys (pillar-appropriate — geomagnetic
uses `(station_id, timestamp, latitude, longitude)` since grid points are spatially
distinct at the same timestamp, unlike buoy/comm time series), and within a
physically plausible range (e.g. wave height 0–30m, Kp index 0–9). This is
implausible-value detection, not anomaly detection — it exists to catch sensor
glitches and ingestion bugs, not rogue waves.

Every pipeline run logs structured, timed steps through `PipelineRun` — see
`app/services/monitoring/pipeline_logger.py` — captured in the application log and
summarized in `run.summary()` (used by `scripts/seed_fixtures.py`'s console output).

## API Reference

```
GET   /api/v1/wave                      list, filterable by station_id + date range, paginated
GET   /api/v1/wave/latest               latest reading per station (or one station)
GET   /api/v1/wave/history               full ordered history for one station, paginated
GET   /api/v1/geomagnetic                list, filterable, paginated
GET   /api/v1/communication              list, filterable, paginated
GET   /api/v1/images                     list, filterable by split/label, paginated
GET   /api/v1/datasets/status            row counts + freshness per pillar
GET   /api/v1/health/data                validation check results per pillar
```

Pagination/filtering query params: `page`, `pageSize` (1–500), `start`, `end`
(ISO 8601 date-range bounds), plus `station_id` where applicable. See
`app/api/v1/dependencies.py` for the shared implementation — note that FastAPI
0.115.6's "Query model" pattern (`Annotated[Model, Query()]`) was found to be
unreliable when combined with additional query parameters on the same route
(reproduced during development); the pagination dependency uses individual typed
parameters instead, which is the more broadly reliable approach.
