"""
Tests for health and readiness endpoints and compliance middleware.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class TestHealthEndpoint:
    """Tests for /healthz liveness probe."""

    def test_healthz_returns_200(self):
        response = client.get("/healthz")
        assert response.status_code == 200

    def test_healthz_response_body(self):
        response = client.get("/healthz")
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "contoso-orders-api"
        assert "version" in data


class TestReadyEndpoint:
    """Tests for /readyz readiness probe."""

    def test_readyz_returns_200(self):
        response = client.get("/readyz")
        assert response.status_code == 200

    def test_readyz_response_body(self):
        response = client.get("/readyz")
        data = response.json()
        assert data["status"] == "ready"
        assert data["service"] == "contoso-orders-api"
        assert "version" in data


class TestRequestContextHeaders:
    """Tests for trace propagation response headers."""

    def test_response_includes_x_request_id(self):
        response = client.get("/healthz")
        assert "x-request-id" in response.headers

    def test_response_includes_x_trace_id(self):
        response = client.get("/healthz")
        assert "x-trace-id" in response.headers

    def test_traceparent_propagation(self):
        trace_id = "abcdef1234567890abcdef1234567890"
        traceparent = f"00-{trace_id}-0123456789abcdef-01"
        response = client.get("/healthz", headers={"traceparent": traceparent})
        assert response.headers["x-trace-id"] == trace_id

    def test_x_request_id_passthrough(self):
        request_id = "my-custom-request-id"
        response = client.get("/healthz", headers={"x-request-id": request_id})
        assert response.headers["x-request-id"] == request_id
