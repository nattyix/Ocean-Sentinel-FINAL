"""Tests for the /api/v1/fusion/* endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.inference import model_loader
from ml.shared import registry


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)
    model_loader.clear_model_cache()
    yield
    model_loader.clear_model_cache()


def test_fusion_predict_with_no_input_returns_safe_default(client: TestClient) -> None:
    response = client.post("/api/v1/fusion/predict", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["overallRisk"] == "SAFE"
    assert body["overallConfidence"] == 0.0
    assert len(body["moduleDetails"]) == 4


def test_fusion_predict_persists_to_history(client: TestClient) -> None:
    client.post("/api/v1/fusion/predict", json={})
    response = client.get("/api/v1/fusion/history")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_fusion_latest_404_before_any_prediction(client: TestClient) -> None:
    response = client.get("/api/v1/fusion/latest")
    assert response.status_code == 404


def test_fusion_latest_returns_most_recent_after_predicting(client: TestClient) -> None:
    client.post("/api/v1/fusion/predict", json={})
    response = client.get("/api/v1/fusion/latest")
    assert response.status_code == 200
    assert response.json()["overallRisk"] == "SAFE"


def test_fusion_explanation_404_before_any_prediction(client: TestClient) -> None:
    response = client.get("/api/v1/fusion/explanation")
    assert response.status_code == 404


def test_fusion_explanation_returns_reasoning_after_predicting(client: TestClient) -> None:
    client.post("/api/v1/fusion/predict", json={})
    response = client.get("/api/v1/fusion/explanation")
    assert response.status_code == 200
    body = response.json()
    assert "reasoning" in body
    assert "contributingFactors" in body


def test_fusion_history_respects_limit(client: TestClient) -> None:
    for _ in range(3):
        client.post("/api/v1/fusion/predict", json={})
    response = client.get("/api/v1/fusion/history", params={"limit": 2})
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_fusion_predict_with_malformed_json_field_does_not_crash(client: TestClient) -> None:
    response = client.post(
        "/api/v1/fusion/predict", json={"wave": {"wave_height_m": "not-a-number"}}
    )
    assert response.status_code == 200
    wave_detail = next(m for m in response.json()["moduleDetails"] if m["module"] == "wave")
    assert wave_detail["available"] is False
