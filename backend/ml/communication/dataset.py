"""Communication dataset generation for training.

Unlike the other three pillars, this one has no data-volume blocker:
the communication simulator can generate arbitrarily large,
reproducible, seeded datasets on demand.

The dataset contains explicitly simulated communication events with
exact anomaly labels from the simulator's injection log.

Feature engineering uses only observable communication measurements
and timestamps. The anomaly label is never used as a model feature.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from app.services.features.communication_features import (
    compute_communication_features,
)
from app.services.ingestion.comm_simulator import (
    CommSimulatorConfig,
    generate_comm_series,
)


FEATURE_COLUMNS = [
    "latency_ms",
    "packet_loss_pct",
    "signal_strength_dbm",
    "dropout_duration_s",
    "reliability_score",
    "rolling_dropout_rate",
    "message_interval_s",
    "message_interval_deviation_s",
]


@dataclass
class CommunicationDataset:
    frame: pd.DataFrame
    row_count: int


def load_communication_dataset(
    n_rows: int = 20_000,
    seed: int = 42,
    anomaly_probability: float = 0.05,
) -> CommunicationDataset:
    """Generate and feature-engineer a communication dataset."""

    config = CommSimulatorConfig(
        anomaly_probability=anomaly_probability,
    )

    events = generate_comm_series(
        start=datetime(2019, 1, 1, tzinfo=UTC),
        count=n_rows,
        config=config,
        seed=seed,
    )

    df = pd.DataFrame(
        [
            {
                "timestamp": event.timestamp,
                "latency_ms": event.latency_ms,
                "packet_loss_pct": event.packet_loss_pct,
                "signal_strength_dbm": event.signal_strength_dbm,
                "satellite_link_up": event.satellite_link_up,
                "dropout_duration_s": event.dropout_duration_s,
                "injected_anomaly_type": (
                    event.injected_anomaly_type.value
                    if event.injected_anomaly_type
                    else None
                ),
            }
            for event in events
        ]
    )

    features = compute_communication_features(
        packet_loss_pct=df["packet_loss_pct"].tolist(),
        latency_ms=df["latency_ms"].tolist(),
        satellite_link_up=df["satellite_link_up"].tolist(),
        timestamps=df["timestamp"].tolist(),
        rolling_window=5,
        nominal_interval_s=config.interval_minutes * 60.0,
    )

    feature_df = pd.DataFrame(features)

    df = pd.concat(
        [df, feature_df],
        axis=1,
    )

    # The first event has no preceding message, therefore its temporal
    # features are undefined. Removing that row prevents fabricated values.
    df = df.dropna(
        subset=FEATURE_COLUMNS,
    ).reset_index(drop=True)

    return CommunicationDataset(
        frame=df,
        row_count=len(df),
    )


def label_injected_anomaly(
    df: pd.DataFrame,
) -> np.ndarray:
    """Return exact simulator anomaly labels.

    This is the simulator's generative ground truth, not a proxy label.
    """
    return np.asarray(
        df["injected_anomaly_type"]
        .notna()
        .astype(int)
        .to_numpy()
    )