"""Wave anomaly detection models: LSTM-Autoencoder (torch) and Isolation Forest (sklearn).

Both expose the same minimal interface (`fit`, `anomaly_score`) so
train.py can compare and select between them generically. Kept as two
distinct classes rather than a shared base class — the interfaces are
simple enough that an ABC would add ceremony without real benefit here.
"""

from __future__ import annotations

import numpy as np
import torch
from sklearn.ensemble import IsolationForest
from torch import nn


class LSTMAutoencoder(nn.Module):
    """Sequence-to-sequence LSTM autoencoder.

    Reconstruction error at inference time is the anomaly signal: the
    model is trained only on (implicitly mostly-normal) sequences, so it
    reconstructs normal patterns well and unfamiliar (anomalous) ones
    poorly.
    """

    def __init__(self, n_features: int, hidden_size: int = 32, num_layers: int = 1) -> None:
        super().__init__()
        self.encoder = nn.LSTM(n_features, hidden_size, num_layers, batch_first=True)
        self.decoder = nn.LSTM(hidden_size, hidden_size, num_layers, batch_first=True)
        self.output_layer = nn.Linear(hidden_size, n_features)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _, (hidden, cell) = self.encoder(x)
        seq_len = x.size(1)
        # Repeat the final encoder hidden state as the decoder's input at every timestep —
        # standard seq2seq-autoencoder reconstruction pattern.
        decoder_input = hidden[-1].unsqueeze(1).repeat(1, seq_len, 1)
        decoded, _ = self.decoder(decoder_input, (hidden, cell))
        output: torch.Tensor = self.output_layer(decoded)
        return output


def make_sequences(features: np.ndarray, window: int) -> np.ndarray:
    """Slide a fixed-size window over a (n, features) array into (n_windows, window, features)."""
    if len(features) < window:
        raise ValueError(f"Need at least {window} rows to build one sequence, got {len(features)}")
    return np.stack([features[i : i + window] for i in range(len(features) - window + 1)])


def train_lstm_autoencoder(
    train_sequences: np.ndarray,
    n_features: int,
    epochs: int = 30,
    hidden_size: int = 32,
    lr: float = 1e-3,
    seed: int = 42,
) -> tuple[LSTMAutoencoder, list[float]]:
    torch.manual_seed(seed)
    model = LSTMAutoencoder(n_features=n_features, hidden_size=hidden_size)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()

    x = torch.tensor(train_sequences, dtype=torch.float32)
    loss_history: list[float] = []

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        reconstructed = model(x)
        loss = loss_fn(reconstructed, x)
        loss.backward()
        optimizer.step()
        loss_history.append(float(loss.item()))

    return model, loss_history


def lstm_reconstruction_error(model: LSTMAutoencoder, sequences: np.ndarray) -> np.ndarray:
    """Per-sequence mean squared reconstruction error — the anomaly score."""
    model.eval()
    with torch.no_grad():
        x = torch.tensor(sequences, dtype=torch.float32)
        reconstructed = model(x)
        error = torch.mean((reconstructed - x) ** 2, dim=(1, 2))
    return error.numpy()


def train_isolation_forest(
    features: np.ndarray, contamination: float = 0.05, seed: int = 42
) -> IsolationForest:
    model = IsolationForest(contamination=contamination, random_state=seed, n_estimators=200)
    model.fit(features)
    return model


def isolation_forest_anomaly_score(model: IsolationForest, features: np.ndarray) -> np.ndarray:
    """Higher = more anomalous (sklearn's raw score is inverted: higher = more normal)."""
    return np.asarray(-model.decision_function(features))
