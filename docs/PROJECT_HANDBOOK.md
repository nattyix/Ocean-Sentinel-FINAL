# Ocean Sentinel — COMPLETE PROJECT HANDBOOK

> **How this handbook was produced:** Every statement below was verified by reading the
> actual source code (`backend/`, `frontend/`, `hardware/`, `docs/`) of this repository,
> not the older Software Design Document (which describes an earlier Streamlit/Flask/LSTM
> design that the code has since diverged from). Where the code differs from the SDD, the
> **code is treated as truth**. Items that are planned but not built are explicitly marked
> **PLANNED / NOT CURRENTLY IMPLEMENTED**. Items driven by synthetic data are marked
> **SIMULATED**. Items produced by real sensors/physical hardware are marked **REAL HARDWARE**.

---

# PART 1 — PROJECT OVERVIEW

## 1.1 Simple explanation (no programming knowledge required)

Ocean Sentinel is a smart maritime safety system. Think of it as a "watchful guardian"
for a ship.

A small physical computer board (the **ESP32**) is wired to two real sensors:
- a motion sensor (**MPU‑6050**) that feels how the vessel tilts and rocks, and
- a compass/magnetic sensor (**QMC5883L / HMC5883L**) that senses the local magnetic field
  and tells the vessel which way it is pointing (its *heading*).

That board streams its readings over Wi‑Fi to a **backend server**. The server processes the
data, decides whether the situation is safe or dangerous, and sends a command back. The board
then lights up **green** (safe), **yellow** (warning), or **red + buzzer** (critical).

On top of that, the system has a big visual **dashboard** (a web page) that shows:
- the live vessel orientation in a 3D ocean,
- a "fusion" risk score that combines several warning signals (rough seas, magnetic
  disturbance, communication trouble, sea‑state imagery),
- a map where you can *simulate* obstacles (a rock ahead, to the left, to the right, or
  several at once) and watch the system automatically draw a safe **alternative route** around them.

**What it is NOT:** The motion and magnetic sensors do **not** by themselves detect rogue
waves or planetary geomagnetic storms. They measure the *physical motion and local field of
the vessel*. The bigger "rogue wave / geomagnetic storm / comms" detection story is driven
by separate data and, in the current repository, is largely **SIMULATED or un‑trained**
(see limitations). The system is honest about this split.

## 1.2 Technical explanation (for a report / examiner)

Ocean Sentinel is a full‑stack AI‑fused maritime anomaly‑detection and vessel‑telemetry
platform consisting of three tiers:

1. **Edge (REAL HARDWARE):** an ESP32 firmware (`hardware/esp32/firmware/firmware.ino`)
   that reads an MPU‑6050 (accelerometer + gyroscope) and a magnetometer
   (QMC5883L or HMC5883L) over I²C, packs them into JSON telemetry, and POSTs them every
   2 s to the backend over Wi‑Fi. It polls the backend every 1 s for an alert command and
   drives three LEDs + a buzzer.
2. **Backend (FastAPI + PostgreSQL):** ingests telemetry, tracks device presence and
   real packet‑loss from sequence gaps, runs a **Weighted‑Confidence Fusion** engine over
   four detection modules (wave, geomagnetic, communication, sea‑state CV), and pushes the
   resulting risk tier back to the ESP32 as a command. It also exposes a deterministic
   navigation‑advisory endpoint.
3. **Frontend (React 19 + Vite + React Three Fiber):** a "Watch" dashboard that visualizes
   live hardware attitude (heading/roll/pitch) in a 3D ocean, shows fusion risk, live packet
   loss, and a simulated hazard‑management layer (A* pathfinding around obstacle presets).

The defining engineering principle is **honest real‑vs‑simulated labelling** at the code and
UI level.

---

# PART 2 — REAL‑WORLD SCENARIO (as actually implemented)

```
[REAL HARDWARE]
MPU-6050 (motion) ─┐
QMC5883L (field) ─┤ I²C
                  │
            ESP32 edge controller
                  │  REST/JSON  (POST /hardware/telemetry every 2 s)
                  ▼
        FastAPI backend  ── stores telemetry, computes online state + packet loss
                  │  REST/JSON  (GET /hardware/command every 1 s)
                  ▼
        ESP32 applies SAFE / WARNING / CRITICAL  ──► LEDs + buzzer
                  ▲
                  │  POST /fusion/predict (or hardware demo button) computes risk tier
                  │  and auto‑dispatches a command for device esp32-001
```

For the **simulated hazard / route** scenario (the "Obstacle Ahead" demo path):

```
Operator clicks "Obstacle Ahead" (SIMULATED preset)
        ▼
SimContext builds a hazard zone at (0, 350) radius 60 m
        ▼
evaluateNavigation() projects the current route, computes route clearance
        ▼
evaluateRisk(clearance): clearance < 0  → CRITICAL ; < 50 → HIGH ; < 150 → MODERATE ; else SAFE
        ▼
If not SAFE: findPath() runs A* around the obstacle (safety margin 30 m)
        ▼
Recommended route + heading drawn in the Operational View; Sentinel Event logged;
voice alert spoken on risk transition.
```

---

# PART 3 — SYSTEM ARCHITECTURE

```
┌──────────────────────────────────────────────────────────────────────┐
│ HARDWARE (REAL)                                                        │
│   MPU-6050 (accel ±8g, gyro ±500 dps) + magnetometer (QMC5883L/HMC5883L)│
│   wired to ESP32 over I²C (SDA=21, SCL=22)                            │
└───────────────────────────────┬──────────────────────────────────────┘
                                 │  Wi‑Fi, REST/JSON, 2 s heartbeat
┌───────────────────────────────▼──────────────────────────────────────┐
│ ESP32 FIRMWARE (REAL)  firmware.ino                                   │
│   reads sensors → JSON → POST /hardware/telemetry                      │
│   polls GET /hardware/command → LEDs (25/26/27) + buzzer (14)          │
└───────────────────────────────┬──────────────────────────────────────┘
                                 │  HTTP
┌───────────────────────────────▼──────────────────────────────────────┐
│ BACKEND — FastAPI (Python 3.12)                                       │
│   • Telemetry ingest + dedup (services/hardware/service.py)            │
│   • Online detection + packet‑loss (sequence‑gap math)                 │
│   • Fusion engine (services/fusion/*) — weighted confidence fusion    │
│   • 4 inference engines (ml/ + services/inference/*)                  │
│   • Communication simulator (ingestion/comm_simulator.py)  SIMULATED   │
│   • Navigation advisory (services/navigation/advisory.py)  deterministic│
│   • Alerting: risk tier → command (services/hardware/alerting.py)     │
│   • PostgreSQL (SQLAlchemy 2.0 + Alembic)                             │
└───────────────────────────────┬──────────────────────────────────────┘
                                 │  REST/JSON (fetch)
┌───────────────────────────────▼──────────────────────────────────────┐
│ FRONTEND — React 19 + Vite + TypeScript                               │
│   • TanStack Query (server state), Zustand (UI state)                 │
│   • The Watch (DashboardPage) — live ops view                         │
│   • Mission Control — 2D Leaflet map of fusion output                 │
│   • Fusion Intelligence — risk + explanations                         │
│   • Vessel Telemetry — REAL hardware attitude (MPU6050Vessel, compass)│
│   • SimContext — SIMULATED hazard presets + A* navigation             │
│   • OceanEnvironment — 3D ocean (React Three Fiber)                   │
└──────────────────────────────────────────────────────────────────────┘
```

