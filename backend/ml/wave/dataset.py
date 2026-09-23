"""Wave dataset loading: real NDBC historical files -> engineered feature matrix.

Historical standard-meteorological files (post-2007) use the same column
layout as the realtime2 feed, so this reuses
`app.services.ingestion.ndbc_client.parse_ndbc_text` directly rather than
writing a second parser.

Ground-truth note: the standard meteorological product does not include
per-record max wave height, so the Draupner rogue-wave criterion
(Hmax/Hs >= 2.0) from the SDD cannot be computed from this data. Instead,
`label_statistical_extremes` flags readings whose wave height is extreme
relative to a rolling local baseline (mean + N standard deviations) —
a physically motivated, honestly-computable proxy used only for
*evaluation*, never fed to the model as a training signal.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.services.features.wave_features import compute_wave_features
from app.services.ingestion.ndbc_client import NdbcReading, parse_ndbc_text
from app.services.preprocessing.cleaning import drop_duplicate_records, normalize_ndbc_sentinels
from app.services.preprocessing.outliers import WAVE_PLAUSIBLE_RANGES, null_out_of_range

FEATURE_COLUMNS = [
    "wave_height_m",
    "dominant_wave_period_s",
    "wind_speed_mps",
    "atmospheric_pressure_hpa",
    "wave_height_rolling_mean_m",
    "wave_height_rolling_std_m",
    "wave_energy",
    "pressure_trend_hpa_per_hr",
    "wind_trend_mps_per_hr",
]

_NDBC_NUMERIC_FIELDS = (
    "wave_height_m",
    "dominant_wave_period_s",
    "wind_speed_mps",
    "wind_direction_deg",
    "water_temp_c",
    "air_temp_c",
    "atmospheric_pressure_hpa",
)


@dataclass
class WaveDataset:
    frame: pd.DataFrame  # timestamp + raw + engineered feature columns, NaN-free on FEATURE_COLUMNS
    source_files: list[str]


def _reading_to_dict(reading: NdbcReading) -> dict[str, Any]:
    return {
        "timestamp": reading.timestamp,
        "wave_height_m": reading.wave_height_m,
        "dominant_wave_period_s": reading.dominant_wave_period_s,
        "wind_speed_mps": reading.wind_speed_mps,
        "wind_direction_deg": reading.wind_direction_deg,
        "water_temp_c": reading.water_temp_c,
        "air_temp_c": reading.air_temp_c,
        "atmospheric_pressure_hpa": reading.atmospheric_pressure_hpa,
    }


def load_wave_dataset(raw_dir: Path) -> WaveDataset:
    """Load every `*.txt` NDBC historical file in `raw_dir`, clean, and engineer features."""
    files = sorted(raw_dir.glob("*.txt"))
    if not files:
        raise FileNotFoundError(
            f"No NDBC .txt files found in {raw_dir}. Download historical data from "
            "https://www.ndbc.noaa.gov/station_history.php?station=46042 first."
        )

    all_records: list[dict[str, Any]] = []
    for file_path in files:
        readings = parse_ndbc_text(file_path.read_text())
        all_records.extend(_reading_to_dict(r) for r in readings)

    records = normalize_ndbc_sentinels(all_records, _NDBC_NUMERIC_FIELDS)
    records = drop_duplicate_records(records, key_fields=("timestamp",))
    records = null_out_of_range(records, WAVE_PLAUSIBLE_RANGES)

    df = pd.DataFrame.from_records(records).sort_values("timestamp").reset_index(drop=True)

    features = compute_wave_features(
        timestamps=df["timestamp"].tolist(),
        wave_height_m=df["wave_height_m"].tolist(),
        dominant_period_s=df["dominant_wave_period_s"].tolist(),
        atmospheric_pressure_hpa=df["atmospheric_pressure_hpa"].tolist(),
        wind_speed_mps=df["wind_speed_mps"].tolist(),
        rolling_window=6,
    )
    feature_df = pd.DataFrame(features)
    df = pd.concat([df, feature_df], axis=1)

    # Drop rows with any NaN in the modeling feature set (mostly the rolling-window
    # warm-up period at the start of each concatenated file).
    df = df.dropna(subset=FEATURE_COLUMNS).reset_index(drop=True)

    return WaveDataset(frame=df, source_files=[f.name for f in files])


def label_statistical_extremes(
    df: pd.DataFrame, std_threshold: float = 3.0, window: int = 12
) -> np.ndarray:
    """Evaluation-only pseudo-labels: 1 if wave_height_m is an extreme outlier relative to
    the *prior* `window` readings.

    Deliberately computed from a lagged baseline (shifted by 1) rather than the
    trailing-inclusive `wave_height_rolling_mean_m` feature column — a window that
    includes the current point lets a spike inflate its own mean/std and self-dampens
    its z-score, which silently produces zero positive labels even with real spikes
    present (caught during pipeline verification).

    When the baseline window has exactly zero variance (a perfectly constant
    run of readings), the z-score is undefined by division — but any deviation
    from a truly constant baseline is anomalous by definition, so that case is
    flagged directly rather than silently falling through to "not anomalous"
    (caught by a unit test with a synthetic flat-then-spike series).
    """
    wave_height = df["wave_height_m"]
    baseline_mean = wave_height.shift(1).rolling(window=window, min_periods=window).mean()
    baseline_std = wave_height.shift(1).rolling(window=window, min_periods=window).std()

    zero_variance_deviation = (baseline_std == 0) & (wave_height != baseline_mean)

    z = (wave_height - baseline_mean) / baseline_std.replace(0, np.nan)
    z_flagged = z.abs() >= std_threshold

    combined = z_flagged.fillna(False) | zero_variance_deviation.fillna(False)
    return np.asarray(combined.astype(int).to_numpy())


def chronological_split(
    df: pd.DataFrame, train_frac: float = 0.7, val_frac: float = 0.15
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Time-ordered split — never shuffle time series data across train/val/test."""
    n = len(df)
    train_end = int(n * train_frac)
    val_end = int(n * (train_frac + val_frac))
    return df.iloc[:train_end], df.iloc[train_end:val_end], df.iloc[val_end:]
