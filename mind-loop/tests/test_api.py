"""Tests for FastAPI server."""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from mind_loop.api import create_app


@pytest.fixture
def client(tmp_db):
    app = create_app(db_path=tmp_db, api_key="test-key")
    return TestClient(app)


def test_add_link(client):
    resp = client.post(
        "/api/links",
        json={"url": "https://example.com", "tags": ["test"]},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 201
    assert resp.json()["url"] == "https://example.com"


def test_add_link_no_auth(client):
    resp = client.post("/api/links", json={"url": "https://example.com"})
    assert resp.status_code == 401


def test_add_link_wrong_key(client):
    resp = client.post(
        "/api/links",
        json={"url": "https://example.com"},
        headers={"X-API-Key": "wrong"},
    )
    assert resp.status_code == 401


def test_add_link_empty_url(client):
    resp = client.post(
        "/api/links",
        json={"url": ""},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 422


def test_add_duplicate_link(client):
    client.post(
        "/api/links",
        json={"url": "https://example.com"},
        headers={"X-API-Key": "test-key"},
    )
    resp = client.post(
        "/api/links",
        json={"url": "https://example.com"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 409


def test_list_links(client):
    client.post(
        "/api/links",
        json={"url": "https://a.com"},
        headers={"X-API-Key": "test-key"},
    )
    resp = client.get("/api/links", headers={"X-API-Key": "test-key"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_status(client):
    resp = client.get("/api/status", headers={"X-API-Key": "test-key"})
    assert resp.status_code == 200
    assert "pending" in resp.json()


def test_rate_limiting(client):
    """Exceeding 10 requests/minute returns 429."""
    for i in range(10):
        client.post(
            "/api/links",
            json={"url": f"https://example.com/{i}"},
            headers={"X-API-Key": "test-key"},
        )
    resp = client.post(
        "/api/links",
        json={"url": "https://example.com/overflow"},
        headers={"X-API-Key": "test-key"},
    )
    assert resp.status_code == 429