**Actual technologies used (verified):**
- Backend: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL, scikit‑learn
  (IsolationForest / RandomForest), PyTorch (MobileNetV2 for CV), SHAP, Redis **config only**.
- Frontend: React 19, TypeScript, Vite, Tailwind CSS v4, React Router, Framer Motion,
  Zustand, TanStack Query, **React Three Fiber + three.js** (3D ocean), react‑leaflet
  (Mission Control 2D map), Recharts/own SVG.
- Hardware: ESP32 Arduino core, ArduinoJson v6, register‑level I²C drivers (no sensor libs).

---

# PART 4 — HARDWARE

All hardware facts below are from `hardware/esp32/firmware/firmware.ino`, `config.h`,
and `hardware/esp32/README.md`.

### 4.1 ESP32 (edge controller) — REAL HARDWARE
- **Role:** Reads sensors, transmits telemetry, receives alert commands, drives actuators.
- **Transport:** plain REST over Wi‑Fi (no MQTT/WebSocket — consciously rejected).
- **Pin map** (`config.h`): green LED GPIO25, yellow LED GPIO26, red LED GPIO27,
  buzzer GPIO14 (LOW‑level trigger), I²C SDA=21, SCL=22.
- **Timing:** `TELEMETRY_INTERVAL_MS = 2000`, `COMMAND_POLL_INTERVAL_MS = 1000`,
  `WIFI_CONNECT_TIMEOUT_MS = 15000`.
- **Device id:** `esp32-001`. **Status:** firmware **compiled successfully**; a boot test
  on silicon showed `[mpu] unavailable` / `[mag] unavailable` (no sensors wired) and Wi‑Fi
  FAILED (placeholder SSID). **Live end‑to‑end run with sensors + real Wi‑Fi NOT yet done.**

### 4.2 MPU‑6050 — REAL HARDWARE (vessel motion)
- **What it is:** 3‑axis accelerometer + 3‑axis gyroscope.
- **Config (register‑level):** `ACCEL_CONFIG ±8g`, `GYRO_CONFIG ±500 dps`, wake via
  `PWR_MGMT_1`.
- **Raw read:** 14 bytes from register `0x3B` → ax,ay,az,gx,gy,gz (16‑bit).
- **Scaling (exact constants used):**
  - `ACCEL_SCALE = 9.80665 / 4096.0`  → output in **m/s²**
  - `GYRO_SCALE  = 1.0 / 65.5`         → output in **°/s (dps)**
