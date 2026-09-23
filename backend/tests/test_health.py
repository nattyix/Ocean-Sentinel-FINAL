"""Tests for the health/liveness endpoint."""

from fastapi.testclient import TestClient


def test_health_returns_operational_status(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "operational"
    assert body["apiVersion"] == "v1"
    assert "timestamp" in body
