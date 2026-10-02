<div align="center">

# 🌊 Ocean Sentinel

### Multi-modal, explainable AI for maritime risk monitoring

*Wave · Geomagnetic · Communication · Sea-state Vision → one fused, explainable risk index*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![ESP32](https://img.shields.io/badge/Edge-ESP32-E7352C)
![License](https://img.shields.io/badge/License-MIT-green)

<img src="docs/assets/screens/watch_dashboard.png" width="92%" alt="The Watch dashboard"/>

</div>

---

## ✨ What is Ocean Sentinel?

Sea state, geomagnetic disturbance, communication-link health and vessel motion are usually watched in separate tools. **Ocean Sentinel** trains four independent AI engines, fuses them into a single **five-tier risk index** (SAFE → CRITICAL), and explains every prediction with **SHAP** and **Grad-CAM**. It ships as a FastAPI + PostgreSQL backend, a React mission-control dashboard, and an **ESP32** sensor/alert node.

> ⚠️ **Research prototype.** The risk index has not been validated against real incident data. See [Honest results](#-honest-results--limitations).

## 🧭 Highlights

| | |
|---|---|
| 🌊 **Wave AI** | NOAA NDBC 46042 buoy data → Isolation Forest (+ LSTM-AE baseline) |
| 🧲 **Geomagnetic AI** | INTERMAGNET BOU 2023 (1-min) + NOAA Kp storm labels → One-Class SVM / Isolation Forest |
| 📡 **Communication AI** | Labelled simulator (dropout, jamming-like, frequency irregularity) → Random Forest |
| 📷 **Computer Vision** | MU-SSiD sea images → MobileNetV2, 4 Beaufort classes, Grad-CAM |
| 🧩 **Fusion** | Confidence-weighted risk, graceful degradation, 5 tiers, audit trail (Sentinel Log) |
| 🔌 **Hardware** | ESP32 + MPU-6050 + magnetometer, SAFE/WARN/CRITICAL LEDs + buzzer |

## 🏗️ Architecture

<img src="docs/assets/figures/fig_architecture.png" width="95%" alt="Architecture"/>

```mermaid
flowchart LR
  A[NOAA NDBC 46042] --> W[Wave AI]
  B[INTERMAGNET BOU + Kp] --> G[Geomagnetic AI]
  C[Comm simulator] --> M[Communication AI]
  D[MU-SSiD images] --> V[Vision AI]
  W & G & M & V --> F{{Fusion engine}}
  E[ESP32 node] --> F
  F --> DB[(PostgreSQL)]
  F --> UI[React dashboard]
  F --> AL[Alert command → LEDs / buzzer]
```

Fusion: `R = Σ wᵢ·cᵢ·rᵢ / Σ wᵢ·cᵢ` with base weights wave 0.35 · geomagnetic 0.20 · communication 0.20 · CV 0.25. Unavailable modules are dropped and weights renormalised.

## 🔬 Training protocol (all engines)

<img src="docs/assets/figures/fig_methodology.png" width="95%" alt="Methodology"/>

Chronological splits · train-only scaling · model/threshold chosen on **validation only** · single frozen **test** evaluation · versioned registry with a `training_report.json` per run.

## 📊 Honest results & limitations

| Engine | Data (train / val / test) | Deployed model | Test result |
|---|---|---|---|
| 📷 Vision | 72,000 / 24,000 / 4,800 | MobileNetV2 | **Acc 80.75%**, macro-F1 80.90%, ROC-AUC 0.957 |
| 📡 Communication *(simulated)* | 13,997 / 2,999 / 3,000 | Random Forest | P 1.00, R 0.966, **F1 0.983** |
| 🧲 Geomagnetic | 333,869 / 71,543 / 71,544 | One-Class SVM | R 0.84, P 0.07, F1 0.13, AUC 0.84 (Isolation Forest: F1 0.22, AUC 0.90) |
| 🌊 Wave | 8,803 / 1,886 / 1,887 | Isolation Forest | AUC 0.54 (≈ chance), F1 0.08 |

- Vision is the strongest, most credible engine; its main confusion is **Beaufort 2 ↔ 3** (674 of 936 errors).
- Communication results reflect the **simulator distribution**, not real links.
- Wave labels are a statistical proxy; treat Wave AI as a baseline.
- Geomagnetic model selection by validation F1 did not hold on test.

<table>
<tr>
<td><img src="docs/assets/figures/fig_cv_confusion.png" alt="CV confusion"/></td>
<td><img src="docs/assets/figures/fig_cv_curves.png" alt="CV curves"/></td>
</tr>
</table>

## 🖥️ Dashboard tour

| Mission Control | Fusion Intelligence |
|---|---|
| <img src="docs/assets/screens/mission_control.png"/> | <img src="docs/assets/screens/fusion_triptych.png"/> |
| **Vision + Grad-CAM** | **Sentinel Log** |
| <img src="docs/assets/screens/cv_gradcam.png"/> | <img src="docs/assets/screens/sentinel_log.png"/> |
| **Vessel telemetry** | **Communication module** |
| <img src="docs/assets/screens/vessel_telemetry.png"/> | <img src="docs/assets/screens/communication_module.png"/> |

## 🚀 Quick start

**Docker (recommended)**
```bash
git clone https://github.com/LimnishaChangkakati/Ocean-Sentinel-FINAL.git
cd Ocean-Sentinel-FINAL
git checkout integration/latest-ocean-sentinel   # latest UI + auto-inference
cp backend/.env.example backend/.env             # if present; set your values
docker compose up --build
```
- Dashboard → http://localhost:5173
- API docs → http://localhost:8000/api/v1/docs

**Local dev**
```bash
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
uvicorn app.main:app --reload
# new terminal
cd frontend && npm install && npm run dev
```
`./start_ocean_sentinel.sh` starts backend, frontend and voice alerts, and detects a connected ESP32 (integration branch).

**Tests:** `cd backend && pytest -q`

## 📁 Repository layout

```
backend/     FastAPI app, services, ML training code (ml/wave|geomagnetic|communication|cv)
frontend/    React + TypeScript dashboard
models/      versioned artifacts + training_report.json per engine
hardware/    ESP32 firmware and alert node
datasets/    data organisation and fixtures
docs/        handbook, figures, screenshots
tests/       integration tests
```

## 🌿 Branches

| Branch | Purpose |
|---|---|
| `main` | Stable baseline with trained model artifacts |
| `integration/latest-ocean-sentinel` | Latest dashboard, Sentinel Log, Stations, telemetry, auto-inference, handbook |

## 📚 Data sources

- NOAA National Data Buoy Center, Station 46042 (Monterey)
- INTERMAGNET / BGS HAPI; NOAA SWPC Kp
- MU-SSiD sea-state images — Umair et al., *Symmetry* 2022, https://doi.org/10.3390/sym14071487
- Communication data: generated by the project's simulator (synthetic)

## 🔭 Roadmap

- [ ] Real wave-hazard labels and multi-station data
- [ ] Multi-year geomagnetic training, storm-level metrics
- [ ] CV calibration study and ordinal-loss ablation
- [ ] Learned fusion weights
- [ ] Sea trials of the ESP32 node

## 👥 Authors & Licence

- NATALIA MATHEWS
- PREMA MALIPATIL
- LIMNISHA CHANGKAKATI

Released under the [MIT License](LICENSE).
