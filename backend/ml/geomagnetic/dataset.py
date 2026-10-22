"""Geomagnetic dataset loading for model training.

Sources
-------
BOU (Boulder) definitive 1-minute geomagnetic observatory data:
    datasets/raw/geomagnetic/bou_2023_01.csv
    ...
    datasets/raw/geomagnetic/bou_2023_12.csv

NOAA SWPC Daily Geomagnetic Data:
    datasets/raw/geomagnetic/NOAA_2023Q1_DGD.txt
    ...
    datasets/raw/geomagnetic/NOAA_2023Q4_DGD.txt

BOU magnetic measurements are model inputs.

NOAA planetary Kp is used only for independent ground-truth labels.
Kp is deliberately excluded from FEATURE_COLUMNS to prevent target leakage.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
import pandas as pd


FEATURE_COLUMNS = [
    "magnetic_intensity_nt",
    "magnetic_x_nt",
    "magnetic_y_nt",
    "magnetic_z_nt",
    "magnetic_change_nt",
    "magnetic_rate_nt_per_min",
    "intensity_rolling_mean_nt",
    "intensity_rolling_std_nt",
    "intensity_deviation_from_rolling_mean_nt",
]


@dataclass
class GeomagneticDataset:
    frame: pd.DataFrame
    row_count: int


def _project_root() -> Path:
    """Return the Ocean Sentinel project root."""

    # dataset.py:
    # Ocean-FYP-main/backend/ml/geomagnetic/dataset.py
    return Path(__file__).resolve().parents[3]


def _raw_geomagnetic_dir() -> Path:
    """Return the raw geomagnetic data directory."""

    return _project_root() / "datasets" / "raw" / "geomagnetic"


def _load_bou_data() -> pd.DataFrame:
    """Load and clean all twelve monthly BOU CSV files."""

    raw_dir = _raw_geomagnetic_dir()

    monthly_files = [
        raw_dir / f"bou_2023_{month:02d}.csv"
        for month in range(1, 13)
    ]

    missing_files = [
        str(path)
        for path in monthly_files
        if not path.exists()
    ]

    if missing_files:
        raise FileNotFoundError(
            "Missing BOU geomagnetic files:\n"
            + "\n".join(missing_files)
        )

    frames: list[pd.DataFrame] = []

    for path in monthly_files:
        df = pd.read_csv(
            path,
            header=None,
            names=[
                "timestamp",
                "magnetic_x_nt",
                "magnetic_y_nt",
                "magnetic_z_nt",
                "magnetic_intensity_nt",
            ],
        )

        frames.append(df)

    df = pd.concat(frames, ignore_index=True)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
        errors="coerce",
    )

    numeric_columns = [
        "magnetic_x_nt",
        "magnetic_y_nt",
        "magnetic_z_nt",
        "magnetic_intensity_nt",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        # INTERMAGNET invalid/missing sentinel.
        df.loc[df[column] == 99999.0, column] = np.nan

    df = df.dropna(subset=["timestamp"])

    df = (
        df.sort_values("timestamp")
        .drop_duplicates(
            subset=["timestamp"],
            keep="first",
        )
        .reset_index(drop=True)
    )

    # If F is missing but X/Y/Z are valid, derive F.
    missing_f = (
        df["magnetic_intensity_nt"].isna()
        & df[
            [
                "magnetic_x_nt",
                "magnetic_y_nt",
                "magnetic_z_nt",
            ]
        ].notna().all(axis=1)
    )

    if missing_f.any():
        df.loc[missing_f, "magnetic_intensity_nt"] = np.sqrt(
            df.loc[missing_f, "magnetic_x_nt"] ** 2
            + df.loc[missing_f, "magnetic_y_nt"] ** 2
            + df.loc[missing_f, "magnetic_z_nt"] ** 2
        )

    # A model observation requires all magnetic components.
    df = df.dropna(
        subset=[
            "magnetic_x_nt",
            "magnetic_y_nt",
            "magnetic_z_nt",
            "magnetic_intensity_nt",
        ]
    ).reset_index(drop=True)

    return df


def _parse_noaa_kp_file(path: Path) -> pd.DataFrame:
    """Parse one NOAA Daily Geomagnetic Data file.

    Each daily row contains eight planetary Kp values.
    Each value represents a consecutive 3-hour UTC interval.
    """

    records: list[dict[str, pd.Timestamp | float]] = []

    date_pattern = re.compile(
        r"^\d{4}\s+\d{2}\s+\d{2}"
    )

    with open(path, encoding="utf-8") as file:
        for line in file:

            if not date_pattern.match(line):
                continue

            parts = line.split()

            if len(parts) < 11:
                continue

            try:
                date = pd.Timestamp(
                    year=int(parts[0]),
                    month=int(parts[1]),
                    day=int(parts[2]),
                    tz="UTC",
                )
            except ValueError:
                continue

            # Final eight values are planetary Kp.
            kp_values = parts[-8:]

            for interval_index, kp_text in enumerate(kp_values):

                try:
                    kp = float(kp_text)
                except ValueError:
                    continue

                timestamp = date + pd.Timedelta(
                    hours=3 * interval_index
                )

                records.append(
                    {
                        "kp_timestamp": timestamp,
                        "kp_index": kp,
                    }
                )

    return pd.DataFrame(records)


def _load_noaa_kp_data() -> pd.DataFrame:
    """Load all four NOAA quarterly Kp files."""

    raw_dir = _raw_geomagnetic_dir()

    quarterly_files = [
        raw_dir / "NOAA_2023Q1_DGD.txt",
        raw_dir / "NOAA_2023Q2_DGD.txt",
        raw_dir / "NOAA_2023Q3_DGD.txt",
        raw_dir / "NOAA_2023Q4_DGD.txt",
    ]

    missing_files = [
        str(path)
        for path in quarterly_files
        if not path.exists()
    ]

    if missing_files:
        raise FileNotFoundError(
            "Missing NOAA geomagnetic files:\n"
            + "\n".join(missing_files)
        )

    frames = [
        _parse_noaa_kp_file(path)
        for path in quarterly_files
    ]

    kp_df = pd.concat(
        frames,
        ignore_index=True,
    )

    kp_df = (
        kp_df
        .sort_values("kp_timestamp")
        .drop_duplicates(
            subset=["kp_timestamp"],
            keep="first",
        )
        .reset_index(drop=True)
    )

    return kp_df


def _split_into_continuous_segments(
    df: pd.DataFrame,
) -> list[pd.DataFrame]:
    """Split observations wherever the 1-minute sequence is interrupted."""

    if df.empty:
        return []

    timestamp_diff = df["timestamp"].diff()

    segment_id = (
        timestamp_diff.ne(pd.Timedelta(minutes=1))
        .cumsum()
    )

    return [
        segment.copy()
        for _, segment in df.groupby(
            segment_id,
            sort=False,
        )
    ]


def _add_magnetic_features(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Create magnetic features without crossing observation gaps."""

    result = df.copy()

    segments = _split_into_continuous_segments(result)

    processed_segments: list[pd.DataFrame] = []

    for segment in segments:

        segment["magnetic_change_nt"] = (
            segment["magnetic_intensity_nt"].diff()
        )

        segment["magnetic_rate_nt_per_min"] = (
            segment["magnetic_change_nt"]
        )

        segment["intensity_rolling_mean_nt"] = (
            segment["magnetic_intensity_nt"]
            .rolling(
                window=60,
                min_periods=60,
            )
            .mean()
        )

        segment["intensity_rolling_std_nt"] = (
            segment["magnetic_intensity_nt"]
            .rolling(
                window=60,
                min_periods=60,
            )
            .std()
        )

        segment[
            "intensity_deviation_from_rolling_mean_nt"
        ] = (
            segment["magnetic_intensity_nt"]
            - segment["intensity_rolling_mean_nt"]
        )

        processed_segments.append(segment)

    if not processed_segments:
        return result

    return (
        pd.concat(
            processed_segments,
            ignore_index=True,
        )
        .sort_values("timestamp")
        .reset_index(drop=True)
    )


