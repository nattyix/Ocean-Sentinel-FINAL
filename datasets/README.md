# datasets/

Data storage for the four Ocean Sentinel pillars (see `docs/OceanSentinel_SDD.md` §12).

| Folder | Contents | Tracked in git? |
|---|---|---|
| `raw/` | Real NOAA NDBC buoy data, NOAA SWPC geomagnetic data, satellite/sea-state imagery | No — gitignored, pulled via `ml/` scripts |
| `simulated/` | Generated maritime comm signal data, extreme sea-state augmentations | No — gitignored, regenerated via `ml/simulate_comm_signals.py` and `ml/augment_extreme_seastate.py` |
| `processed/` | Feature-engineered, model-ready datasets derived from `raw/` and `simulated/` | No — gitignored, derived data |

No data files are committed in Sprint 1. Each subfolder ships with a `.gitkeep`
so the structure exists before the `ml/` pipeline (Sprint 2+) populates it.
