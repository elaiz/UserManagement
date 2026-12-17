"""DevAuth / admin ping — offline 200 and 401 coverage (USM-8)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
)
from user_admin_service.api.app import create_app


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def test_admin_ping_with_admin_token() -> None:
    token = mint_admin_token()
    with TestClient(create_app()) as client:
        response = client.get(
            "/v1/admin/ping",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is True
        assert body["sub"] == "dev|admin"
        assert body["roles"] == ["admin"]


def test_admin_ping_missing_authorization() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/v1/admin/ping")
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "unauthorized"
        assert "message" in body


def test_admin_ping_garbage_token() -> None:
    with TestClient(create_app()) as client:
        response = client.get(
            "/v1/admin/ping",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
        )
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "unauthorized"
        assert "message" in body


def test_auth0_mode_rejects_devauth_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "auth0")
    token = mint_admin_token()
    with TestClient(create_app()) as client:
        response = client.get(
            "/v1/admin/ping",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "unauthorized"
        assert "message" in body


def test_health_still_unauthenticated() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/v1/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_openapi_includes_bearer_security() -> None:
    with TestClient(create_app()) as client:
        schema = client.get("/openapi.json").json()
        # HTTPBearer dependency registers http bearer scheme for Swagger Authorize
        schemes = schema.get("components", {}).get("securitySchemes", {})
        assert any(
            s.get("type") == "http" and s.get("scheme") == "bearer"
            for s in schemes.values()
        )
