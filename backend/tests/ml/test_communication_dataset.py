"""Tests for ml.communication.dataset — exact ground truth from the simulator."""

from ml.communication.dataset import label_injected_anomaly, load_communication_dataset


def test_load_communication_dataset_generates_requested_volume() -> None:
    dataset = load_communication_dataset(n_rows=500, seed=1)
    assert dataset.row_count > 400  # a handful dropped to rolling-window warmup


def test_load_communication_dataset_reproducible_with_same_seed() -> None:
    a = load_communication_dataset(n_rows=200, seed=7)
    b = load_communication_dataset(n_rows=200, seed=7)
    assert a.frame["latency_ms"].tolist() == b.frame["latency_ms"].tolist()


def test_label_injected_anomaly_matches_generator_flag() -> None:
    dataset = load_communication_dataset(n_rows=1000, seed=1, anomaly_probability=0.1)
    labels = label_injected_anomaly(dataset.frame)
    # the label must exactly equal whether injected_anomaly_type is non-null
    expected = dataset.frame["injected_anomaly_type"].notna().astype(int).to_numpy()
    assert (labels == expected).all()
    assert labels.sum() > 0
