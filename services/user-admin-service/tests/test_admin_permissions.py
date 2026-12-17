"""USM-17 — HTTP 401 without token, 403 without admin permission, 200 with admin."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_viewer_token,
)
from user_admin_service.api.app import create_app

INVITE_BODY = {
    "email": "new.user@example.com",
    "organization_id": "org_local",
    "roles": ["viewer"],
    "apps": ["usm"],
}

PROTECTED_ROUTES: list[tuple[str, str, dict | None]] = [
    ("POST", "/v1/admin/users", INVITE_BODY),
    ("GET", "/v1/admin/users", None),
    ("PATCH", "/v1/admin/users/user-does-not-matter/roles", {"roles": ["editor"]}),
    ("PATCH", "/v1/admin/users/user-does-not-matter/apps", {"apps": ["usm", "mul"]}),
]


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def _request(
    client: TestClient,
    method: str,
    path: str,
    *,
    token: str | None,
    json_body: dict | None,
):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.request(method, path, headers=headers, json=json_body)


@pytest.mark.parametrize(("method", "path", "body"), PROTECTED_ROUTES)
def test_protected_route_missing_token_is_401(
    method: str, path: str, body: dict | None
) -> None:
    with TestClient(create_app()) as client:
        response = _request(client, method, path, token=None, json_body=body)
        assert response.status_code == 401
        assert response.json()["error"] == "unauthorized"
        assert "message" in response.json()


@pytest.mark.parametrize(("method", "path", "body"), PROTECTED_ROUTES)
def test_protected_route_viewer_token_is_403(
    method: str, path: str, body: dict | None
) -> None:
    token = mint_viewer_token()
    with TestClient(create_app()) as client:
        response = _request(client, method, path, token=token, json_body=body)
        assert response.status_code == 403
        payload = response.json()
        assert payload["error"] == "forbidden"
        assert "message" in payload


def test_admin_invite_list_roles_apps_succeed() -> None:
    token = mint_admin_token()
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(create_app()) as client:
        invite = client.post("/v1/admin/users", headers=headers, json=INVITE_BODY)
        assert invite.status_code == 201
        invited = invite.json()
        assert invited["email"] == INVITE_BODY["email"]
        assert invited["status"] == "invited"
        user_id = invited["id"]

        listed = client.get("/v1/admin/users", headers=headers)
        assert listed.status_code == 200
        assert any(u["id"] == user_id for u in listed.json())

        roles = client.patch(
            f"/v1/admin/users/{user_id}/roles",
            headers=headers,
            json={"roles": ["editor", "admin"]},
        )
        assert roles.status_code == 200
        assert roles.json()["roles"] == ["editor", "admin"]

        apps = client.patch(
            f"/v1/admin/users/{user_id}/apps",
            headers=headers,
            json={"apps": ["usm", "mul"]},
        )
        assert apps.status_code == 200
        assert apps.json()["apps"] == ["usm", "mul"]


def test_admin_ping_still_allows_viewer_without_permissions() -> None:
    """Ping checks identity only — viewer must get 200, not 403."""
    token = mint_viewer_token()
    with TestClient(create_app()) as client:
        response = client.get(
            "/v1/admin/ping",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json()["sub"] == "dev|viewer"


def test_openapi_documents_403_on_permission_routes() -> None:
    with TestClient(create_app()) as client:
        schema = client.get("/openapi.json").json()
        paths = schema["paths"]
        for path_key in (
            "/v1/admin/users",
            "/v1/admin/users/{user_id}/roles",
            "/v1/admin/users/{user_id}/apps",
        ):
            for operation in paths[path_key].values():
                assert "403" in operation.get("responses", {})
