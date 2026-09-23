# Ocean Sentinel — Fusion Intelligence Engine (Sprint 4)

Combines the four Sprint 3 AI engines into one explainable maritime risk assessment.

## 1. Fusion Architecture

```
FusionPredictRequest (wave / geomagnetic / communication sensor values, optional CV image)
        │
        ▼
Orchestrator (app/services/fusion/orchestrator.py)
        │
        ├──► Wave Engine ──────────┐
        ├──► Geomagnetic Engine ───┤
        ├──► Communication Engine ─┼──► Normalization (per-engine risk_score + confidence)
        └──► CV Engine ────────────┘         (app/services/fusion/normalization.py)
                                              │
                                              ▼
                              Fusion Engine — Weighted Confidence Fusion
                                    (app/services/fusion/engine.py)
                                              │
                                              ▼
                              Risk Aggregator — 0-1 score → SAFE..CRITICAL
                                  (app/services/fusion/risk_aggregator.py)
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    ▼                         ▼                         ▼
          Explanation Generator      Recommendation Engine      Timeline Projector
        (app/services/fusion/       (app/services/fusion/     (app/services/fusion/
           explanation.py)             recommendation.py)          timeline.py)
                    │                         │                         │
                    └─────────────────────────┼─────────────────────────┘
                                              ▼
                                        FusionResult
                                              │
                                              ▼
                              History Logger → fusion_results table
                                  (app/services/fusion/history.py)
```

Every sub-service is a separate, independently-testable module — `tests/fusion/` tests each
one in isolation before the orchestrator test exercises them together.

## 2. Fusion Strategy: Weighted Confidence Fusion

Evaluated against every alternative the Sprint 4 brief listed:

| Strategy | Why not chosen |
|---|---|
| Meta-learner / Stacking ensemble | Requires labeled fusion-level training data (real examples of "these four outputs together = this actual outcome") — doesn't exist, can't be honestly fabricated |
| Bayesian fusion | Needs calibrated, comparable probability estimates across engines with very different confidence semantics (SHAP-derived anomaly scores vs. softmax probabilities) — treating them as equivalent Bayesian evidence would be statistically unjustified without real calibration work |
| Fuzzy logic | A legitimate option, but adds a full new paradigm (membership functions, rule bases) for marginal interpretability gain over weighted fusion |
| Voting ensemble | Discards confidence information entirely — too coarse for a 5-tier continuous risk output |
| **Weighted Confidence Fusion** | **Chosen.** No training data required, fully interpretable (every contribution percentage traces to a real engine output), robust to missing/degraded modules (weights renormalize automatically), complexity proportional to what's defensible under examination |

**Formula:**
```
effective_weight_i = base_weight_i × confidence_i   (per available module)
risk_score = Σ(effective_weight_i × risk_score_i) / Σ(effective_weight_i)
```

Base weights (`app/services/fusion/engine.py::BASE_WEIGHTS`) are carried over unchanged from
the SDD's original Ocean Sentinel Risk Index (§6.4): wave=0.35, geomagnetic=0.20,
communication=0.20, CV/sea-state=0.25.

A module reporting zero confidence contributes zero regardless of its base weight. An
unavailable module (missing input, untrained model, invalid data) is excluded entirely and
the remaining weights renormalize via the division — no special-casing required, verified in
`tests/fusion/test_engine.py`.

## 3. Decision Flow

1. **Risk aggregation** (`risk_aggregator.py`): explicit, documented thresholds map the
   continuous 0-1 score to SAFE/LOW/MODERATE/HIGH/CRITICAL — not learned, since (as with the
   fusion weights) no labeled data exists to learn them from.
2. **Explanation generation** (`explanation.py`): every reasoning sentence is built directly
   from a real engine's `raw_summary`, never templated independently of what the models
   actually said.
3. **Recommendation generation** (`recommendation.py`): a transparent rule table mapping
   (risk tier + which specific modules are elevated) → operator action, each recommendation
   explicitly listing which module(s) triggered it (`linked_evidence`).
4. **Timeline projection** (`timeline.py`): see the honesty note below — a documented
   heuristic, not a trained forecast.

## 4. Recommendation Logic

| Condition | Recommendation | Priority |
|---|---|---|
| HIGH/CRITICAL risk + wave or CV elevated | Avoid current route | urgent |
| Wave risk ≥ 0.6 | Monitor wave conditions | advisory |
| Communication risk ≥ 0.6 | Increase communication checks | advisory |
| Geomagnetic risk ≥ 0.6 | Verify navigation instruments | advisory |
| Overall risk = CRITICAL | Issue warning to nearby vessels | urgent |
| Any module unavailable | Restore sensor input for: [modules] | info |
| None of the above | Continue normal operations | info |

## 5. Honesty Note: The Risk Timeline Is Not a Trained Forecast

