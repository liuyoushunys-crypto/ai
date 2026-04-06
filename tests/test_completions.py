import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import Mock
import requests

# Import the router from the module under test
from backend.app.api.completions import router, CompletionRequest, Message

# Create a minimal FastAPI app for testing and include the router
app = FastAPI()
app.include_router(router)
client = TestClient(app)


def mock_successful_post(*args, **kwargs):
    """Mock for requests.post returning a successful response."""
    mock_resp = Mock()
    mock_resp.raise_for_status = Mock()
    mock_resp.json.return_value = {"id": "test", "choices": []}
    return mock_resp


def mock_failure_post(*args, **kwargs):
    """Mock for requests.post that raises a RequestException."""
    raise requests.RequestException("Network error")


def test_create_completion_success(monkeypatch):
    """Successful completion should return the mocked JSON response."""
    monkeypatch.setattr(requests, "post", mock_successful_post)
    payload = {
        "model": "nvidia/llama-3.1-nemotron-70b-instruct",
        "messages": [{"role": "user", "content": "Hello"}],
    }
    response = client.post("/completions", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data == {"id": "test", "choices": []}


def test_create_completion_missing_user(monkeypatch):
    """If no user message is present, the endpoint should return 400."""
    # No need to mock requests.post because it should not be called
    payload = {
        "model": "nvidia/llama-3.1-nemotron-70b-instruct",
        "messages": [{"role": "assistant", "content": "I am an assistant"}],
    }
    response = client.post("/completions", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "At least one user message required"


def test_create_completion_nim_error(monkeypatch):
    """When the NVIDIA NIM request fails, the endpoint should return 502."""
    monkeypatch.setattr(requests, "post", mock_failure_post)
    payload = {
        "model": "nvidia/llama-3.1-nemotron-70b-instruct",
        "messages": [{"role": "user", "content": "Hello"}],
    }
    response = client.post("/completions", json=payload)
    assert response.status_code == 502
    # The detail should contain the original exception message
    assert "NVIDIA NIM request failed" in response.json()["detail"]