- **Produces:** `accelerometer{x,y,z}` (m/s²) and `gyroscope{x,y,z}` (dps).
- **Used by software for:** heading (no — that's the magnetometer), **roll & pitch**
  (see Part 6), and the Vessel Telemetry "physical sensor live" view.
- **Honesty note (firmware header + README):** "The MPU‑6050 measures vessel motion. It does
  **not** detect rogue waves."

### 4.3 Magnetometer — REAL HARDWARE (local magnetic field)
- **Auto‑detect** (`magBegin()`): tries **QMC5883L at 0x0D** first, then **HMC5883L at 0x1E**.
- **Scale (exact):**
  - QMC5883L: `magScaleUt = 0.488` µT/LSB (8G range).
  - HMC5883L: `magScaleUt = 100.0/1090.0` µT/LSB (±1.3 gauss).
- **Data order:** X, Z, Y for both; **endianness differs** (QMC little‑endian, HMC big‑endian)
  — the firmware swaps bytes accordingly.
- **Produces:** `magnetic_field{x,y,z}` in **µT** + `magnetometer_model` string.
- **Used by software for:** **heading** (see Part 6) and the compass visual.
- **Honesty note:** "measures the local magnetic field. It does **not** reproduce
  large‑scale geomagnetic storms." Demo "disturbance" = local controlled change only.

### 4.4 LEDs + Buzzer — REAL HARDWARE (actuation)
- SAFE → green on; WARNING (MODERATE) → yellow blinking (1 Hz, 50% duty);
  CRITICAL (HIGH/CRITICAL) → red blinking + buzzer on.
- **Safety:** on Wi‑Fi loss the buzzer is forced **off** and yellow blinks (link‑lost); unknown
  command → SAFE; safe default on boot (all off).

---

# PART 5 — SENSOR DATA FLOW

### MPU‑6050
```
raw 16-bit ax,ay,az,gx,gy,gz
  → ×ACCEL_SCALE / ×GYRO_SCALE
  → telemetry accelerometer{x,y,z} (m/s²), gyroscope{x,y,z} (dps)
  → POST /hardware/telemetry
  → backend stores (services/hardware/service.py)
  → GET /hardware/status → lastTelemetry.accelerometer
  → frontend: rollFromAccel / pitchFromAccel (attitude.ts)
  → MPU6050Vessel (tilt of SVG ship) + The Watch heading/roll/pitch readout
  → also feeds VesselModel orientation in 3D ocean (hardware mode)
```

### QMC5883L / HMC5883L
```
raw 16-bit mx,my,mz (µT)
  → telemetry magnetic_field{x,y,z} (µT)
  → POST /hardware/telemetry
  → backend stores, returns via /hardware/status
  → frontend: headingFromField(atan2(y,x))  (attitude.ts / HMC5883LCompass.tsx)
  → compass needle + The Watch HEADING readout
  → CameraRig + VesselModel heading in 3D ocean (hardware mode)
```

---

# PART 6 — ALGORITHMS

## 6.1 Heading from magnetometer — REAL HARDWARE
**File:** `frontend/src/lib/attitude.ts:15` (and `HMC5883LCompass.tsx:8`).
```
heading_deg = ( atan2(mag.y, mag.x) * 180/π + 360 ) mod 360
```
Uses the **horizontal** magnetic field only; no tilt compensation is applied in the current
code (the compass reads the raw X/Y field). Output range [0, 360).

## 6.2 Roll / Pitch from accelerometer — REAL HARDWARE
**File:** `frontend/src/lib/attitude.ts:21` (`tiltAngle`), also `MPU6050Vessel.tsx:8`.
```
G = 9.80665
tilt(accel, other) = atan2(accel, |other| + G) * 180/π
roll  = tilt(a.y, a.z)
pitch = tilt(a.x, a.z)
```
This is the standard accelerometer‑tilt formula using gravity as the reference; smoothing
(exponential lerp, factor 0.15) is applied in `MPU6050Vessel` only when data arrives.

## 6.3 Fusion — Weighted Confidence Fusion — REAL ALGORITHM (rule‑based by design)
**File:** `backend/app/services/fusion/engine.py`. This is **not** machine learning; it is a
transparent weighted ensemble (chosen because no labeled fusion‑level data exists).
```
effective_weight_i = base_weight_i × confidence_i          (available modules only)
risk_score = Σ(effective_weight_i × risk_score_i) / Σ(effective_weight_i)
```
**Base weights** (`engine.py::BASE_WEIGHTS`): `wave=0.35`, `geomagnetic=0.20`,
`communication=0.20`, `cv=0.25`.
- A module with zero confidence contributes zero; an unavailable module is excluded and the
  remaining weights renormalize automatically.
- **Overall confidence** = weighted average of module confidences (weighted by base weight,
  available modules only).

**Per‑module risk_score normalization** (`fusion/normalization.py`):
- wave → `1/(1+exp(-anomaly_score*5))`
- geomagnetic → lookup `{normal:0.15, warning:0.55, critical:0.9}`
- communication → `failure_probability` (passed through)
- cv → lookup `{beaufort_1:0.1, beaufort_2:0.3, beaufort_3:0.6, beaufort_4:0.85}`

## 6.4 Risk tier aggregation — REAL (threshold rule), 5 tiers
**File:** `backend/app/services/fusion/risk_aggregator.py:14` (the code uses **5 tiers**, not
the 4 the prompt assumes):
```
score < 0.2      → SAFE
score < 0.4      → LOW
score < 0.6      → MODERATE
score < 0.8      → HIGH
else             → CRITICAL
```
Note: distinct from the **frontend navigation** risk (Part 9) which uses 4 tiers.

## 6.5 Wave engine — ML CODE, INFERENCE = Isolation Forest (NOT LSTM at runtime)
**File:** `backend/app/services/inference/wave_engine.py` + `ml/wave/model.py`.
- At inference it loads `bundle.isolation_forest` (scikit‑learn `IsolationForest`,
  `n_estimators=200`, `contamination=0.05`, seed 42). The LSTM‑Autoencoder class exists but is
  **only a training‑time candidate**, not used at inference.
- `anomaly_score = -decision_function(features)`; `is_anomaly` if `score >= 0.0`
  (`_ANOMALY_SCORE_THRESHOLD = 0.0`).
- `confidence = 1/(1+exp(-|score|*5))`.
- **9 input features:** wave_height_m, dominant_wave_period_s, wind_speed_mps,
  atmospheric_pressure_hpa, wave_height_rolling_mean_m, wave_height_rolling_std_m,
  wave_energy (`= (1/16)·H²·T`, linear wave‑theory approx), pressure_trend_hpa_per_hr,
  wind_trend_mps_per_hr.
- **Draupner / rogue‑wave (Hmax/Hs ≥ 2.0) is NOT implemented** — `ml/wave/dataset.py` states
  it is not computable from the available data; only an evaluation‑only z‑score extreme proxy
  (`|z|>=3.0`, lagged 12‑reading baseline) exists.

## 6.6 Geomagnetic engine — Isolation Forest
**File:** `backend/app/services/inference/geomagnetic_engine.py`.
- `IsolationForest` (`contamination=0.1`, `n_estimators=200`). `score = -decision_function`.
- tier: `>=0.15` → critical, `>=0.0` → warning, else normal.
- 6 features: magnetic_intensity_nt, magnetic_anomaly_nt, kp_index,
  magnetic_deviation_score (`=|intensity-50000|/50000`, fixed quiet baseline),
  kp_rate_of_change, intensity_rolling_mean_nt.

## 6.7 Communication engine — Random Forest (supervised)
**File:** `backend/app/services/inference/communication_engine.py`.
- `RandomForestClassifier` (`n_estimators=200`, `class_weight="balanced"`).
- `failure_probability = predict_proba[:,1]`; confidence = `max(p, 1-p)`.
- 6 features: latency_ms, packet_loss_pct, signal_strength_dbm, dropout_duration_s,
  reliability_score, rolling_dropout_rate.
- **Training data is SIMULATED** (`comm_simulator`, 20,000 events, seed 42, anomaly_prob 0.05).

## 6.8 CV / Sea‑state engine — MobileNetV2 (real architecture)
**File:** `backend/app/services/inference/cv_engine.py` + `ml/cv/model.py`.
- MobileNetV2 (ImageNet‑pretrained, frozen backbone, 4‑class Beaufort head), 224×224
  ImageNet‑normalized, softmax, Grad‑CAM overlay returned as base64 PNG.
- Uses the **MU‑SSiD** 4‑class dataset (the SDD's 5‑class split was dropped).

## 6.9 Navigation advisory — deterministic great‑circle geometry (NOT AI)
**File:** `backend/app/services/navigation/advisory.py`.
- `distance = haversine(lat,lon → hazard)`; `bearing = atan2(...)`.
- If `distance <= radius × safety_margin` (default 1.0) → **critical**, recommend +90° starboard exit.
- Else `half = asin(effective_radius / distance)`; course intersects hazard iff
  `|wrap180(bearing − heading)| <= half`; turn toward nearer edge → signed
  `course_alteration_deg` (+ = starboard).
- Output: status (clear/advisory/critical), hazard_detected, distance_to_hazard_km,
  bearing, recommended_heading_deg, course_alteration_deg.

## 6.10 A* pathfinding (frontend, simulated obstacles) — REAL ALGORITHM
**File:** `frontend/src/lib/pathfinding.ts`. See Part 9.

## 6.11 Classification rules (frontend, transparent evidence)
**File:** `frontend/src/lib/classifications.ts`. WMO sea‑state table, Beaufort wind scale,
NOAA/GFZ Kp bands, and live packet‑loss bands (≤5% healthy, ≤20% degraded, >20% critical,
stale = link lost). Each returns full INPUT→RULE→RESULT evidence for examiner transparency.

## 6.12 CRITICAL HONESTY FLAG
**No trained model artifacts exist in the repository** (`models/artifacts/` is absent). Every
`/predict/*` and `/fusion/predict` therefore raises `ModelNotTrainedError`, so the fusion
engines report `unavailable=True` and `fuse()` returns `risk_score=0.0, confidence=0.0`. The
four engines are **real, trainable code** (`ml/<engine>/train.py` entrypoints) but **must be
trained before the system produces live scores**.

---

# PART 7 — RISK ENGINE / FUSION INTELLIGENCE

**Backend fusion** (`engine.py` + `risk_aggregator.py`) produces a **0–1 risk_score** and maps
it to **five** tiers: SAFE / LOW / MODERATE / HIGH / CRITICAL (thresholds in 6.4).

| Tier | Score range | Meaning |
|------|-------------|---------|
| SAFE | < 0.20 | No concern |
| LOW | 0.20–0.40 | Minor |
| MODERATE | 0.40–0.60 | Elevated — operator attention |
| HIGH | 0.60–0.80 | Serious |
| CRITICAL | ≥ 0.80 | Immediate action |

**Combining multiple sources:** each available module contributes
`base_weight × confidence × risk_score`, normalized over available modules. "Affected modules"
= those with `risk_score >= 0.6` (`orchestrator.py`).

**Recommendations** (`recommendation.py`, rule table):
- HIGH/CRITICAL + wave or CV elevated → "Avoid current route" (urgent)
- wave ≥ 0.6 → "Monitor wave conditions"
- communication ≥ 0.6 → "Increase communication checks"
- geomagnetic ≥ 0.6 → "Verify navigation instruments"
- CRITICAL → "Issue warning to nearby vessels"
- any unavailable module → "Restore sensor input for: […]"

**Risk timeline** (`timeline.py`): **explicitly a heuristic, NOT a trained forecast** —
persistence with risk regressing toward neutral baseline 0.35 and decaying confidence the
further out (30 min/1 h/6 h/24 h). Documented future work = real time‑series forecasting.

**How risk reaches hardware:** every `POST /fusion/predict` auto‑dispatches a command for
`esp32-001` with the overall tier (`fusion.py:29`). `alerting.py` maps:
SAFE/LOW → command `SAFE`; MODERATE → `WARNING`; HIGH/CRITICAL → `CRITICAL`.

---

# PART 8 — HAZARD DETECTION (frontend, SIMULATED)

Hazards in the navigation/3D layer are **SIMULATED** scenarios, not sensor‑detected. They are
defined in `frontend/src/lib/hazardPresets.ts`:

| Preset | Label | Obstacle(s) (centre x,y in m; radius m) | Destination |
|--------|-------|------------------------------------------|-------------|
| none | Normal | — | (0, 800) |
| ahead | Obstacle Ahead | rock (0, 350) r60 | (0, 800) |
| left | Obstacle Left | rock (−180, 300) r60 | (0, 800) |
| right | Obstacle Right | rock (180, 300) r60 | (0, 800) |
| multiple | Multiple Obstacles | reef W (−120,280) r55; reef E (80,340) r50; rock C (−30,420) r45 | (0, 800) |

- **Hazard zone** = circle `center` + `radius` (a `HazardZone` in `navWorld.ts`).
- **Distance to hazard** = `dist(vessel, center) − radius` (nearest edge).
- **Clearance** = `routeClearance()` = min over route segments of
  `pointToSegmentDist(center, seg) − radius` (clamped ≥ 0).
- **Unsafe decision** = `evaluateRisk(clearance)` (Part 9).
- In the 3D ocean (`HazardVisualization.tsx`) each hazard is drawn as pulsing red disc +
  low‑poly rock mesh; the current and recommended routes are drawn as lines
  (`worldToScene` scales world metres by `WORLD_SCALE = 0.06`).

Separately, **The Watch also derives "hazards" from REAL fusion/comm outputs** (DashboardPage
`hazards`): wave module `risk_score ≥ 0.45`, geomagnetic `≥ 0.45`, overall HIGH/CRITICAL, or
communication DEGRADED/CRITICAL. These only appear once models are trained / demo buttons used.

---

# PART 9 — PATHFINDING / ALTERNATIVE ROUTE

**Files:** `frontend/src/lib/navWorld.ts`, `frontend/src/lib/pathfinding.ts`,
`frontend/src/lib/riskCalculation.ts`. All SIMULATED obstacle geometry.

### 9.1 Coordinate / risk model (`navWorld.ts`)
- `evaluateRisk(clearance)` — **4 tiers** (navigation layer):
  - `clearance >= 150` → **SAFE**
  - `clearance >= 50`  → **MODERATE**
  - `clearance >= 0`   → **HIGH**
  - else → **CRITICAL**
- Constants in `riskCalculation.ts`: `ADVISORY_RANGE=500`, `SAFE_CLEARANCE=150`,
  `HIGH_CLEARANCE=50`, `ROUTE_PROJECTION=600`, `PATHFINDING_MARGIN=30`.

### 9.2 Evaluation flow (`evaluateNavigation`)
1. Build `currentRoute` = straight line from vessel (origin) along heading for 600 m.
2. If no obstacles → SAFE, route to destination (A*), `hazardDistance = Infinity`.
3. Else compute `worstClearance = min(routeClearance(currentRoute, obs))` and nearest
   hazard distance.
4. `risk = evaluateRisk(worstClearance)`.
5. If SAFE → recommend direct route, heading unchanged.
6. If not SAFE → `findPath(vessel, destination, obstacles, margin=30)` to get alternative
   route; simplify collinear points; derive `recommendedHeading` from the route's final
   segment direction.

### 9.3 A* algorithm (real, `pathfinding.ts`)
- **Grid:** 200×200 cells, `CELL_SIZE=10` world units, origin offset (100, 20).
- **Movement:** 8‑directional; diagonal cost 1.414, orthogonal 1.0.
- **Heuristic:** Manhattan distance `|x−gx|+|y−gy|` (admissible; A* is complete).
- **Blocked test:** `dist(cell_world, obs.center) < obs.radius + margin`.
- **Loop:** open set as `Map`, pick min `f = g + h`; expand neighbors; cap `MAX_ITER=8000`;
  stop when goal reached → reconstruct path → `route.distance = Σ segment lengths`.
- Returns `null` if start/goal blocked or no path within iteration cap.
- `simplifyRoute()` removes collinear points (point‑to‑line distance tolerance 2).
- `minClearance` is returned as `Infinity` from `findPath` (true clearance is computed
  separately by `routeClearance`).

**Outputs shown:** current route (red/unsafe), alternative route (safe, avoiding zone with
30 m margin), route distance, recommended heading, clearance, hazard distance. **ETA is NOT
computed** (no speed is used in the navigation math) — mark as NOT IMPLEMENTED / not in code.

---

# PART 10 — DIGITAL OCEAN / 3D SIMULATION

**File:** `frontend/src/components/environment/OceanEnvironment.tsx` (React Three Fiber) +
`OceanShader.tsx`, `VesselModel.tsx`, `HazardVisualization.tsx`.

| Element | Real hardware | Simulation |
|---------|---------------|------------|
| Ocean surface | — | Procedural animated wave shader (`OceanShader`) — **cosmetic, not tied to real wave data** |
| Sky / fog / lighting | — | Shader sky dome, fixed |
| Ship (VesselModel) | **REAL HARDWARE** heading/roll/pitch from ESP32 drive its rotation; color shifts when `online` | "Speed 12.6 kn" overlay is **hardcoded** (simulated) |
| Camera (CameraRig) | Follows REAL heading | — |
| Hazard zone / rock | — | **SIMULATED** from `SimContext` hazard preset |
| Alternative / current route lines | — | **SIMULATED** A* output |
| Radar / live camera feed | — | **NOT IMPLEMENTED** (no radar or video feed exists) |

So the 3D ocean is a **hybrid**: the vessel's *attitude* is real when the ESP32 is connected
(hardware mode), while the *obstacles, hazard zones, and routes* are always simulated presets.
The ocean waves themselves are purely decorative animation.

---

# PART 11 — FRONTEND / DASHBOARD PAGES (all that actually exist)

From `Sidebar.tsx` + route files. Primary nav:

1. **The Watch** (`/watch`, DashboardPage) — live operational overview (see Part 12).
2. **Mission Control** (`/mission-control`) — 2D Leaflet map; buoy stations (real Monterey
   Bay coords), 3 simulated vessels looping waypoints, AI risk zone driven by real
   `FusionResult.riskTimeline`, timeline scrubber, Calm/Moderate/Storm simulation buttons.
   **Vessels are SIMULATED** (no AIS feed).
3. **Fusion Intelligence** (`/fusion`) — runs/scenarios the fusion engine, shows 5‑tier risk,
   score, confidence, per‑module breakdown, explanations, recommendations, timeline.
4. **Vessel Telemetry** (`/hardware`) — **REAL HARDWARE** page: device presence, sensor health,
   live accel/gyro/mag values (HardwareTelemetryPanel), LED/buzzer/command readout
   (HardwareAlertPanel), and demo buttons that run the real fusion with a Storm scenario and
   dispatch a physical command.
5. **Stations** (`/stations`) — station registry view.
6. **Sentinel Log** (`/sentinel-log`) — chronological alert/event feed.
7. **Model Insights** (`/model-insights`) — training reports / metadata from the model registry.

Data‑inspection group (Sprint 2, labelled debug tools): **Wave Data, Geomagnetic Data, Comm
Data, Image Gallery, Data Quality**. AI‑testing group (Sprint 3): **Wave AI, Geomagnetic AI,
Communication AI, Computer Vision AI, AI Performance**.

Each page pulls from the backend via TanStack Query; it does **not** duplicate others' data
(the shared query keys are reused, e.g. The Watch reuses `fusion/latest` and `packet-loss`).

---

# PART 12 — THE WATCH

The Watch (`DashboardPage.tsx`) is the main command center. Layout (verified):

- **Top header:** system state dot (OPERATIONAL / STALE TELEMETRY / OFFLINE), mode toggle
  (Hardware ↔ Simulation), last‑update age, freshness label (LIVE/FRESH/STALE/OFFLINE).
- **Row 1 summary cards:** Active Stations (only `esp32-001` exists — "01 active"), Overall
  Maritime Risk (from `/fusion/latest`), Geomagnetic Status (from fusion module detail),
  Communication Health (live packet loss → HEALTHY/DEGRADED/CRITICAL).
- **Row 2:** Operational View (3D `OceanEnvironment` in **hardware** mode, or 2D `OceanMap`
  in **simulation** mode) + Current Situation panel + Sensor Health (MPU6050 / QMC5883L / ESP32
  / TELEMETRY rows).
- **Row 3:** Communication (sent/received/lost/loss%), Simulation Controls (hazard preset
  buttons), Sentinel Events (this‑session log).

**Visual behaviour on scenario change (simulation mode):**
- **NORMAL** → no hazard; vessel route clear; situation "SYSTEM NOMINAL / TELEMETRY LIVE".
- **OBSTACLE AHEAD** → red hazard zone + rock at (0,350); route turns CRITICAL/HIGH; alternative
  route drawn around it; "HAZARD DETECTED" Sentinel Event; voice alert on transition.
- **OBSTACLE LEFT / RIGHT** → rock offset to −180 / +180; same logic, route bends opposite way.
- **MULTIPLE OBSTACLES** → three rocks; A* weaves a path through; risk reflects worst clearance.

In **hardware** mode these buttons still set the simulated hazard overlay, but the *vessel
orientation* is driven by the real ESP32 heading/roll/pitch.

---

# PART 13 — COMMUNICATION SYSTEM

**Flow:** ESP32 `POST /hardware/telemetry` every 2 s → backend `service.py`.
- **Sequence counter:** ESP32 increments `sequence` **every** interval, even when Wi‑Fi is
  down. Backend keeps `last_seen` per device.
- **Online detection:** `online` iff `seconds_since_last_seen <= 5.0` (`online_timeout_s`).
- **Packet loss (real, from gaps):** `packets_sent = max_seq − min_seq + 1`;
  `packets_lost = sent − received`; `packet_loss_pct = lost/sent × 100` (`service.py`).
  Windowed stats at `/hardware/packet-loss` (default 60 s) and bucketed history.
- **Comm‑test (fault injection, `/comm-test/start|stop`):** while active, target device
  telemetry is acknowledged but **not persisted**; suppressed sequences are observed and merged
  into the same gap math — i.e. it genuinely creates packet loss without faking numbers.
- **Live classification** (`classifications.ts`): ≤5% HEALTHY, ≤20% DEGRADED, >20% CRITICAL,
  and `!isConnected` or stale → LINK LOST.
- **ESP32 link‑loss handling:** firmware forces buzzer off + yellow blink; on reconnect it
  re‑applies the last command.

---

# PART 14 — REAL HARDWARE vs SIMULATION

| Feature | Real Hardware | Simulation |
|---------|---------------|------------|
| MPU‑6050 readings | ✅ (when wired) | ❌ |
| QMC5883L/ HMC5883L readings | ✅ (when wired) | ❌ |
| Heading (from magnetometer) | ✅ REAL | ❌ |
| Roll / Pitch (from accelerometer) | ✅ REAL | ❌ |
| 3D vessel orientation | ✅ REAL (hardware mode) | overlay only |
| Telemetry packet stream | ✅ REAL | ❌ |
| Packet loss / comm health | ✅ REAL (sequence gaps) | comm‑test injects real gaps |
| LED / buzzer actuation | ✅ REAL | ❌ |
| Obstacle Ahead / Left / Right / Multiple | ❌ | ✅ hazard presets |
| Alternative A* route | ❌ (algorithm real, inputs simulated) | ✅ |
| Ocean waves (3D) | ❌ | ✅ cosmetic shader |
| Vessels on Mission Control map | ❌ | ✅ looping waypoints |
| Communication pillar training data | ❌ | ✅ `comm_simulator` |
| Wave / geomagnetic fusion inputs | ❌ (scenario buttons) | ✅ |
| Sea‑state CV imagery | REAL images + augmentation | labels partly augmented |
| Fusion model weights/thresholds | rule‑based (real code) | n/a |
| Trained ML model artifacts | ❌ (none in repo) | ❌ |

---

# PART 15 — ERROR HANDLING (actual behaviour)

- **Sensor stops responding:** firmware reports `sensor_status` = `unavailable` + zeros; never
  fabricates. Frontend shows "Physical Sensor Offline".
- **Telemetry stale:** `seconds_since_last_seen > 10 s` → STALE; `> 5 s` → not online. Watch
  shows "STALE TELEMETRY"; 3D vessel motion set to FROZEN.
- **Communication fails:** packet‑loss math still works (gaps); `!isConnected`/stale → LINK
  LOST; ESP32 forces buzzer off + yellow blink.
- **Invalid data:** backend preprocessing (`outliers.py`) nulls out‑of‑range values
  (e.g. wave 0–30 m, kp 0–9, intensity 20000–70000 nT); `quality.py` checks non‑empty /
  duplicate keys / plausible range / required fields.
- **Obstacle appears (sim):** clearance recomputed each render; risk transition → Sentinel
  Event + voice alert (state‑change only).
- **Route unsafe:** A* alternative computed; if none found, `recommendedRoute = null`.
- **Frontend/backend connection fails:** `health` query error → header "OFFLINE"; fusion 404 →
  empty state (not an error); queries throw `ApiError` handled per‑panel.
- **Fusion with untrained models:** `ModelNotTrainedError` → module `available=False` → fusion
  degrades gracefully (risk 0, confidence 0).

---

# PART 16 — TESTING HANDBOOK

> Repo‑stated backend suite: **166 passed** (per `docs/sprint6-hardware.md`); frontend
> `build`/`lint`/`format:check` green. Tests live in `backend/tests/` (hardware API, hardware
> service, alerting, navigation advisory, fusion math/API, etc.). Use the template below;
> replace EXPECTED with the observed value when running the demo.

### 1. ESP32 connection
- PURPOSE: confirm board boots, Wi‑Fi associates, telemetry arrives.
- STEPS: flash `firmware.ino` with real `WIFI_SSID`/`PASSWORD` + `BACKEND_HOST`; power on.
- EXPECTED: serial shows `[wifi] connected`; `GET /hardware/status` → `online=true`.
- PASS/FAIL: online within ~15 s. (NOT YET DONE on real SSID — only placeholder boot tested.)

### 2. MPU‑6050
- STEPS: read `GET /hardware/status` → `lastTelemetry.accelerometer`.
- EXPECTED: z ≈ 9.81 m/s² at rest; changes when board tilted. Sensor = `ok`.

### 3. QMC5883L/HMC5883L
- EXPECTED: `magnetic_field` non‑zero; `magnetometer_model` reported; heading changes when
  board rotated about vertical axis.

### 4. Live telemetry
- EXPECTED: `sequence` increments ~every 2 s; `packetsReceived` grows.

### 5. Heading
- EXPECTED: `headingFromField(atan2(y,x))` ∈ [0,360); stable when still.

### 6. Roll / Pitch
- EXPECTED: `tilt(a.y,a.z)`, `tilt(a.x,a.z)` ≈ 0° flat, track tilt.

### 7. Communication / packet loss
- STEPS: `GET /hardware/packet-loss`. EXPECTED: `packetLossPct` ≈ 0% when healthy; rises under
  comm‑test (`POST /comm-test/start`).

### 8–12. Normal / Obstacle Ahead / Left / Right / Multiple
- STEPS (simulation mode): click the preset in Simulation Controls.
- EXPECTED: hazard zone appears; `evaluateRisk` returns SAFE/MODERATE/HIGH/CRITICAL per
  clearance; alternative A* route drawn; Sentinel Event + voice on transition.

### 13–15. Route safety / Alternative route / Risk classification
- EXPECTED: clearance ≥150 SAFE, ≥50 MODERATE, ≥0 HIGH, <0 CRITICAL; alternative route avoids
  zone by ≥30 m margin; distance shown.

### 16. Dashboard updates
- EXPECTED: cards refresh every 2 s (status/packet‑loss) / 10 s (fusion); header state reflects
  online/offline.

---

# PART 17 — HOW TO DEMONSTRATE (≈8 minutes)

1. `cd backend && source .venv/bin/activate && uvicorn app.main:app --reload`
2. `cd frontend && npm run dev` → open http://localhost:5173 → **The Watch**.
3. (Optional hardware) Flash ESP32 with real Wi‑Fi; power on → "ONLINE", live heading/roll/pitch.
4. Show **Vessel Telemetry** page: real accel/gyro/mag, compass, LED state.
5. In **The Watch**, toggle to Simulation; click **Obstacle Ahead** → hazard + unsafe route +
   alternative A* route; voice alert.
6. Repeat Left / Right / Multiple.
7. Open **Fusion Intelligence**; click **Storm** scenario → overall risk rises to HIGH/CRITICAL.
8. On **Vessel Telemetry**, press **SIMULATE ROGUE WAVE** → red LED + buzzer fire (~1 s) as the
   real fusion dispatches a CRITICAL command. Press **NORMAL OPERATION** → green.
9. Start a **comm‑test** → Communication card goes DEGRADED/CRITICAL, packet loss climbs,
   Sentinel Event "COMMUNICATION LOST/…"; stop it → restored.
10. Kill backend/Wi‑Fi → buzzer off, yellow link‑lost blink; dashboard "OFFLINE".

---

# PART 18 — INTERVIEW / VIVA QUESTIONS (accurate answers)

**Q: What is Ocean Sentinel?**
A: A full‑stack AI‑fused maritime anomaly‑detection + vessel‑telemetry platform: an ESP32 edge
node streaming real motion/magnetic sensor data, a FastAPI fusion backend, and a React
"Watch" dashboard with a 3D ocean and simulated hazard‑route planning.

**Q: Why ESP32?**
A: Cheap, Wi‑Fi‑capable, has I²C for the MPU‑6050 and magnetometer; REST polling is the most
demo‑fault‑tolerant transport; no extra broker complexity.

**Q: Why MPU‑6050?**
A: Single chip gives 3‑axis accelerometer + gyroscope for vessel tilt/roll/pitch at low cost;
register‑level driver keeps firmware dependency‑free (only ArduinoJson).

**Q: Why QMC5883L/HMC5883L?**
A: Provides the local magnetic field used for heading; firmware auto‑detects either cheap
breakout so the demo isn't tied to one part.

**Q: How is heading calculated?**
A: `heading = (atan2(mag.y, mag.x) × 180/π + 360) mod 360` from the horizontal field
(`attitude.ts`). No tilt compensation in current code.

**Q: How are roll and pitch calculated?**
A: `roll = atan2(a.y, |a.z|+G)`, `pitch = atan2(a.x, |a.z|+G)`, G=9.80665 (`attitude.ts`).

**Q: How is an anomaly detected?**
A: Per‑module ML: wave/geomagnetic use **Isolation Forest** (−decision_function, threshold 0);
communication uses a **Random Forest** failure probability; CV uses **MobileNetV2**. Each is
flagged when its score crosses its threshold.

**Q: How is risk calculated?**
A: Weighted Confidence Fusion: `risk = Σ(base_weightᵢ·confidenceᵢ·risk_scoreᵢ) / Σ(base_weightᵢ·confidenceᵢ)`,
weights wave 0.35 / geomag 0.20 / comm 0.20 / cv 0.25; mapped to 5 tiers by fixed thresholds.

**Q: How does the system know a route is unsafe?**
A: The simulated navigation layer computes `routeClearance` (min distance from route to hazard
centre minus radius); `evaluateRisk` maps clearance <150/50/0 m to MODERATE/HIGH/CRITICAL.

**Q: How is the alternative route generated?**
A: A* on a 200×200 grid (cell 10 m, 8‑dir, Manhattan heuristic, 30 m safety margin) from vessel
to destination, avoiding obstacle circles; collinear points simplified.

**Q: Is this AI?**
A: Partly. The four detection modules are real ML (Isolation Forest / Random Forest / MobileNetV2).
The **fusion** and **risk tiers** are deliberately rule‑based (no labeled fusion data).
The **navigation/pathfinding** is deterministic geometry + A*. The **hazards** are simulated
presets.

**Q: What algorithms are used?**
A: Isolation Forest (wave, geomag), Random Forest (comm), MobileNetV2+Grad‑CAM (CV), Weighted
Confidence Fusion (risk), great‑circle geometry (advisory), A* (routing), WMO/Beaufort/Kp
classification rules.

**Q: What is real and what is simulated?**
A: REAL: ESP32 telemetry, heading/roll/pitch, packet loss, LED/buzzer, fusion math, A*,
classification rules. SIMULATED: obstacle scenarios, ocean‑wave visuals, map vessels, comm
training data, fusion input scenarios, (currently) all ML model outputs because **no trained
artifacts are in the repo**.

**Q: How does packet loss work?**
A: ESP32 increments a `sequence` every 2 s even offline; backend computes
`sent = max−min+1`, `lost = sent−received`, `loss% = lost/sent×100` over a time window.

**Q: How does the frontend talk to the backend?**
A: `fetch` via `apiClient` (TanStack Query on the frontend) to REST JSON endpoints under
`/api/v1`.

**Q: What happens when communication fails?**
A: Genuine gaps raise packet loss → DEGRADED/CRITICAL/LINK LOST; ESP32 forces buzzer off + yellow
blink; on reconnect re‑applies last command.

**Q: How do you validate sensor data?**
A: `preprocessing` nulls out‑of‑range readings (`outliers.py`), dedups (`cleaning.py`), checks
required fields/duplicates/range (`quality.py`); firmware reports `unavailable` instead of
faking.

**Q: What are the limitations?**
A: (See Part 19.)

**Q: What would you improve?**
A: (See Part 20.)

---

# PART 19 — PROJECT LIMITATIONS (honest)

- **No trained models in repo:** all four engines raise `ModelNotTrainedError` → fusion returns
  risk 0/confidence 0 until `ml/<engine>/train.py` is run and artifacts saved. **This is the
  single biggest limitation.**
- **Hardware not fully validated:** ESP32 only boot‑tested with placeholder Wi‑Fi and no wired
  sensors; live end‑to‑end (sensors + real SSID + LEDs/buzzer) not yet demonstrated.
- **Magnetometer uncalibrated:** no hard/soft‑iron correction; only relative field changes
  claimed, never absolute precision.
- **Compass has no tilt compensation.**
- **Hazards are simulated:** obstacle scenarios are manual presets, not detected from real
  sensors or AIS/radar.
- **Fusion weights & thresholds are fixed**, not learned (appropriate given no labeled fusion
  data, but a calibration opportunity).
- **Risk timeline is a heuristic**, not a trained forecast.
- **Communication data is simulated** (no real maritime comm feed exists).
- **Draupner rogue‑wave (Hmax/Hs) not implemented**; only evaluation‑only z‑score proxy.
- **Ocean waves (3D) are cosmetic**, not driven by real wave data.
- **No radar / live camera / AIS / GPS / bathymetry / weather API** in the current code.
- **ETA not computed** for alternative routes (no speed in nav math).
- **Mission Control vessels are simulated** (no AIS).
- **SHAP** dominates fusion latency (1.35–1.95 s); not optimized.
- **Frame‑rate/3D performance not measured** on real GPU hardware.

Turning this into a maritime‑grade system would require: trained + validated models on real
datasets, calibrated sensors + tilt‑compensated compass, real AIS/GPS/radar feeds, certified
comms, redundant hardware, and formal safety/route‑planning validation.

---

# PART 20 — FUTURE DEVELOPMENT

**CURRENTLY IMPLEMENTED**
- ESP32 telemetry + LED/buzzer actuation (code‑complete; needs live validation).
- Real heading/roll/pitch from hardware.
- Packet‑loss / online detection; comm‑test fault injection.
- Weighted‑Confidence Fusion (5 tiers) + explanations + recommendations + heuristic timeline.
- Four ML engines (Isolation Forest / Random Forest / MobileNetV2) — code‑complete.
- Deterministic navigation advisory (great‑circle).
- Frontend: The Watch, Mission Control (2D), Fusion Intelligence, Vessel Telemetry, Stations,
  Sentinel Log, Model Insights, data/AI inspection pages.
- 3D Digital Ocean (React Three Fiber) with real attitude + simulated hazards/routes.
- A* alternative‑route planning around simulated obstacles.
- Transparent classification rules (WMO/Beaufort/Kp/live‑comm).

**FUTURE WORK (not in code unless noted)**
- Train + commit model artifacts; real rogue‑wave (Draupner Hmax/Hs) detection.
- GPS / AIS integration; real nautical charts; real bathymetry; weather/forecast APIs.
- Radar integration; real computer‑vision sea‑state from live feeds.
- Tilt‑compensated, calibrated compass; sensor fusion (AHRS).
- Real time‑series forecasting for the risk timeline (trained LSTM).
- Stronger/path‑optimal navigation (dynamic obstacles, ETA, speed‑aware routing).
- Historical mission replay; predictive anomaly detection; learned fusion calibration.
- 3D Digital Twin globe (originally descoped from Sprint 5 — deferred, not abandoned).
- Real maritime‑grade comms redundancy and safety certification.

---

# PART 21 — REPORT‑WRITING MATERIAL

> Use the structure below; insert real measured numbers where the codebase provides them and
> `[INSERT ACTUAL TEST RESULT]` where it does not.

1. **Abstract** — Ocean Sentinel is a full‑stack maritime safety platform fusing real ESP32
   vessel‑motion/magnetic telemetry with AI anomaly detection (wave, geomagnetic,
   communication, sea‑state CV) into a 5‑tier risk index, visualized on a React "Watch"
   dashboard with a 3D ocean and A* hazard‑route planning. It is explicitly honest about
   real‑vs‑simulated components.
2. **Introduction** — motivation: maritime accidents from undetected hazards / comms loss.
3. **Problem Statement** — need for fused, explainable, real‑time vessel risk awareness.
4. **Objectives** — real sensor ingestion; transparent multi‑source fusion; visual ops center;
   simulated obstacle‑avoidance demonstration; honest labelling.
5. **Existing System** — [INSERT comparison to prior art / manual watchkeeping].
6. **Proposed System** — ESP32 + FastAPI + React stack described in Parts 3–13.
7. **System Architecture** — Part 3 diagram.
8. **Hardware Requirements** — ESP32, MPU‑6050, QMC5883L/HMC5883L, 3 LEDs, buzzer, lab supply.
9. **Software Requirements** — Python 3.12, FastAPI, PostgreSQL, scikit‑learn, PyTorch,
   Node 22, React 19, three.js.
10. **Methodology** — telemetry ingest → fusion → alerting → visualization; simulated hazard
    A* planning.
11. **Algorithms** — Isolation Forest (wave/geomag), Random Forest (comm), MobileNetV2 (CV),
    Weighted Confidence Fusion, great‑circle advisory, A*, classification rules (Part 6).
12. **Implementation** — as documented in Parts 4–13.
13. **Testing** — backend suite **166 passed** (repo‑stated); frontend build/lint green; demo
    procedures Part 16/17. `[INSERT ACTUAL TEST RESULT]` for live hardware run.
14. **Results** — `[INSERT ACTUAL TEST RESULT]` for risk‑score accuracy, packet‑loss accuracy,
    A* route success rate, demo outcomes. Note: out‑of‑the‑box fusion scores are 0 until models
    are trained.
15. **Limitations** — Part 19.
16. **Future Scope** — Part 20.
17. **Conclusion** — a transparent, extensible maritime risk platform; honest prototype pending
    model training and live hardware validation.

---

# PART 22 — ONE‑PAGE QUICK REFERENCE

```
PROJECT:      Ocean Sentinel
PURPOSE:      AI-fused maritime risk awareness + real vessel telemetry + simulated
              hazard-route planning, shown on a "Watch" dashboard.
INPUTS:       ESP32 telemetry (accel/gyro/mag) [REAL]; simulated comm data;
              scenario buttons (Calm/Moderate/Storm); hazard presets.
HARDWARE:     ESP32 + MPU-6050 (±8g/±500dps) + QMC5883L/HMC5883L magnetometer +
              3 LEDs + buzzer. Compiled; live run pending.
SENSORS:      accelerometer m/s², gyroscope °/s, magnetic field µT.
BACKEND:      FastAPI + PostgreSQL; telemetry ingest, packet-loss (seq gaps),
              Weighted-Confidence Fusion (5 tiers), 4 ML engines, nav advisory,
              alerting (risk→command).
FRONTEND:     React 19 + Vite + React Three Fiber; The Watch, Mission Control
              (2D Leaflet), Fusion, Vessel Telemetry, etc.
ALGORITHMS:   Isolation Forest (wave/geomag), Random Forest (comm), MobileNetV2 (CV),
              Weighted Confidence Fusion, great-circle advisory, A* routing,
              WMO/Beaufort/Kp rules.
RISK:         score = Σ(wᵢ·confᵢ·riskᵢ)/Σ(wᵢ·confᵢ); tiers SAFE/LOW/MODERATE/HIGH/CRITICAL
              at <0.2/<0.4/<0.6/<0.8. (Nav layer uses 4 tiers by clearance 150/50/0 m.)
HAZARD DETECTION: simulated presets (Ahead/Left/Right/Multiple); clearance from
              route-to-obstacle distance.
PATHFINDING: A* on 200×200 grid, 8-dir, 30 m margin, around obstacle circles.
OUTPUT:       LEDs (green/yellow/red+buzzer), dashboard risk, alternative route,
              Sentinel Events, voice alerts.
REAL HARDWARE: heading/roll/pitch, telemetry, packet loss, LED/buzzer, fusion math, A*.
SIMULATION:   obstacles, ocean waves, map vessels, comm training data, fusion scenarios,
              (currently) all ML scores — NO trained artifacts in repo.
MAIN INNOVATION: honest real-vs-simulated fusion + live ESP32 attitude in a 3D ocean
              with A* obstacle avoidance.
LIMITATIONS:  no trained models (fusion=0 until trained); hardware not live-validated;
              uncalibrated compass; hazards simulated; Draupner not implemented;
              timeline heuristic; no GPS/AIS/radar/weather.
FUTURE SCOPE: train models; GPS/AIS/radar/weather; calibrated AHRS compass;
              real forecasting; 3D digital twin; stronger routing + ETA.
```

*End of handbook. Every claim above was verified against the repository source on the date of
writing; no functionality was invented beyond what the code implements.*
