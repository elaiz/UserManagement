"""USM-16 — grant or revoke usm / mul (MultiProcessor) apps in one explicit scope."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.auth0 import replace_scoped_apps
from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_platform_token,
    mint_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.domain import (
    AppId,
    Email,
    Identity,
    Organization,
    Role,
    UserId,
    UserStatus,
)

ORG_A = Organization(id="org_a", name="Org A")
ORG_B = Organization(id="org_b", name="Org B")
ORG_C = Organization(id="org_c", name="Org C", allowed_apps=(AppId.USM,))

ADMIN_A = "dev|admin-a"
ADMIN_A2 = "admin-a2"
SHARED = "dev|shared"
ONLY_B = "dev|only-b"
VIEWER_A = "dev|viewer-a"
SUSPENDED_A = "dev|suspended-a"
ADMIN_C = "dev|admin-c"
MEMBER_C = "dev|member-c"
INDEPENDENT = "dev|independent"
USER_KEYS = {"id", "email", "organization_id", "roles", "apps", "status"}


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed(
    app, user_id: str, email: str, org_id: str, roles, apps, status=UserStatus.ACTIVE
) -> None:
    seed_identity_membership(
        app.state.store,
        user_id=user_id,
        email=email,
        organization_id=org_id,
        roles=roles,
        apps=apps,
        status=status,
    )


def _build_app():
    app = create_app(seed_organizations=[ORG_A, ORG_B, ORG_C])
    _seed(app, ADMIN_A, "admin-a@local", ORG_A.id, [Role.ADMIN], [AppId.USM])
    _seed(app, ADMIN_A2, "admin-a2@local", ORG_A.id, [Role.ADMIN], [AppId.USM])
    _seed(app, SHARED, "shared@example.com", ORG_A.id, [Role.VIEWER], [AppId.USM])
    _seed(app, SHARED, "shared@example.com", ORG_B.id, [Role.VIEWER], [AppId.USM])
    identities = app.state.store.identities
    identities[UserId(SHARED)] = replace(
        identities[UserId(SHARED)], personal_apps=(AppId.USM,)
    )
    _seed(app, ONLY_B, "only-b@example.com", ORG_B.id, [Role.VIEWER], [AppId.USM])
    _seed(app, VIEWER_A, "viewer-a@local", ORG_A.id, [Role.VIEWER], [AppId.USM])
    _seed(
        app,
        SUSPENDED_A,
        "suspended-a@example.com",
        ORG_A.id,
        [Role.VIEWER],
        [AppId.USM],
        status=UserStatus.DISABLED,
    )
    _seed(app, ADMIN_C, "admin-c@local", ORG_C.id, [Role.ADMIN], [AppId.USM])
    _seed(app, MEMBER_C, "member-c@example.com", ORG_C.id, [Role.VIEWER], [AppId.USM])
    identities[UserId(INDEPENDENT)] = Identity(
        id=UserId(INDEPENDENT),
        email=Email("independent@example.com"),
        personal_roles=(Role.VIEWER,),
        personal_apps=(AppId.USM,),
        personal_status=UserStatus.ACTIVE,
    )
    app.state.store.emails["independent@example.com"] = UserId(INDEPENDENT)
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


def _personal_apps(client: TestClient, user_id: str) -> tuple[AppId, ...]:
    identity = client.app.state.store.identities[UserId(user_id)]
    return identity.personal_apps


def test_put_mul_then_get_shows_mul() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 200
        body = response.json()
        assert set(body) == USER_KEYS
        assert body["organization_id"] == ORG_A.id
        assert body["apps"] == ["mul"]
        assert body["roles"] == ["viewer"]

        listed = client.get("/v1/admin/users", headers=_auth(_admin_a())).json()
        shared_a = next(user for user in listed if user["id"] == SHARED)
        assert shared_a["apps"] == ["mul"]

        assert _platform_member(client, SHARED, ORG_B.id)["apps"] == ["usm"]
        assert _personal_apps(client, SHARED) == (AppId.USM,)


def test_put_empty_clears_only_selected_scope() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"apps": []},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["apps"] == []
        assert body["roles"] == ["viewer"]
        assert body["status"] == "active"

        shared_a = _platform_member(client, SHARED, ORG_A.id)
        assert shared_a["apps"] == []
        assert shared_a["roles"] == ["viewer"]
        assert _platform_member(client, SHARED, ORG_B.id)["apps"] == ["usm"]
        assert _personal_apps(client, SHARED) == (AppId.USM,)
        assert client.app.state.directory.get_identity(UserId(SHARED)) is not None


def test_platform_personal_scope() -> None:
    platform = mint_platform_token()
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/platform/users/{INDEPENDENT}/apps",
            headers=_auth(platform),
            json={"organization_id": None, "apps": ["mul"]},
        )
        assert response.status_code == 200
        assert set(response.json()) == USER_KEYS
        assert response.json()["organization_id"] is None
        assert response.json()["apps"] == ["mul"]
        assert response.json()["roles"] == ["viewer"]
        assert _personal_apps(client, INDEPENDENT) == (AppId.MUL,)

        cleared = client.put(
            f"/v1/platform/users/{INDEPENDENT}/apps",
            headers=_auth(platform),
            json={"organization_id": None, "apps": []},
        )
        assert cleared.status_code == 200
        assert cleared.json()["apps"] == []

        # Personal grants coexist with memberships (USM-31).
        member = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_auth(platform),
            json={"organization_id": None, "apps": ["mul"]},
        )
        assert member.status_code == 200
        assert member.json()["organization_id"] is None
        assert member.json()["apps"] == ["mul"]
        assert _personal_apps(client, SHARED) == (AppId.MUL,)
        assert _platform_member(client, SHARED, ORG_A.id)["apps"] == ["usm"]
        assert _platform_member(client, SHARED, ORG_B.id)["apps"] == ["usm"]


def test_platform_grants_org_scope_including_suspended_member() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/platform/users/{SUSPENDED_A}/apps",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "apps": ["usm", "mul"]},
        )
        assert response.status_code == 200
        assert response.json()["apps"] == ["usm", "mul"]
        assert response.json()["status"] == "disabled"


@pytest.mark.parametrize("apps", [["desktop"], ["website"], ["MUL"]])
def test_unknown_app_returns_422_on_both_routes(apps: list[str]) -> None:
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"apps": apps},
        )
        platform = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "apps": apps},
        )
        for response in (org, platform):
            assert response.status_code == 422
            assert response.json()["error"] == "validation_error"
        assert _platform_member(client, SHARED, ORG_A.id)["apps"] == ["usm"]


def test_platform_scope_key_is_required() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_auth(mint_platform_token()),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 422
        assert response.json()["error"] == "validation_error"


def test_missing_auth_is_401_on_both_routes() -> None:
    with TestClient(_build_app()) as client:
        org = client.put(f"/v1/admin/users/{SHARED}/apps", json={"apps": ["mul"]})
        platform = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            json={"organization_id": ORG_A.id, "apps": ["mul"]},
        )
        assert org.status_code == 401
        assert platform.status_code == 401


def test_viewer_without_admin_apps_is_403() -> None:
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
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(token),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 403


def test_org_admin_token_on_platform_route_is_403() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"organization_id": ORG_A.id, "apps": ["mul"]},
        )
        assert response.status_code == 403
        assert _platform_member(client, SHARED, ORG_A.id)["apps"] == ["usm"]


@pytest.mark.parametrize("organization_id", [ORG_B.id, None])
def test_org_admin_cannot_select_another_scope(organization_id: str | None) -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"organization_id": organization_id, "apps": ["mul"]},
        )
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"
        assert _platform_member(client, SHARED, ORG_A.id)["apps"] == ["usm"]
        assert _platform_member(client, SHARED, ORG_B.id)["apps"] == ["usm"]
        assert _personal_apps(client, SHARED) == (AppId.USM,)


def test_org_admin_matching_organization_id_is_allowed() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"organization_id": ORG_A.id, "apps": ["usm", "mul"]},
        )
        assert response.status_code == 200
        assert response.json()["apps"] == ["usm", "mul"]


def test_org_admin_cannot_manage_suspended_member() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{SUSPENDED_A}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"
        assert _platform_member(client, SUSPENDED_A, ORG_A.id)["apps"] == ["usm"]


def test_requests_beyond_allowed_apps_are_403() -> None:
    admin_c = mint_admin_token(org_id=ORG_C.id, sub=ADMIN_C, email="admin-c@local")
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{MEMBER_C}/apps",
            headers=_auth(admin_c),
            json={"apps": ["usm", "mul"]},
        )
        platform = client.put(
            f"/v1/platform/users/{MEMBER_C}/apps",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_C.id, "apps": ["mul"]},
        )
        assert org.status_code == 403
        assert platform.status_code == 403
        assert _platform_member(client, MEMBER_C, ORG_C.id)["apps"] == ["usm"]


def test_org_admin_cannot_remove_usm_from_admin() -> None:
    with TestClient(_build_app()) as client:
        response = client.put(
            f"/v1/admin/users/{ADMIN_A2}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 403
        assert _platform_member(client, ADMIN_A2, ORG_A.id)["apps"] == ["usm"]


def test_unknown_or_out_of_scope_user_is_404() -> None:
    with TestClient(_build_app()) as client:
        missing = client.put(
            "/v1/admin/users/does-not-exist/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul"]},
        )
        other_org = client.put(
            f"/v1/admin/users/{ONLY_B}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul"]},
        )
        platform = client.put(
            f"/v1/platform/users/{ONLY_B}/apps",
            headers=_auth(mint_platform_token()),
            json={"organization_id": ORG_A.id, "apps": ["mul"]},
        )
        for response in (missing, other_org, platform):
            assert response.status_code == 404
            assert response.json()["error"] == "not_found"
        assert "organization" not in other_org.json()["message"].lower()
        assert _platform_member(client, ONLY_B, ORG_B.id)["apps"] == ["usm"]


def test_app_grant_never_elevates_to_admin() -> None:
    with TestClient(_build_app()) as client:
        granted = client.put(
            f"/v1/admin/users/{VIEWER_A}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["usm", "mul"]},
        )
        assert granted.status_code == 200
        assert granted.json()["roles"] == ["viewer"]
        assert granted.json()["apps"] == ["usm", "mul"]

        forged = mint_token(
            sub=VIEWER_A,
            email="viewer-a@local",
            roles=["admin"],
            permissions=["admin:apps"],
            apps=["usm", "mul"],
            org_id=ORG_A.id,
        )
        response = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(forged),
            json={"apps": ["mul"]},
        )
        assert response.status_code == 403
        assert _platform_member(client, SHARED, ORG_A.id)["apps"] == ["usm"]
        assert _platform_member(client, VIEWER_A, ORG_A.id)["roles"] == ["viewer"]


def test_duplicates_removed_in_order() -> None:
    with TestClient(_build_app()) as client:
        org = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=_auth(_admin_a()),
            json={"apps": ["mul", "usm", "mul"]},
        )
        platform = client.put(
            f"/v1/platform/users/{INDEPENDENT}/apps",
            headers=_auth(mint_platform_token()),
            json={"organization_id": None, "apps": ["mul", "mul"]},
        )
        assert org.status_code == 200
        assert org.json()["apps"] == ["mul", "usm"]
        assert platform.status_code == 200
        assert platform.json()["apps"] == ["mul"]


def test_openapi_documents_put_apps_and_deprecates_patch() -> None:
    with TestClient(_build_app()) as client:
        schema = client.get("/openapi.json").json()
    for path in (
        "/v1/admin/users/{user_id}/apps",
        "/v1/platform/users/{user_id}/apps",
    ):
        put = schema["paths"][path]["put"]
        assert {"401", "403", "404", "422"} <= set(put["responses"])
        assert "scope" in put["description"].lower()
        assert "multiprocessor" in put["description"].lower()
        assert schema["paths"][path]["patch"].get("deprecated") is True
    assert [app.value for app in AppId] == ["usm", "mul"]


def test_replace_scoped_apps_touches_only_target_scope() -> None:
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

    updated = replace_scoped_apps(metadata, "org_a", [AppId.MUL])
    assert updated["elaiz"]["organizations"]["org_a"] == {
        "status": "active",
        "roles": ["viewer"],
        "apps": ["mul"],
    }
    assert updated["elaiz"]["organizations"]["org_b"] == (
        metadata["elaiz"]["organizations"]["org_b"]
    )
    assert updated["elaiz"]["personal"] == metadata["elaiz"]["personal"]
    assert updated["elaiz"]["platform_granted"] is False
    assert updated["other"] == {"kept": True}
    assert "roles" not in updated
    assert "apps" not in updated
    assert metadata["elaiz"]["organizations"]["org_a"]["apps"] == ["usm"]

    cleared = replace_scoped_apps(metadata, "org_b", [])
    assert cleared["elaiz"]["organizations"]["org_b"]["apps"] == []
    assert cleared["elaiz"]["organizations"]["org_b"]["roles"] == ["admin"]

    personal = replace_scoped_apps(metadata, None, [AppId.USM, AppId.MUL])
    assert personal["elaiz"]["personal"]["apps"] == ["usm", "mul"]
    assert personal["elaiz"]["organizations"] == metadata["elaiz"]["organizations"]

    with pytest.raises(KeyError):
        replace_scoped_apps(metadata, "org_missing", [AppId.USM])
