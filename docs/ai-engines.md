# Ocean Sentinel — AI Intelligence Layer (Sprint 3)

Four independent AI engines, a shared model registry, and REST inference endpoints
with SHAP/Grad-CAM explainability. No fusion yet — that's Sprint 4.

## Real vs. Preliminary — read this first

Every trained model's metadata carries an `is_preliminary` flag and a human-readable
note explaining exactly what's incomplete, surfaced all the way to the API response
and the frontend. Three real, structural findings from this sprint's build:

1. **Wave rogue-wave ground truth**: NOAA's standard meteorological product (what you
   downloaded) does not include per-record max wave height (Hmax), so the Draupner
   criterion (Hmax/Hs ≥ 2.0) from the original SDD cannot be computed from it. The wave
   engine instead evaluates against a statistical extreme-value proxy (local rolling
   z-score ≥ 3) — physically motivated, honestly computable, clearly documented as a
   proxy rather than the real criterion.
2. **Geomagnetic Kp-index**: the current EMAG2-grid-based fixture data has a **constant**
   Kp value (it's a static spatial sample, not a real SWPC time series), so
   storm-detection evaluation against the real Kp-storm scale is structurally
   meaningless until real time-varying Kp/Dst data is ingested. The pipeline runs
   correctly and is flagged `is_preliminary=True` with this exact reason.
3. **Communication** is the strongest case: the simulator's own injection log is
   **exact** ground truth (not a proxy), and data volume is unlimited (simulated), so
   this engine is never flagged preliminary.

## Architecture

```
Raw data (real NDBC / DB / simulator / real images)
        │
        ▼
ml/{engine}/dataset.py   — load, clean, feature-engineer, label (ground truth)
        │
        ▼
ml/{engine}/model.py     — model definitions (torch or sklearn)
        │
        ▼
ml/{engine}/train.py     — train candidates, evaluate, compare, auto-select best,
                             save via ml/shared/registry.py
        │
        ▼
models/artifacts/{engine}/{version}/   — model files + metadata.json + training_report.json
models/artifacts/{engine}/latest.json  — pointer to the active version
        │
        ▼
app/services/inference/model_loader.py — loads 'latest' once at process start, cached
        │
        ▼
app/services/inference/{engine}_engine.py — predict() -> full response contract
        │
        ▼
POST /api/v1/predict/{wave,magnetic,network,cv}
```

## Engine 1 — Wave Intelligence

- **Input**: wave height, period, wind speed, pressure, plus engineered rolling
  mean/std, wave energy, pressure/wind trend (reused from Sprint 2's feature pipeline).
- **Models compared**: Isolation Forest vs. LSTM-Autoencoder (sequence window=12).
  Both trained, both saved; the better F1 on the held-out test split is marked "best"
  and used for inference — `metadata.model_class` records which.
- **Evaluation**: precision/recall/F1/ROC-AUC against the statistical-extreme-value
  proxy label (see above).
- **Explainability**: SHAP (TreeExplainer) on Isolation Forest; reconstruction error
  is the natural per-timestep signal for the LSTM-AE.

## Engine 2 — Computer Vision

- **Input**: sea-state image (JPEG/PNG upload).
- **Classes**: **4** Beaufort wind-force-scale sea states (`beaufort_1`–`beaufort_4`)
  — adjusted from the SDD's original 5-class sketch (calm/moderate/rough/severe/extreme)
  to match the real, available ground truth in the MU-SSiD dataset rather than
  force-fitting a 5th class with no labeled data.
- **Model**: MobileNetV2, ImageNet-pretrained, frozen backbone + fine-tuned classifier
  head — consistent with the rest of the portfolio (PoachWatch, the malaria project)
  and the SDD's CPU-inference justification (§14). EfficientNet/ResNet50/ViT were not
  added as comparators, since the SDD already selected against them for this exact
  constraint and the Sprint 3 brief says not to redesign the architecture.
- **Explainability**: Grad-CAM (gradient-weighted class activation mapping) on the
  last convolutional block. Real bug found and fixed during development: Grad-CAM's
  backward hook never fires against a frozen backbone unless the *input* tensor
  explicitly has `requires_grad=True` — frozen params alone break the autograd graph.
- **Evaluation**: accuracy, macro precision/recall/F1, macro ROC-AUC (one-vs-rest),
  full confusion matrix.

## Engine 3 — Geomagnetic Intelligence

- **Input**: magnetic intensity, anomaly, Kp index, plus engineered deviation score,
  Kp rate-of-change, rolling mean intensity.
- **Models compared**: Isolation Forest vs. One-Class SVM.
- **Evaluation ground truth**: NOAA's real, standard Kp-index storm scale (Kp≥5 minor,
  Kp≥7 severe) — a genuine, citable criterion, not invented for this project. Currently
  **not meaningfully exercisable** against the fixture data (see "Real vs. Preliminary"
  above) until real time-varying Kp/Dst ingestion happens.
- **Output**: risk tier (normal/warning/critical), not just a raw anomaly score.

## Engine 4 — Communication Intelligence

- **Input**: latency, packet loss, signal strength, dropout duration, plus engineered
  reliability score and rolling dropout rate.
- **Models compared**: Isolation Forest (unsupervised) vs. Random Forest (supervised —
  possible here because the simulator provides exact labels, unlike the other three
  engines).
- **Output**: communication health score, failure probability.
- Data volume is never a constraint — `ml/communication/dataset.py` generates as many
  rows as requested directly from the Sprint 2 simulator.

## Model Registry

`ml/shared/registry.py` — versioned, timestamp-based (`YYYYMMDD-HHMMSS`), explicit
`set_latest()` call required after training succeeds (a bad run never silently becomes
the served version). Every version's directory contains the model file(s), a fitted
scaler where applicable, `metadata.json` (feature names, hyperparameters, seed, dataset
summary, preliminary flag/note), and `training_report.json` (comparison table, curves,
confusion matrix).

## Explainable AI

| Engine | Method | Notes |
|---|---|---|
| Wave | SHAP (TreeExplainer) | Background = zero-vector (mean of StandardScaler-transformed training distribution) — using the query point as its own background was a real bug caught during endpoint testing (trivially zero contribution) |
| Geomagnetic | SHAP (TreeExplainer) | Same background-sample fix applies |
| Communication | SHAP (TreeExplainer) | Random Forest's SHAP output has a per-class dimension Isolation Forest's doesn't — another real bug caught and fixed (`ml/shared/explainability.py`) |
| CV | Grad-CAM | Base64 PNG overlay returned directly in the API response |

## API Reference

```
POST /api/v1/predict/wave       { wave_height_m, dominant_wave_period_s, wind_speed_mps,
                                   atmospheric_pressure_hpa, wave_height_rolling_mean_m,
                                   wave_height_rolling_std_m, wave_energy,
                                   pressure_trend_hpa_per_hr, wind_trend_mps_per_hr }
                                 -> isAnomaly, anomalyScore, confidence, topContributingFeatures,
                                    processingTimeMs, modelVersion, isPreliminary, preliminaryNote

POST /api/v1/predict/magnetic   { magnetic_intensity_nt, magnetic_anomaly_nt, kp_index,
                                   magnetic_deviation_score, kp_rate_of_change,
                                   intensity_rolling_mean_nt }
                                 -> riskTier, anomalyScore, confidence, topContributingFeatures, ...

POST /api/v1/predict/network    { latency_ms, packet_loss_pct, signal_strength_dbm,
                                   dropout_duration_s, reliability_score, rolling_dropout_rate }
                                 -> healthScore, failureProbability, confidence,
                                    topContributingFeatures, ...

POST /api/v1/predict/cv         multipart/form-data: file=<image>
                                 -> predictedClass, probabilityDistribution,
                                    gradcamHeatmapBase64, confidence, ...

GET  /api/v1/model-insights            training report + metadata for every engine
GET  /api/v1/model-insights/{engine}   training report + metadata for one engine
```

Every `/predict/*` endpoint returns `503 service_unavailable` if that engine hasn't
been trained yet (`ModelNotTrainedError`), with a message telling you exactly which
`python -m ml.{engine}.train` command to run.

## Training Commands

```bash
cd backend
python -m ml.wave.train                    # reads datasets/raw/wave/*.txt
python -m ml.geomagnetic.train              # reads from Postgres (needs Sprint 2 data ingested)
python -m ml.communication.train            # generates its own data, no prerequisites
python -m ml.cv.train                       # reads datasets/raw/images/224x224/224x224/
```

## Testing

- `tests/ml/test_*_dataset.py` — pure dataset/labeling functions, no training required
- `tests/ml/test_registry.py` — versioning/metadata roundtrip, isolated tmp registry
- `tests/ml/test_training_pipelines.py` — real (tiny, fast) end-to-end training runs
- `tests/ml/test_inference.py` — train into an isolated registry, then run real predictions
- `tests/test_predict_api.py` — full HTTP layer, including the untrained-model 503 path
  and malformed-input 422 path

Two real bugs were caught specifically by this test suite during development (not
found by manual testing first): a self-referential z-score in the wave ground-truth
labeler, and a zero-variance-baseline division producing false negatives — both fixed
in `ml/wave/dataset.py`, both covered by regression tests now.

**Gap**: geomagnetic training isn't covered by an automated pipeline test (it requires
a live Postgres session with Sprint 2 data, not just fixture files) — verified manually
during development instead. Worth adding a DB-backed CI tier later.

## Known Limitations / Remaining Work Before Sprint 4

1. Wave and CV models need retraining on your **real** downloaded data (5 years of
   NDBC history, the full MU-SSiD image set) — everything shipped here was verified
   with small fixture/synthetic data for pipeline correctness, not final accuracy.
2. Geomagnetic needs real time-varying Kp/Dst ingestion (NOAA SWPC) before its
   evaluation is meaningful at all — the EMAG2 static grid alone can't support it.
3. No ONNX export yet (Sprint 3 listed it as optional "if beneficial" — deferred since
   nothing in the current deployment path needs it yet).
4. GPU support is automatic (`torch.cuda.is_available()` checked at train time) but
   untested on real GPU hardware — this sandbox and the dev machine are both CPU-only.
