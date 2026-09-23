"""Communication-pillar feature engineering.

Features are derived only from observable communication measurements and
message timestamps. Simulator anomaly labels are never used as features.
"""

from __future__ import annotations

from datetime import datetime

from app.services.features.temporal import rolling_mean


def compute_reliability_score(
    packet_loss_pct: float,
    latency_ms: float,
    satellite_link_up: bool,
) -> float:
    """Composite 0-1 reliability score - higher is more reliable."""
    loss_component = max(0.0, 1.0 - (packet_loss_pct / 100.0))
    latency_component = max(
        0.0,
        1.0 - min(latency_ms, 2000.0) / 2000.0,
    )
    base_score = 0.6 * loss_component + 0.4 * latency_component

    link_penalty = 1.0 if satellite_link_up else 0.05

    return round(base_score * link_penalty, 4)


def compute_message_interval_features(
    timestamps: list[datetime],
    nominal_interval_s: float = 600.0,
) -> list[dict[str, float | None]]:
    """Compute observable message-timing features.

    `message_interval_s` is the elapsed time since the previous message.

    `message_interval_deviation_s` is the absolute difference between the
    observed interval and the nominal communication interval.

    The first observation has no previous message, so both values are None.
    """
    if nominal_interval_s <= 0:
        raise ValueError("nominal_interval_s must be greater than zero.")

    if not timestamps:
        return []

    results: list[dict[str, float | None]] = [
        {
            "message_interval_s": None,
            "message_interval_deviation_s": None,
        }
    ]

    for previous, current in zip(timestamps[:-1], timestamps[1:], strict=True):
        interval_s = (current - previous).total_seconds()

        if interval_s <= 0:
            raise ValueError(
                "timestamps must be strictly increasing."
            )

        deviation_s = abs(interval_s - nominal_interval_s)

        results.append(
            {
                "message_interval_s": round(interval_s, 4),
                "message_interval_deviation_s": round(deviation_s, 4),
            }
        )

    return results


def compute_communication_features(
    packet_loss_pct: list[float],
    latency_ms: list[float],
    satellite_link_up: list[bool],
    timestamps: list[datetime] | None = None,
    rolling_window: int = 5,
    nominal_interval_s: float = 600.0,
) -> list[dict[str, float | None]]:
    """Compute communication features from observable measurements.

    Existing reliability and dropout features are preserved. When timestamps
    are supplied, observable message-frequency features are added.
    """
    reliability = [
        compute_reliability_score(pl, lat, up)
        for pl, lat, up in zip(
            packet_loss_pct,
            latency_ms,
            satellite_link_up,
            strict=True,
        )
    ]

    dropout_rate = rolling_mean(
        [0.0 if up else 1.0 for up in satellite_link_up],
        rolling_window,
    )

    results: list[dict[str, float | None]] = []

    interval_features = (
        compute_message_interval_features(
            timestamps,
            nominal_interval_s=nominal_interval_s,
        )
        if timestamps is not None
        else [
            {
                "message_interval_s": None,
                "message_interval_deviation_s": None,
            }
            for _ in reliability
        ]
    )

    if len(interval_features) != len(reliability):
        raise ValueError(
            "timestamps must contain the same number of observations "
            "as the communication measurements."
        )

    for i in range(len(reliability)):
        results.append(
            {
                "reliability_score": reliability[i],
                "rolling_dropout_rate": dropout_rate[i],
                "message_interval_s": interval_features[i][
                    "message_interval_s"
                ],
                "message_interval_deviation_s": interval_features[i][
                    "message_interval_deviation_s"
                ],
            }
        )

    return results