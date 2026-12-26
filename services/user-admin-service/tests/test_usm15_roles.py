"""USM-15 — replace viewer, editor, or admin roles in one explicit scope."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.auth0 import replace_scoped_roles
from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_platform_token,
    mint_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.domain import AppId, Organization, Role, UserStatus

ORG_A = Organization(id="org_a", name="Org A")
ORG_B = Organization(id="org_b", name="Org B")

ADMIN_A = "dev|admin-a"
ADMIN_A2 = "admin-a2"
SHARED = "dev|shared"
ONLY_B = "dev|only-b"
VIEWER_A = "dev|viewer-a"
USER_KEYS = {"id", "email", "organization_id", "roles", "apps", "status"}


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed(app, user_id: str, email: str, org_id: str, roles, apps) -> None:
    seed_identity_membership(
        app.state.store,
        user_id=user_id,
        email=email,
        organization_id=org_id,
        roles=roles,
        apps=apps,
        status=UserStatus.ACTIVE,
    )


def _build_app():
    app = create_app(seed_organizations=[ORG_A, ORG_B])
    _seed(app, ADMIN_A, "admin-a@local", ORG_A.id, [Role.ADMIN], [AppId.USM])
    _seed(app, ADMIN_A2, "admin-a2@local", ORG_A.id, [Role.ADMIN], [AppId.USM])
    _seed(
        app,
        SHARED,
        "shared@example.com",
        ORG_A.id,
        [Role.VIEWER],
        [AppId.USM, AppId.MUL],
    )
    _seed(app, SHARED, "shared@example.com", ORG_B.id, [Role.VIEWER], [AppId.USM])
    _seed(app, ONLY_B, "only-b@example.com", ORG_B.id, [Role.VIEWER], [AppId.USM])
    _seed(app, VIEWER_A, "viewer-a@local", ORG_A.id, [Role.VIEWER], [AppId.USM])
    app.state.platform_privileges.grant("dev|platform")
    return app


def _admin_a() -> str:
    return mint_admin_token(org_id=ORG_A.id, sub=ADMIN_A, email="admin-a@local")


def _platform_member(client: TestClient, user_id: str, org_id: str) -> dict:
    listed = client.get(
        "/v1/platform/users",
        headers=_auth(mint_platform_token()),
        params={"organization_id": org_id},
    )
    assert listed.status_code == 200
    return next(user for user in listed.json() if user["id"] == user_id)


def test_put_editor_replaces_only_that_membership() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["editor"]},
        )
        assert response.status_code == 200
        body = response.json()
        assert set(body) == USER_KEYS
        assert body["organization_id"] == ORG_A.id
        assert body["roles"] == ["editor"]
        assert body["apps"] == ["usm", "mul"]

        listed = client.get("/v1/admin/users", headers=_auth(_admin_a())).json()
        shared_a = next(user for user in listed if user["id"] == SHARED)
        assert shared_a["roles"] == ["editor"]

        shared_b = _platform_member(client, SHARED, ORG_B.id)
        assert shared_b["roles"] == ["viewer"]
        assert shared_b["apps"] == ["usm"]


@pytest.mark.parametrize("roles", [["superuser"], ["owner"], ["superadmin"], []])
def test_invalid_roles_return_422_on_both_routes(roles: list[str]) -> None:
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": roles},
        )
        platform = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "roles": roles},
        )
        for response in (org, platform):
            assert response.status_code == 422
            assert response.json()["error"] == "validation_error"
        assert _platform_member(client, SHARED, ORG_A.id)["roles"] == ["viewer"]


@pytest.mark.parametrize("name", ["platform:admin", "Super Administrator"])
def test_platform_authority_is_never_assignable(name: str) -> None:
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": [name]},
        )
        platform = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "roles": [name]},
        )
        assert org.status_code == 403
        assert platform.status_code == 403


def test_unknown_user_in_scope_returns_404() -> None:
    with TestClient(_build_app()) as client:
        missing = client.put(
            "/v1/admin/users/does-not-exist/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["editor"]},
        )
        other_org = client.put(
            f"/v1/admin/users/{ONLY_B}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["editor"]},
        )
        platform = client.put(
            f"/v1/platform/users/{ONLY_B}/roles",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "roles": ["editor"]},
        )
        for response in (missing, other_org, platform):
            assert response.status_code == 404
            assert response.json()["error"] == "not_found"
        assert "organization" not in other_org.json()["message"].lower()
        assert _platform_member(client, ONLY_B, ORG_B.id)["roles"] == ["viewer"]


@pytest.mark.parametrize("organization_id", [ORG_B.id, None])
def test_org_admin_cannot_select_another_scope(organization_id: str | None) -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"organization_id": organization_id, "roles": ["editor"]},
        )
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"
        assert _platform_member(client, SHARED, ORG_A.id)["roles"] == ["viewer"]
        assert _platform_member(client, SHARED, ORG_B.id)["roles"] == ["viewer"]


def test_org_admin_matching_organization_id_is_allowed() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"organization_id": ORG_A.id, "roles": ["editor"]},
        )
        assert response.status_code == 200
        assert response.json()["roles"] == ["editor"]


def test_org_admin_cannot_add_or_remove_admin() -> None:
    with TestClient(_build_app()) as client:
        promote = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["admin"]},
        )
        demote = client.put(
            f"/v1/admin/users/{ADMIN_A2}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["editor"]},
        )
        assert promote.status_code == 403
        assert demote.status_code == 403
        assert _platform_member(client, SHARED, ORG_A.id)["roles"] == ["viewer"]
        assert _platform_member(client, ADMIN_A2, ORG_A.id)["roles"] == ["admin"]


def test_viewer_without_admin_roles_is_403() -> None:
    token = mint_token(
        sub=VIEWER_A,
        email="viewer-a@local",
        roles=["viewer"],
        permissions=["admin:users"],
        apps=["usm"],
        org_id=ORG_A.id,
    )
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(token),
            json={"roles": ["editor"]},
        )
        assert response.status_code == 403


def test_missing_auth_is_401_on_both_routes() -> None:
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{SHARED}/roles", json={"roles": ["editor"]}
        )
        platform = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            json={"organization_id": ORG_A.id, "roles": ["editor"]},
        )
        assert org.status_code == 401
        assert platform.status_code == 401


def test_platform_admin_confers_and_revokes_org_admin() -> None:
    platform = mint_platform_token()
    with TestClient(_build_app()) as client:
        conferred = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id, "roles": ["admin"]},
        )
        assert conferred.status_code == 200
        assert conferred.json()["roles"] == ["admin"]
        assert conferred.json()["organization_id"] == ORG_A.id
        assert conferred.json()["apps"] == ["usm", "mul"]
        shared_b = _platform_member(client, SHARED, ORG_B.id)
        assert shared_b["roles"] == ["viewer"]
        assert shared_b["apps"] == ["usm"]

        revoked = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id, "roles": ["editor"]},
        )
        assert revoked.status_code == 200
        assert revoked.json()["roles"] == ["editor"]


def test_delegated_admin_changes_viewer_and_editor() -> None:
    with TestClient(_build_app()) as client:
        to_editor = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["editor"]},
        )
        to_viewer = client.put(
            f"/v1/admin/users/{SHARED}/roles",
            headers=_auth(_admin_a()),
            json={"roles": ["viewer", "viewer"]},
        )
        assert to_editor.status_code == 200
        assert to_viewer.status_code == 200
        assert to_viewer.json()["roles"] == ["viewer"]


def test_platform_scope_key_is_required() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_auth(mint_platform_token()),
            json={"roles": ["editor"]},
        )
        assert response.status_code == 422
        assert response.json()["error"] == "validation_error"


def test_openapi_documents_put_roles_and_deprecates_patch() -> None:
    with TestClient(_build_app()) as client:
        schema = client.get("/openapi.json").json()
    for path in (
        "/v1/admin/users/{user_id}/roles",
        "/v1/platform/users/{user_id}/roles",
    ):
        put = schema["paths"][path]["put"]
        assert {"401", "403", "404", "422"} <= set(put["responses"])
        assert "scope" in put["description"].lower()
        assert schema["paths"][path]["patch"].get("deprecated") is True
    assert [role.value for role in Role] == ["viewer", "editor", "admin"]


def test_replace_scoped_roles_touches_only_target_scope() -> None:
    metadata = {
        "elaiz": {
            "personal": {"status": "active", "roles": ["viewer"], "apps": ["usm"]},
            "organizations": {
                "org_a": {"status": "active", "roles": ["viewer"], "apps": ["usm"]},
                "org_b": {
                    "status": "disabled",
                    "roles": ["admin"],
                    "apps": ["usm", "mul"],
                },
            },
            "platform_granted": False,
        },
        "other": {"kept": True},
    }

    updated = replace_scoped_roles(metadata, "org_a", [Role.EDITOR])
    assert updated["elaiz"]["organizations"]["org_a"] == {
        "status": "active",
        "roles": ["editor"],
        "apps": ["usm"],
    }
    assert updated["elaiz"]["organizations"]["org_b"] == (
        metadata["elaiz"]["organizations"]["org_b"]
    )
    assert updated["elaiz"]["personal"] == metadata["elaiz"]["personal"]
    assert updated["elaiz"]["platform_granted"] is False
    assert updated["other"] == {"kept": True}
    assert "roles" not in updated
    assert "apps" not in updated
    assert metadata["elaiz"]["organizations"]["org_a"]["roles"] == ["viewer"]

    personal = replace_scoped_roles(metadata, None, [Role.ADMIN])
    assert personal["elaiz"]["personal"]["roles"] == ["admin"]
    assert personal["elaiz"]["organizations"] == metadata["elaiz"]["organizations"]

    with pytest.raises(KeyError):
        replace_scoped_roles(metadata, "org_missing", [Role.VIEWER])
