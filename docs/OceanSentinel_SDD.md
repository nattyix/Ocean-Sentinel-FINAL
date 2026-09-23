# Ocean Sentinel — Software Design Document (SDD)
### AI-Fused Maritime Anomaly Detection Framework
### Rogue Wave · Geomagnetic · Communication Anomaly Detection
Version 2.0 — Aligned to Approved Synopsis · Draft for Implementation & Paper Submission

---

## 0. Design Philosophy & Scope Decisions

Architecture, engineering practices, folder structure, testing strategy, deployment approach, and modular design are unchanged from v1.0. What changes in this revision is the **domain**: Ocean Sentinel is now built around the four pillars of the approved synopsis — **rogue wave detection**, **geomagnetic anomaly detection**, **maritime communication anomaly detection**, and an **AI-based fusion** of all three into a single risk index, with computer vision applied to **ocean/sea-state conditions** rather than vessel imagery.

Per-pillar real-vs-simulated data honesty (kept from v1.0's principle, re-applied to the new domain):

1. **Rogue wave detection — real data, real physics-based ground truth.** NOAA NDBC buoy records report both significant wave height (Hs) and maximum wave height (Hmax). The internationally accepted rogue-wave criterion (Hmax / Hs ≥ 2.0, the "Draupner criterion") gives a genuine, label-free-yet-principled way to identify rogue-wave events directly from real data — no synthetic labels needed for this pillar.
2. **Geomagnetic anomaly detection — real data, real historical ground truth.** NOAA Space Weather Prediction Center publishes Kp-index and Dst-index time series, plus a public historical record of confirmed geomagnetic storms, which doubles as real evaluation ground truth.
3. **Maritime communication anomaly detection — necessarily simulated.** Real intercepted maritime radio/VHF/satellite-comm traffic is not publicly available (restricted, often encrypted, and ethically off-limits to collect). This pillar is built on a **simulated signal-behavior model** (dropout duration, jamming-like signal degradation, message-frequency irregularity) — explicitly documented as synthetic in the paper, which is intellectually honest and still demonstrates the fusion architecture.
4. **Ocean-condition CV — real imagery, simulated augmentation for rare extreme states.** Real satellite/sea-surface imagery for common sea states; rare extreme states (needed to have image examples correlating with rogue-wave-favorable conditions) are augmented synthetically since real extreme-event imagery is scarce.

This keeps the "real model where feasible, simulated for the rest" principle intact, just reapplied to the approved synopsis domain.

---

## 1. High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         PRESENTATION LAYER                           │
│   Streamlit Dashboard  ("The Watch")  —  Streamlit Cloud             │
│   - Ocean map, risk index, per-pillar timelines, explainability      │
└───────────────────────────────┬────────────────────────────────────┘
                                 │ REST (HTTPS/JSON)
┌───────────────────────────────▼────────────────────────────────────┐
│                          APPLICATION LAYER                           │
│   Flask REST API  —  Render                                          │
│   - Auth (API key) - Request validation - Orchestration - Caching    │
└───────┬───────────────┬───────────────┬───────────────┬────────────┘
        │                │                │                │
┌───────▼──────┐ ┌───────▼──────┐ ┌──────▼───────┐ ┌───────▼────────┐
│ ROGUE WAVE    │ │ GEOMAGNETIC   │ │ COMMUNICATION │ │ OCEAN-CONDITION │
│ ENGINE        │ │ ENGINE        │ │ ANOMALY ENGINE│ │ CV ENGINE       │
│ LSTM-AE +     │ │ LSTM-AE +     │ │ Isolation      │ │ MobileNetV2     │
│ Draupner rule │ │ Isolation     │ │ Forest on      │ │ sea-state       │
│ scoring       │ │ Forest        │ │ simulated       │ │ classifier      │
│               │ │               │ │ signal features│ │                 │
└───────┬──────┘ └───────┬──────┘ └──────┬───────┘ └───────┬────────┘
        └────────────────┴────────────────┴─────────────────┘
                                 │
                        ┌────────▼─────────┐
                        │  FUSION & RISK     │
                        │  INDEX ENGINE       │
                        │  weighted ensemble  │
                        │  + rule overlay      │
                        └────────┬─────────┘
                                 │
┌────────────────────────────────▼───────────────────────────────────┐
│                            DATA LAYER                                 │
│   SQLite (dev) / PostgreSQL (prod-optional)                           │
│   Stations · Wave Readings · Geomagnetic Readings · Comm Signals      │
│   · Sea-State Images · Pillar Scores · Fused Risk Index · Alerts      │
└────────────────────────────────────────────────────────────────────┘
```

Each of the four engines is independent and separately testable/publishable, exactly as the vessel/CV split was in v1.0 — only the domain of each box has changed.

---

## 2. System Block Diagram

```
 ┌───────────────────┐  ┌────────────────────┐  ┌─────────────────────┐
 │ NOAA NDBC Buoy Data │  │ NOAA SWPC Geomag.   │  │ Simulated Maritime   │
 │ (Hs, Hmax, period)  │  │ Data (Kp, Dst,      │  │ Comm Signal Model     │
 │  — real              │  │ magnetometer) —real │  │ (dropout, jamming,    │
 └──────────┬──────────┘  └──────────┬──────────┘  │ msg-freq) — simulated │
            │                         │             └───────────┬──────────┘
 ┌──────────▼──────────┐  ┌──────────▼──────────┐  ┌───────────▼──────────┐
 │ Wave Feature Eng.     │  │ Geomag. Feature Eng.│  │ Comm Feature Eng.     │
 │ Hmax/Hs ratio, Hs      │  │ Kp/Dst deltas,       │  │ dropout duration,      │
 │ trend, period          │  │ rate-of-change        │  │ silence windows,        │
 │ volatility              │  │                       │  │ freq irregularity        │
 └──────────┬──────────┘  └──────────┬──────────┘  └───────────┬──────────┘
            │                         │                          │
 ┌──────────▼──────────┐  ┌──────────▼──────────┐  ┌───────────▼──────────┐
 │ LSTM-AE + Draupner    │  │ LSTM-AE +            │  │ Isolation Forest       │
 │ rule scoring           │  │ Isolation Forest      │  │                        │
 └──────────┬──────────┘  └──────────┬──────────┘  └───────────┬──────────┘
            │  Rogue Wave Score       │ Geomagnetic Score        │ Comm Score
            └────────────┬────────────┴─────────────┬────────────┘
                          │                           │
              ┌───────────▼───────┐        ┌──────────▼──────────┐
              │ Satellite / Sea-    │        │ MobileNetV2 Sea-      │
              │ State Imagery       │───────►│ State Classifier       │
              │ (real + augmented)  │        │ → Sea-State Score      │
              └────────────────────┘        └──────────┬──────────┘
                                                          │
                                              ┌───────────▼──────────┐
                                              │  Fusion & Risk Index   │
                                              │  Engine (weighted)     │
                                              └───────────┬──────────┘
                                                          │
                                              ┌───────────▼──────────┐
                                              │  Explainability layer  │
                                              │  SHAP / recon heatmap  │
                                              │  / Score-CAM            │
                                              └───────────┬──────────┘
                                                          │
                                              ┌───────────▼──────────┐
                                              │   Dashboard / API       │
                                              └────────────────────────┘
```

---

## 3. Data Flow Diagram (Runtime Request)

```
User opens dashboard
   │
   ▼
Streamlit requests /api/stations/active ─────────►  Flask API
   │◄────────── station list + latest fused risk ──────┘
   ▼
User clicks a station  ──► /api/station/{id}/waves
                        ──► /api/station/{id}/geomagnetic
                        ──► /api/station/{id}/comms
   │◄──── three time-series + individual pillar scores ────┘
   ▼
User clicks "Analyze"  ──► /api/analyze/{id}
   │                          │
   │                          ├─► Rogue Wave Engine: LSTM-AE recon + Draupner ratio
   │                          ├─► Geomagnetic Engine: LSTM-AE recon + Isolation Forest
   │                          ├─► Comm Engine: Isolation Forest on simulated features
   │                          ├─► (if sea-state image attached) CV Engine: classify
   │                          ├─► Fusion Engine: combine all pillars → Risk Index
   │                          └─► Explainability: SHAP + recon heatmaps [+ Score-CAM]
   │◄── JSON {risk_index, pillar_breakdown, explanation, alert_level} ──┘
   ▼
Dashboard renders Risk Index gauge, per-pillar timelines, explanation panel,
logs to "Sentinel Log"
```

---

## 4. Frontend Architecture

Unchanged: Streamlit, `st.session_state`-driven, same page-based structure as v1.0. Page content updated to the new domain:

- `Home / Watch` — ocean map of buoy/monitoring stations, colored by fused Risk Index tier, alert ticker sidebar
- `Station Detail` — three synchronized timelines (wave, geomagnetic, comm anomaly scores), sea-state CV panel with Score-CAM overlay, SHAP breakdown per pillar
- `Sentinel Log` — chronological alert feed, filterable by pillar / risk tier / time
- `Model Insights` — aggregate stats for the paper: rogue-wave detection recall against the Draupner-criterion ground truth, geomagnetic storm detection recall against NOAA's historical storm record, comm-anomaly detection rate on simulated injected events, sea-state classifier accuracy

**Aesthetic direction is unchanged** ("The Watch" — deep-navy base, bioluminescent cyan/teal accents, instrument-panel restraint, no gimmicky neon-hacker styling), now applied to ocean/atmospheric data instead of a vessel-tracking map.

---

## 5. Backend Architecture

Unchanged layered Flask structure (`routes/`, `services/`, `models/`, `db/`), singleton model-loading pattern preserved. Blueprint names updated to the new domain: `stations`, `analyze`, `cv`, `alerts` (was `vessels`, `analyze`, `cv`, `alerts`).

---

## 6. AI Pipeline

### 6.1 Rogue Wave Detection
**Input features (per buoy reading):** significant wave height (Hs), maximum wave height (Hmax), Hmax/Hs ratio, dominant wave period, wave-period volatility, Hs rate-of-change.
**Ground truth:** the Draupner/rogue-wave criterion (Hmax/Hs ≥ 2.0) applied directly to real NDBC data — a genuine, physics-based label, not synthetic.
**Model:** LSTM-Autoencoder over rolling wave-state sequences (reconstruction error flags developing rogue-wave-favorable conditions before the ratio threshold is even crossed), cross-checked against the direct rule-based ratio score.

### 6.2 Geomagnetic Anomaly Detection
**Input features:** Kp-index, Dst-index, rate-of-change of each, rolling volatility.
**Ground truth:** NOAA SWPC's public historical geomagnetic storm catalogue — real events, real dates, usable directly for evaluation.
**Model:** LSTM-Autoencoder (sequence-level disturbance detection) + Isolation Forest (point-level spikes), ensembled the same way as the wave pillar.

### 6.3 Maritime Communication Anomaly Detection
**Input features (simulated):** signal-dropout duration, silence-window length, message-frequency deviation from expected baseline, simulated signal-to-noise degradation.
**Why simulated:** no public dataset of real maritime radio/satellite-comm traffic exists for ethical/access reasons — this is stated plainly in the paper's methodology, not disguised.
**Model:** Isolation Forest on the simulated feature set; anomalies represent patterns consistent with jamming, equipment failure, or a vessel deliberately going silent.

### 6.4 Fusion & Risk Index
```
Ocean Sentinel Risk Index =
    w1 · RogueWaveScore + w2 · GeomagneticScore + w3 · CommScore + w4 · SeaStateScore
```
Default weights (tunable, logged for the paper's ablation section): `w1=0.35, w2=0.20, w3=0.20, w4=0.25`. A rule overlay boosts the index when two or more pillars spike concurrently (compounding risk — e.g., a geomagnetic disturbance coinciding with severe sea state is more concerning than either alone).

---

## 7. Computer Vision Pipeline (Ocean Conditions)

**Task:** classify sea-state severity from satellite or sea-surface imagery (e.g., a Beaufort/Douglas-scale-inspired severity tier: calm / moderate / rough / severe / extreme), used as the fourth fusion input rather than vessel identity.

**Model:** MobileNetV2, ImageNet-pretrained, fine-tuned — same transfer-learning pattern as the rest of the portfolio (PoachWatch, malaria project), kept for CPU-inference speed and methodological consistency.

**Dataset:** real satellite/ocean-surface imagery for common sea states (e.g., public Sentinel/MODIS ocean-surface crops or a labeled sea-state Kaggle set); extreme/severe-state examples augmented synthetically (texture/contrast/wave-pattern perturbation) since real extreme-sea-state imagery is rare in public archives — documented explicitly as augmentation, not fabricated ground truth.

**Inference:** single 224×224 crop → softmax over sea-state classes, <200ms on CPU, output feeds directly into the Fusion Engine as `SeaStateScore`.

---

## 8. Explainable AI Strategy

| Pillar | Method | Why |
|---|---|---|
| Rogue Wave (LSTM-AE) | Per-timestep reconstruction heatmap + explicit Hmax/Hs ratio display | Shows both the learned-anomaly signal and the transparent physics rule side by side |
| Geomagnetic (Isolation Forest) | SHAP (TreeExplainer) | Per-feature contribution (which of Kp/Dst/rate-of-change drove the flag) |
| Communication (Isolation Forest) | SHAP (TreeExplainer) | Same rationale, applied to simulated comm features |
| Sea-State CV | Score-CAM | Gradient-free, reused from FetalGuard-AI, avoids prior backward-hook issues on this stack |
| Fusion layer | Weighted contribution breakdown | Transparent by construction — arithmetic, not a black-box meta-model |

---

## 9. Database Schema

```
stations
  id (PK) | station_code | name | lat | lon | type (buoy/geomag/combined)
  | first_seen | last_seen

wave_readings
  id (PK) | station_id (FK) | timestamp | hs | hmax | dominant_period
  | hmax_hs_ratio

geomagnetic_readings
  id (PK) | station_id (FK) | timestamp | kp_index | dst_index

comm_signals            -- simulated
  id (PK) | station_id (FK) | timestamp | dropout_duration_s
  | silence_window_s | msg_freq_deviation | is_simulated (bool, always true)

sea_state_images
  id (PK) | station_id (FK) | image_path | captured_at | is_augmented (bool)

cv_classifications
  id (PK) | image_id (FK) | predicted_sea_state | confidence | scorecam_path

pillar_scores
  id (PK) | station_id (FK) | timestamp | pillar (enum: wave/geomag/comm/seastate)
  | score | model_version

fused_risk_index
  id (PK) | station_id (FK) | timestamp | risk_index | pillar_breakdown_json

alerts
  id (PK) | station_id (FK) | triggered_at | risk_tier | risk_index
  | explanation_json | acknowledged (bool)

evaluation_ground_truth   -- evaluation-only, never read at inference
  id (PK) | station_id (FK) | pillar | event_type | event_at | source (real/simulated)
```

`evaluation_ground_truth` holds both the real Draupner-criterion rogue-wave events, the real NOAA storm catalogue entries, and the simulated comm-anomaly injection log — all clearly tagged by `source`, kept out of the live inference path, same separation principle as v1.0.

---

## 10. REST API Specification

```
GET   /api/stations/active                  → list of stations + latest fused risk tier
GET   /api/station/{id}/waves                → wave reading history + rogue-wave score timeline
GET   /api/station/{id}/geomagnetic          → geomagnetic reading history + score timeline
GET   /api/station/{id}/comms                → simulated comm signal history + score timeline
POST  /api/analyze/{id}                      → recompute fused Risk Index, returns explanation
POST  /api/cv/seastate/classify              → multipart image upload → sea-state class + Score-CAM
GET   /api/alerts?tier=&since=               → filtered alert feed
POST  /api/alerts/{id}/acknowledge           → mark alert reviewed
GET   /api/model/metrics                     → eval metrics for "Model Insights" page
```

Auth (`X-API-Key`), error format, and response conventions unchanged from v1.0.

---

## 11. Folder Structure

Structure unchanged; file names updated to the new domain.

```
ocean-sentinel/
├── backend/
│   ├── app.py
│   ├── routes/
│   │   ├── stations.py
│   │   ├── analyze.py
│   │   ├── cv.py
│   │   └── alerts.py
│   ├── services/
│   │   ├── feature_engineering.py
│   │   ├── fusion.py
│   │   └── explainability.py
│   ├── models/
│   │   ├── rogue_wave_lstm_ae.py
│   │   ├── geomagnetic_lstm_ae.py
│   │   ├── comm_isolation_forest.py
│   │   └── seastate_cv_classifier.py
│   ├── db/
│   │   ├── models.py
│   │   └── session.py
│   └── requirements.txt
├── frontend/
│   ├── Home.py
│   ├── pages/
│   │   ├── 1_Station_Detail.py
│   │   ├── 2_Sentinel_Log.py
│   │   └── 3_Model_Insights.py
│   └── requirements.txt
├── ml/
│   ├── train_rogue_wave_model.py
│   ├── train_geomagnetic_model.py
│   ├── train_comm_anomaly_model.py       -- trains on simulated data
│   ├── simulate_comm_signals.py           -- generates the simulated comm dataset
│   ├── train_seastate_cv_classifier.py
│   ├── augment_extreme_seastate.py        -- synthetic augmentation for rare states
│   └── evaluate.py
├── data/
│   ├── raw/            (gitignored - real NDBC + NOAA SWPC + satellite imagery)
│   ├── simulated/       (gitignored - generated comm signal data)
│   ├── processed/
│   └── artifacts/       (saved model weights)
├── notebooks/           (EDA + eval for paper figures)
├── tests/
├── docs/
│   └── OceanSentinel_SDD.md   (this file)
└── README.md
```

---

## 12. Dataset Strategy

| Data | Source | Real or Simulated | Use |
|---|---|---|---|
| Buoy wave data (Hs, Hmax, period) | NOAA National Data Buoy Center (NDBC), public | **Real** | Rogue wave model training + ground truth (Draupner ratio) |
| Geomagnetic indices (Kp, Dst) | NOAA Space Weather Prediction Center, public | **Real** | Geomagnetic model training + ground truth (storm catalogue) |
| Maritime communication signal behavior | None public exists | **Simulated** | Comm anomaly model training + evaluation |
| Satellite/sea-surface imagery | Public satellite ocean imagery (Sentinel/MODIS-derived crops) or labeled sea-state datasets | **Real** (common states) | Sea-state CV classifier training |
| Extreme sea-state imagery | Synthetic augmentation of real imagery | **Simulated** | Filling the rare-extreme-state gap in the CV training set |

Every simulated component is generated by a documented, seeded script (`simulate_comm_signals.py`, `augment_extreme_seastate.py`) so the methodology is fully reproducible and transparently labeled in the paper — not presented as observed data.

---

## 13. ML Model Selection & Justification

| Pillar | Model | Why chosen | Alternatives rejected |
|---|---|---|---|
| Rogue Wave | LSTM-Autoencoder + Draupner rule scoring | Combines a learned early-warning signal with an accepted physical criterion, giving both ML novelty and a hard, defensible ground truth | Pure rule-based threshold alone — rejected: no ML contribution, no early-warning capability before the ratio is crossed |
| Geomagnetic | LSTM-Autoencoder + Isolation Forest | Sequence model catches developing storms, point model catches sudden spikes; real historical storm catalogue gives genuine evaluation | Simple threshold on Kp alone — rejected: standard practice already, no research contribution |
| Communication | Isolation Forest | Fast, explainable, appropriate for a feature set that is deliberately simulated and doesn't need sequence modeling | LSTM-AE — rejected: would overstate the sophistication of a simulated-only pillar |
| Fusion | Weighted ensemble + rule overlay | Fully transparent, tunable, no dependency on labeled fusion-level data (which doesn't exist) | Learned meta-classifier — rejected: same reasoning as v1.0, no labeled fusion data available |

---

## 14. Computer Vision Model Selection & Justification

| Model | Why chosen | Alternatives rejected |
|---|---|---|
| MobileNetV2 (transfer learning) | CPU-inference friendly, proven pattern across the portfolio, small enough for free-tier deployment, sufficient for sea-state severity classification | ResNet50 — rejected: too heavy for the CPU-only inference budget; EfficientNet — viable but no track record on this stack |

---

## 15. Deployment Architecture

Unchanged from v1.0:
```
GitHub repo (nattyix/OceanSentinel)
        │
        ├── backend/  ──► Render (Flask API, free tier, gunicorn)
        │                  - model weights loaded from /data/artifacts at boot
        │                  - health check endpoint for Render uptime
        │
        └── frontend/ ──► Streamlit Community Cloud
                           - calls backend via HTTPS, backend URL in st.secrets
```

---

## 16. Security Considerations

Unchanged from v1.0 (API key auth, image upload allowlist + size cap, CORS restricted to the deployed frontend origin, rate limiting on compute-heavy endpoints). No PII is involved — buoy, geomagnetic, and simulated comm data carry no personal data.

---

## 17. Performance Optimization

Unchanged from v1.0: models loaded once at startup and kept resident; feature-engineering results cached per station per time-window; CV inference capped at 224×224/batch-1; map rendering clustered beyond a station-count threshold; SQLite indexed on `station_id` + `timestamp`.

---

## 18. Testing Strategy

Unchanged structure, updated targets:
- **Unit tests:** wave/geomagnetic/comm feature engineering functions, fusion scoring math, API route contracts
- **Model tests:** LSTM-AE reconstruction sanity checks on held-out normal wave/geomagnetic data; recall against the real Draupner-criterion events and the real NOAA storm catalogue; recall against simulated injected comm anomalies
- **CV tests:** sea-state classifier accuracy on held-out test split; Score-CAM output sanity check
- **Integration tests:** end-to-end `/api/analyze/{id}` against a seeded test SQLite DB covering all four pillars
- **CI:** GitHub Actions pytest suite on push, using saved small test-fixture weights (no retraining in CI)

---

## 19. UI Wireframes (described)

**Watch (home) screen:**
```
┌─────────────────────────────────────────────────────────┐
│  OCEAN SENTINEL          [risk filter ▾]   [● live]      │
├───────────────────────────────┬───────────────────────────┤
│                                 │  SENTINEL LOG              │
│      [ OCEAN MAP VIEW ]        │  ── 14:02  Buoy 46042  ⚠   │
│  station dots colored by        │  ── 13:47  Kp spike     ⚠⚠  │
│  fused risk tier: teal=low,     │  ── 13:20  Comm dropout ⚠⚠⚠│
│  amber=med, red=high            │  ...                        │
└───────────────────────────────┴───────────────────────────┘
```

**Station Detail drawer:**
```
┌─────────────────────────────────────────────┐
│  Buoy 46042 · Pacific NW      Risk Index: 0.71│
├───────────────────────────────────────────────┤
│  [ wave timeline ]  [ geomag timeline ]        │
│  [ comm timeline ]  [ sea-state image + CAM ]  │
│                                                 │
│  Rogue wave: Hmax/Hs = 2.1 ⚠  SHAP breakdown   │
│  Geomag: Kp=7 (storm) ⚠  SHAP breakdown        │
│  Comm: 4min dropout (simulated) ⚠              │
│  Sea-state CV: "severe" 0.83 confidence         │
└─────────────────────────────────────────────┘
```

Visual language unchanged from v1.0 — dark, restrained, instrument-panel aesthetic — now displaying atmospheric/oceanic pillar data instead of vessel tracks.

---

## 20. Development Roadmap

| Milestone | Deliverable |
|---|---|
| **M0 — Setup** | Repo scaffold, folder structure, env config, DB schema migration |
| **M1 — Data** | NDBC wave data + NOAA SWPC geomagnetic data pulled and cleaned; comm-signal simulator built; sea-state imagery collected |
| **M2 — Rogue Wave Engine** | Feature engineering, Draupner-ratio ground truth pipeline, LSTM-AE trained on real buoy data |
| **M3 — Geomagnetic Engine** | Feature engineering, LSTM-AE + Isolation Forest trained on real SWPC data, validated against real storm catalogue |
| **M4 — Communication Engine** | Simulated signal dataset finalized, Isolation Forest trained, injected-anomaly evaluation harness |
| **M5 — Sea-State CV Pipeline** | MobileNetV2 classifier trained on real + augmented imagery, Score-CAM wired up |
| **M6 — Fusion & Explainability** | Weighted Risk Index engine, SHAP integration across pillars, compounding-risk rule overlay |
| **M7 — Backend API** | Flask routes, DB integration, API key auth, deployed to Render |
| **M8 — Frontend Dashboard** | Streamlit "Watch" build-out (map, station detail, Sentinel Log, Model Insights), deployed to Streamlit Cloud |
| **M9 — Paper** | Methodology write-up (explicit real-vs-simulated disclosure per pillar), results figures from Model Insights page, IEEE formatting |

---

*End of Software Design Document v2.0. Domain fully realigned to the approved Ocean Sentinel synopsis; architecture, folder structure, testing, deployment, and modular design carried over unchanged from v1.0. No implementation code has been written.*
