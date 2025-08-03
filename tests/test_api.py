"""Simple test to validate the code review agent setup."""

import pytest
import asyncio
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "version" in data


def test_root_endpoint():
    """Test the root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Code Review Agent API"
    assert data["status"] == "running"


def test_api_health_endpoint():
    """Test the API health check endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_analyze_pr_endpoint_validation():
    """Test PR analysis endpoint validation."""
    # Test invalid request
    response = client.post("/api/v1/analyze-pr", json={})
    assert response.status_code == 422  # Validation error
    
    # Test invalid URL
    response = client.post("/api/v1/analyze-pr", json={
        "repo_url": "not-a-github-url",
        "pr_number": 1
    })
    assert response.status_code == 422  # Validation error


def test_status_endpoint_not_found():
    """Test status endpoint with non-existent task."""
    response = client.get("/api/v1/status/non-existent-task-id")
    assert response.status_code == 404


def test_results_endpoint_not_found():
    """Test results endpoint with non-existent task."""
    response = client.get("/api/v1/results/non-existent-task-id")
    assert response.status_code == 404


if __name__ == "__main__":
    pytest.main([__file__])