def load_geomagnetic_dataset() -> GeomagneticDataset:
    """Load the complete 2023 leakage-free geomagnetic dataset."""

    bou_df = _load_bou_data()

    kp_df = _load_noaa_kp_data()

    if len(kp_df) != 2920:
        raise ValueError(
            "Expected 2920 NOAA Kp intervals for 2023, "
            f"but parsed {len(kp_df)}."
        )

    df = _add_magnetic_features(bou_df)

    # Assign each 1-minute BOU observation to the NOAA
    # Kp interval that started most recently.
    df = pd.merge_asof(
        df.sort_values("timestamp"),
        kp_df.sort_values("kp_timestamp"),
        left_on="timestamp",
        right_on="kp_timestamp",
        direction="backward",
        tolerance=pd.Timedelta(hours=3),
    )

    df = df.dropna(
        subset=["kp_index"]
    ).reset_index(drop=True)

    # Rolling features need 60 continuous observations.
    df = df.dropna(
        subset=[
            "magnetic_change_nt",
            "magnetic_rate_nt_per_min",
            "intensity_rolling_mean_nt",
            "intensity_rolling_std_nt",
            "intensity_deviation_from_rolling_mean_nt",
        ]
    ).reset_index(drop=True)

    # Independent NOAA ground truth.
    df["storm_label"] = (
        df["kp_index"] >= 5.0
    ).astype(int)

    df = (
        df.sort_values("timestamp")
        .reset_index(drop=True)
    )

    return GeomagneticDataset(
        frame=df,
        row_count=len(df),
    )


def label_kp_storm(
    df: pd.DataFrame,
    kp_warning: float = 5.0,
    kp_critical: float = 7.0,
) -> np.ndarray:
    """Return NOAA Kp-based evaluation labels.

    0 = no storm
    1 = Kp >= warning threshold
    2 = Kp >= critical threshold

    Kp is ground truth only and is not a model feature.
    """

    return np.select(
        [
            df["kp_index"] >= kp_critical,
            df["kp_index"] >= kp_warning,
        ],
        [
            2,
            1,
        ],
        default=0,
    )