None of the four Sprint 3 engines perform time-series forecasting — the wave engine is an
anomaly detector (LSTM-Autoencoder / Isolation Forest), not a predictor of future wave
states, and the same is true for the other three. The Sprint 4 brief asks for predictions at
30min/1h/6h/24h horizons, so `timeline.py` provides one — but as an explicitly documented
heuristic (persistence with confidence decaying and risk regressing toward a neutral
baseline the further out the projection goes), not a trained temporal forecast. This is
intentionally conservative rather than fabricating false precision. Real time-series
forecasting (e.g. a trained LSTM predicting future wave height, per the SDD's original
suggestion) is documented future work.

## 6. Database

New table: `fusion_results` (migration `0215463e907a`). One denormalized row per
`POST /fusion/predict` call — recommendations, contributing factors, module details, and
the timeline are stored as JSON columns rather than fully normalized into separate tables,
since fusion results are always read as one complete unit (never queried by individual
recommendation text, for example), so further normalization would add join complexity with
no real query benefit.

## 7. REST API

```
POST /api/v1/fusion/predict       Run fusion on supplied sensor values (all fields optional —
                                    a missing module degrades gracefully, not an error)
GET  /api/v1/fusion/latest         Most recent fusion result (404 if none yet)
GET  /api/v1/fusion/history        Recent fusion results, ?limit= (default 50)
GET  /api/v1/fusion/explanation    Reasoning + contributing factors for the latest result
```

`FusionPredictRequest` fields: `wave`, `geomagnetic`, `communication` (each an object
matching that engine's Sprint 3 request schema) and `cv_image_base64` (base64-encoded image
bytes). Any field can be omitted or null.

## 8. Performance

Measured against a local Postgres instance with all four engines' latest trained models
loaded (Isolation Forest / Random Forest / One-Class SVM / MobileNetV2):

| Metric | Result |
|---|---|
| Fusion latency (3 tabular modules, SHAP explainability included) | **1.35 – 1.95s** per call |
| Empty request (all modules unavailable) | **<1ms** — no model inference needed |
| Bottleneck | SHAP `TreeExplainer` computation across 3 modules, not the fusion math itself (which is sub-millisecond) |

SHAP explainability is the dominant cost, not the fusion algorithm. If demo latency matters,
the fastest lever is reducing SHAP's background-sample computation (currently a single
zero-vector — already minimal) or caching per-model SHAP explainer objects across requests
rather than reconstructing them per call — noted as a real optimization opportunity, not yet
implemented given the Sprint 4 timeline.

## 9. Testing

`tests/fusion/` — 25 tests covering:
- Core fusion math (all-available, single-module, zero-confidence, conflicting predictions)
- Risk tier boundary conditions
- Recommendation rules (every risk/module combination)
- Timeline heuristic behavior (confidence decay, regression-to-baseline in both directions)
- Orchestrator edge cases: **untrained models**, **invalid/malformed input**, **missing
  modules**, **extreme all-critical scenario** — all confirmed to degrade gracefully rather
  than crash

`tests/test_fusion_api.py` — 8 tests at the HTTP layer: empty request, history persistence,
404-before-first-prediction, limit parameter, malformed JSON field.

## 10. Known Limitations / Remaining Work Before Sprint 5

1. **Risk timeline is a heuristic, not a trained forecast** (see §5) — the clearest
   deferred-work item.
2. **Fusion weights and risk thresholds are fixed, not learned** — appropriate given no
   labeled fusion-level data exists, but worth real calibration if such data is ever
   collected.
3. **SHAP computation dominates latency** (§8) — real but non-blocking optimization
   opportunity.
4. **Geomagnetic module still flagged preliminary** — carried over unchanged from Sprint 3;
   fusion correctly reduces that module's effective weight via its low confidence, but real
   SWPC Kp/Dst ingestion is still the actual fix.
5. Sprint 5 will build the immersive visualization layer (3D globe, animated ocean, weather
   overlays, ship tracking) on top of this fusion output — explicitly out of scope here per
   the Sprint 4 brief.

## 11. Demo-Form Consistency Fix (post-Sprint-4)

The Fusion Dashboard's simplified input form only exposes 2 of each module's underlying
fields (e.g. wave height + wind speed, out of 9 total wave features). Editing only those two
while the rest silently stay at calm defaults produces an internally inconsistent reading —
e.g. `wave_height_m=7.0` alongside `wave_height_rolling_mean_m=2.2`, a combination the model
never saw in training and correctly doesn't recognize as anomalous. This surfaced during
live demo testing (not caught by automated tests, since the API layer was always tested with
fully-consistent payloads) and looked like a bug even though the model was behaving
correctly given contradictory input.

Fixed with **scenario preset buttons** (Calm / Moderate / Storm) per module
(`ScenarioButtons` component) that set every underlying field consistently in one click,
rather than expecting the demo presenter to hand-fill 6-9 numeric fields correctly under
time pressure. This is a UI-layer fix only — no model or fusion-logic changes.
