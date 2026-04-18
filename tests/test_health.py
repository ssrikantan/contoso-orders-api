"""
Health Endpoint Tests
=====================
Tests for /healthz and /readyz endpoints and compliance headers.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health check endpoints."""
    
    def test_healthz_returns_200(self, client):
        """Test that /healthz returns 200 OK."""
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_readyz_returns_200(self, client):
        """Test that /readyz returns 200 OK."""
        response = client.get("/readyz")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"


class TestTraceHeaders:
    """Tests for trace propagation headers."""
    
    def test_response_includes_x_request_id(self, client):
        """Test that response includes x-request-id header."""
        response = client.get("/healthz")
        assert "x-request-id" in response.headers
        assert len(response.headers["x-request-id"]) > 0
    
    def test_response_includes_x_trace_id(self, client):
        """Test that response includes x-trace-id header."""
        response = client.get("/healthz")
        assert "x-trace-id" in response.headers
        assert len(response.headers["x-trace-id"]) > 0
    
    def test_trace_id_propagated_from_traceparent(self, client):
        """Test that trace_id is extracted from traceparent header."""
        trace_id = "0af7651916cd43dd8448eb211c80319c"
        span_id = "b7ad6b7169203331"
        traceparent = f"00-{trace_id}-{span_id}-01"
        
        response = client.get("/healthz", headers={"traceparent": traceparent})
        assert response.headers["x-trace-id"] == trace_id
    
    def test_request_id_propagated_from_header(self, client):
        """Test that request_id is extracted from x-request-id header."""
        request_id = "test-request-12345"
        
        response = client.get("/healthz", headers={"x-request-id": request_id})
        assert response.headers["x-request-id"] == request_id
    
    def test_trace_id_generated_when_no_traceparent(self, client):
        """Test that trace_id is generated when no traceparent header."""
        response = client.get("/healthz")
        trace_id = response.headers["x-trace-id"]
        
        # Should be 32 hex characters
        assert len(trace_id) == 32
        int(trace_id, 16)  # Should be valid hex
    
    def test_request_id_generated_when_no_header(self, client):
        """Test that request_id is generated when no x-request-id header."""
        response = client.get("/healthz")
        request_id = response.headers["x-request-id"]
        
        # Should be a valid UUID
        assert len(request_id) == 36
        assert request_id.count("-") == 4


class TestRootEndpoint:
    """Tests for root endpoint with compliance headers."""
    
    def test_root_returns_service_info(self, client):
        """Test that root endpoint returns service info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "contoso-orders-api"
        assert data["version"] == "1.0.0"
    
    def test_root_includes_trace_headers(self, client):
        """Test that root endpoint includes trace headers."""
        response = client.get("/")
        assert "x-trace-id" in response.headers
        assert "x-request-id" in response.headers
