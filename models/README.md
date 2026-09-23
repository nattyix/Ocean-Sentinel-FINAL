# models/

Trained model artifacts (weights), separate from `backend/app/models/`
(which holds the *code* that loads and runs these artifacts) and from
`ml/` in each pillar's future home (which holds the *training* scripts).

| Folder | Contents | Tracked in git? |
|---|---|---|
| `artifacts/` | Serialized weights: `rogue_wave_lstm_ae.pt`, `geomagnetic_lstm_ae.pt`, `comm_isolation_forest.pkl`, `seastate_cv_classifier.pt` | No — gitignored, produced by `ml/train_*.py` scripts, loaded by the backend at startup |

Sprint 1 ships this folder empty (aside from this README) since no models
have been trained yet — that begins in Sprint 2 per the SDD roadmap (§20).
