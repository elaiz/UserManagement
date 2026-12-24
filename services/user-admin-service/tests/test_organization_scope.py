"""Admin routes stay inside the authenticated principal's organization."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.application import get_user, invite_user
from user_admin_service.domain import AppId, Email, Organization, Role, UserId, UserStatus

LOCAL = Organization(id="org_local", name="Local Dev Org")
OTHER = Organization(id="org_other", name="Other Org")

INVITE_OTHER = {
    "email": "foreign@example.com",
    "organization_id": OTHER.id,
    "roles": ["viewer"],
    "apps": ["usm"],
}


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_admin_membership(app, organization_id: str) -> None:
    seed_identity_membership(
        app.state.store,
        user_id="dev|admin",
        email="dev-admin@local",
        organization_id=organization_id,
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
        status=UserStatus.ACTIVE,
    )


def test_invite_into_another_organization_is_403(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    app = create_app(seed_organizations=[LOCAL, OTHER])
    token = mint_admin_token(org_id=LOCAL.id)

    with TestClient(app) as client:
        response = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json=INVITE_OTHER,
        )
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"

        listed = client.get("/v1/admin/users", headers=_auth(token))
        assert listed.status_code == 200
        assert all(user["email"] != "foreign@example.com" for user in listed.json())
        assert all(user["organization_id"] == LOCAL.id for user in listed.json())


def test_list_returns_only_the_principal_organization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    app = create_app(seed_organizations=[LOCAL, OTHER])
    _seed_admin_membership(app, OTHER.id)
    foreign = invite_user(
        app.state.invitation,
        app.state.organizations,
        Email("foreign@example.com"),
        OTHER.id,
        [Role.VIEWER],
        [AppId.USM],
    )
    local_token = mint_admin_token(org_id=LOCAL.id)
    other_token = mint_admin_token(org_id=OTHER.id)

    with TestClient(app) as client:
        created = client.post(
            "/v1/admin/users",
            headers=_auth(local_token),
            json={
                "email": "local@example.com",
                "organization_id": LOCAL.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert created.status_code == 201
        local_id = created.json()["id"]

        local_list = client.get("/v1/admin/users", headers=_auth(local_token))
        assert local_list.status_code == 200
        local_ids = [user["id"] for user in local_list.json()]
        assert local_id in local_ids
        assert str(foreign.id) not in local_ids
        assert all(
            user["organization_id"] == LOCAL.id for user in local_list.json()
        )

        other_list = client.get("/v1/admin/users", headers=_auth(other_token))
        assert other_list.status_code == 200
        other_ids = [user["id"] for user in other_list.json()]
        assert str(foreign.id) in other_ids
        assert local_id not in other_ids
        assert all(
            user["organization_id"] == OTHER.id for user in other_list.json()
        )


def test_updates_for_another_organization_are_404_and_do_not_apply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    app = create_app(seed_organizations=[LOCAL, OTHER])
    _seed_admin_membership(app, OTHER.id)
    foreign = invite_user(
        app.state.invitation,
        app.state.organizations,
        Email("foreign@example.com"),
        OTHER.id,
        [Role.VIEWER],
        [AppId.USM],
    )
    local_token = mint_admin_token(org_id=LOCAL.id)
    other_token = mint_admin_token(org_id=OTHER.id)

    with TestClient(app) as client:
        roles = client.patch(
            f"/v1/admin/users/{foreign.id}/roles",
            headers=_auth(local_token),
            json={"roles": ["admin"]},
        )
        apps = client.patch(
            f"/v1/admin/users/{foreign.id}/apps",
            headers=_auth(local_token),
            json={"apps": ["mul"]},
        )
        assert roles.status_code == 404
        assert apps.status_code == 404
        assert roles.json()["error"] == "not_found"
        assert apps.json()["error"] == "not_found"
        assert "organization" not in roles.json()["message"].lower()

        stored = get_user(app.state.directory, UserId(str(foreign.id)))
        assert stored is not None
        assert stored.roles == (Role.VIEWER,)
        assert stored.apps == (AppId.USM,)

        updated = client.patch(
            f"/v1/admin/users/{foreign.id}/roles",
            headers=_auth(other_token),
            json={"roles": ["editor"]},
        )
        assert updated.status_code == 200
        assert updated.json()["roles"] == ["editor"]


def test_principal_without_organization_is_403(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    token = mint_admin_token(org_id="")

    with TestClient(create_app()) as client:
        invite = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "new.user@example.com",
                "organization_id": LOCAL.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        listed = client.get("/v1/admin/users", headers=_auth(token))
        roles = client.patch(
            "/v1/admin/users/anyone/roles",
            headers=_auth(token),
            json={"roles": ["admin"]},
        )
        assert invite.status_code == 403
        assert listed.status_code == 403
        assert roles.status_code == 403
        assert invite.json()["error"] == "forbidden"
