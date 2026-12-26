"""USM-13 — disable or enable a membership or a whole account."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_platform_token,
    mint_token,
    mint_viewer_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.domain import AppId, Organization, Role, UserId, UserStatus

ORG_A = Organization(
    id="org_a",
    name="Org A",
    allowed_apps=(AppId.USM, AppId.MUL),
)
ORG_B = Organization(
    id="org_b",
    name="Org B",
    allowed_apps=(AppId.USM,),
)


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _platform_app(*organizations: Organization):
    app = create_app(seed_organizations=list(organizations) or [ORG_A, ORG_B])
    app.state.platform_privileges.grant("dev|platform")
    return app


def _seed_member(
    app,
    *,
    user_id: str,
    email: str,
    organization_id: str,
    roles: list[Role],
    apps: list[AppId] | None = None,
    status: UserStatus = UserStatus.ACTIVE,
) -> None:
    seed_identity_membership(
        app.state.store,
        user_id=user_id,
        email=email,
        organization_id=organization_id,
        roles=roles,
        apps=apps or [AppId.USM],
        status=status,
    )


def _org_admin_token(sub: str, org_id: str, email: str) -> str:
    return mint_admin_token(org_id=org_id, sub=sub, email=email)


def _membership_body(organization_id: str) -> dict[str, str]:
    return {"scope": "membership", "organization_id": organization_id}


def _listed(client: TestClient, token: str, user_id: str, path: str, **params):
    response = client.get(path, headers=_auth(token), params=params or None)
    assert response.status_code == 200
    return next(row for row in response.json() if row["id"] == user_id)


def _member_token(sub: str, email: str, org_id: str | None = None) -> str:
    return mint_token(
        sub=sub,
        email=email,
        roles=["viewer"],
        permissions=[],
        apps=["usm"],
        org_id=org_id,
    )


def _shared_token(org_id: str | None = None) -> str:
    return _member_token("shared", "shared@example.com", org_id)


def _ping(client: TestClient, token: str) -> int:
    return client.get("/v1/admin/ping", headers=_auth(token)).status_code


def test_org_disable_and_enable_are_membership_scoped() -> None:
    app = _platform_app(ORG_A, ORG_B)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
    )
    _seed_member(
        app,
        user_id="dev|admin-b",
        email="admin-b@local",
        organization_id=ORG_B.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="shared",
        email="shared@example.com",
        organization_id=ORG_A.id,
        roles=[Role.EDITOR],
        apps=[AppId.USM],
    )
    _seed_member(
        app,
        user_id="shared",
        email="shared@example.com",
        organization_id=ORG_B.id,
        roles=[Role.VIEWER],
        apps=[AppId.USM],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    admin_b = _org_admin_token("dev|admin-b", ORG_B.id, "admin-b@local")
    shared_a = _shared_token(ORG_A.id)
    shared_b = _shared_token(ORG_B.id)
    with TestClient(app) as client:
        assert _ping(client, shared_a) == 200

        disabled = client.post(
            "/v1/admin/users/shared/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert disabled.status_code == 204
        assert disabled.content == b""

        again_disabled = client.post(
            "/v1/admin/users/shared/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert again_disabled.status_code == 204
        assert again_disabled.content == b""

        listed_a = _listed(client, admin_a, "shared", "/v1/admin/users")
        assert listed_a["status"] == "disabled"
        listed_b = _listed(client, admin_b, "shared", "/v1/admin/users")
        assert listed_b["status"] == "active"

        ping_a = client.get("/v1/admin/ping", headers=_auth(shared_a))
        assert ping_a.status_code == 403
        assert ping_a.json() == {
            "error": "forbidden",
            "message": "Membership is suspended",
        }
        assert _ping(client, shared_b) == 200

        identity = app.state.directory.get_identity(UserId("shared"))
        assert identity is not None
        assert identity.account_status is UserStatus.ACTIVE

        enabled = client.post(
            "/v1/admin/users/shared/enable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert enabled.status_code == 204
        restored = _listed(client, admin_a, "shared", "/v1/admin/users")
        assert restored["status"] == "active"
        assert _ping(client, shared_a) == 200
        assert _ping(client, shared_b) == 200

        again = client.post(
            "/v1/admin/users/shared/enable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert again.status_code == 204


def test_platform_account_disable_overlays_every_projection() -> None:
    app = _platform_app(ORG_A, ORG_B)
    _seed_member(
        app,
        user_id="shared",
        email="shared@example.com",
        organization_id=ORG_A.id,
        roles=[Role.EDITOR],
    )
    _seed_member(
        app,
        user_id="shared",
        email="shared@example.com",
        organization_id=ORG_B.id,
        roles=[Role.VIEWER],
    )
    platform = mint_platform_token()
    shared_a = _shared_token(ORG_A.id)
    shared_b = _shared_token(ORG_B.id)
    shared_personal = _shared_token()
    with TestClient(app) as client:
        invited = client.post(
            "/v1/platform/users",
            headers=_auth(platform),
            json={
                "email": "solo@example.com",
                "organization_id": None,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert invited.status_code == 201
        independent_id = invited.json()["id"]
        assert invited.json()["status"] == "invited"
        independent_personal = _member_token(independent_id, "solo@example.com")
        assert _ping(client, independent_personal) == 200

        blocked = client.post(
            f"/v1/platform/users/{independent_id}/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert blocked.status_code == 204
        blocked_again = client.post(
            f"/v1/platform/users/{independent_id}/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert blocked_again.status_code == 204
        assert _ping(client, independent_personal) == 403
        independent = _listed(
            client,
            platform,
            independent_id,
            "/v1/platform/users",
            independent=True,
        )
        assert independent["status"] == "disabled"

        identity = app.state.directory.get_identity(UserId(independent_id))
        assert identity is not None
        assert identity.account_status is UserStatus.DISABLED
        assert identity.personal_status is UserStatus.INVITED

        unblocked = client.post(
            f"/v1/platform/users/{independent_id}/enable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert unblocked.status_code == 204
        restored = _listed(
            client,
            platform,
            independent_id,
            "/v1/platform/users",
            independent=True,
        )
        assert restored["status"] == "invited"
        assert _ping(client, independent_personal) == 200

        membership_disabled = client.post(
            "/v1/platform/users/shared/disable",
            headers=_auth(platform),
            json=_membership_body(ORG_A.id),
        )
        assert membership_disabled.status_code == 204

        membership_again = client.post(
            "/v1/platform/users/shared/disable",
            headers=_auth(platform),
            json=_membership_body(ORG_A.id),
        )
        assert membership_again.status_code == 204
        listed_membership = _listed(
            client,
            platform,
            "shared",
            "/v1/platform/users",
            organization_id=ORG_A.id,
        )
        assert listed_membership["status"] == "disabled"

        account_blocked = client.post(
            "/v1/platform/users/shared/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert account_blocked.status_code == 204
        account_blocked_again = client.post(
            "/v1/platform/users/shared/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert account_blocked_again.status_code == 204

        for token in (shared_a, shared_b, shared_personal):
            assert _ping(client, token) == 403
        blocked_ping = client.get("/v1/admin/ping", headers=_auth(shared_b))
        assert blocked_ping.json() == {
            "error": "forbidden",
            "message": "Account is disabled",
        }
        blocked_session = client.get("/v1/admin/session", headers=_auth(shared_b))
        assert blocked_session.status_code == 403

        listed_a = _listed(
            client,
            platform,
            "shared",
            "/v1/platform/users",
            organization_id=ORG_A.id,
        )
        listed_b = _listed(
            client,
            platform,
            "shared",
            "/v1/platform/users",
            organization_id=ORG_B.id,
        )
        assert listed_a["status"] == "disabled"
        assert listed_b["status"] == "disabled"

        shared_identity = app.state.directory.get_identity(UserId("shared"))
        assert shared_identity is not None
        assert shared_identity.account_status is UserStatus.DISABLED
        membership_a = app.state.store.memberships[(UserId("shared"), ORG_A.id)]
        membership_b = app.state.store.memberships[(UserId("shared"), ORG_B.id)]
        assert membership_a.status is UserStatus.DISABLED
        assert membership_b.status is UserStatus.ACTIVE

        account_enabled = client.post(
            "/v1/platform/users/shared/enable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert account_enabled.status_code == 204
        after_a = _listed(
            client,
            platform,
            "shared",
            "/v1/platform/users",
            organization_id=ORG_A.id,
        )
        after_b = _listed(
            client,
            platform,
            "shared",
            "/v1/platform/users",
            organization_id=ORG_B.id,
        )
        assert after_a["status"] == "disabled"
        assert after_b["status"] == "active"
        assert _ping(client, shared_b) == 200
        assert _ping(client, shared_personal) == 200
        assert _ping(client, shared_a) == 403
        session_b = client.get("/v1/admin/session", headers=_auth(shared_b))
        assert session_b.status_code == 200


def test_org_enable_cannot_undo_a_platform_account_block() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member",
        email="member@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    platform = mint_platform_token()
    with TestClient(app) as client:
        blocked = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert blocked.status_code == 204

        local_disable = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert local_disable.status_code == 204

        local_enable = client.post(
            "/v1/admin/users/member/enable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert local_enable.status_code == 204

        listed = _listed(client, admin_a, "member", "/v1/admin/users")
        assert listed["status"] == "disabled"
        identity = app.state.directory.get_identity(UserId("member"))
        assert identity is not None
        assert identity.account_status is UserStatus.DISABLED
        membership = app.state.store.memberships[(UserId("member"), ORG_A.id)]
        assert membership.status is UserStatus.ACTIVE


def test_last_admin_org_disable_is_409_platform_is_allowed() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    token = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    platform = mint_platform_token()
    with TestClient(app) as client:
        blocked = client.post(
            "/v1/admin/users/dev|admin-a/disable",
            headers=_auth(token),
            json=_membership_body(ORG_A.id),
        )
        assert blocked.status_code == 409
        identity = app.state.directory.get_identity(UserId("dev|admin-a"))
        assert identity is not None
        membership = app.state.store.memberships[(UserId("dev|admin-a"), ORG_A.id)]
        assert membership.status is UserStatus.ACTIVE
        assert _ping(client, token) == 200

        allowed = client.post(
            "/v1/platform/users/dev|admin-a/disable",
            headers=_auth(platform),
            json=_membership_body(ORG_A.id),
        )
        assert allowed.status_code == 204
        assert _ping(client, token) == 403

        restored = client.post(
            "/v1/platform/users/dev|admin-a/enable",
            headers=_auth(platform),
            json=_membership_body(ORG_A.id),
        )
        assert restored.status_code == 204
        assert _ping(client, token) == 200


def test_scope_validation_and_authorization() -> None:
    app = _platform_app(ORG_A, ORG_B)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member",
        email="member@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    platform = mint_platform_token()
    org_platform = mint_token(
        sub="dev|platform",
        email="dev-platform@local",
        roles=["admin"],
        permissions=[
            "platform:admin",
            "admin:users",
            "admin:roles",
            "admin:apps",
        ],
        apps=["usm"],
        org_id=ORG_A.id,
    )
    viewer = mint_token(
        sub="dev|viewer",
        email="dev-viewer@local",
        roles=["viewer"],
        permissions=[],
        apps=["usm"],
        org_id=ORG_A.id,
    )
    with TestClient(app) as client:
        missing = client.post(
            "/v1/admin/users/member/disable",
            json=_membership_body(ORG_A.id),
        )
        assert missing.status_code == 401

        viewer_denied = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(viewer),
            json=_membership_body(ORG_A.id),
        )
        assert viewer_denied.status_code == 403

        invalid_scope = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(platform),
            json={"scope": "global"},
        )
        assert invalid_scope.status_code == 422

        missing_scope = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id},
        )
        assert missing_scope.status_code == 422

        missing_org_scope = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(admin_a),
        )
        assert missing_org_scope.status_code == 422

        membership_without_org = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(platform),
            json={"scope": "membership"},
        )
        assert membership_without_org.status_code == 422

        account_with_org = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(platform),
            json={"scope": "account", "organization_id": ORG_A.id},
        )
        assert account_with_org.status_code == 422

        org_account = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(admin_a),
            json={"scope": "account"},
        )
        assert org_account.status_code == 403

        wrong_org = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_B.id),
        )
        assert wrong_org.status_code == 403

        unknown = client.post(
            "/v1/admin/users/missing/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert unknown.status_code == 404

        invited = client.post(
            "/v1/platform/users",
            headers=_auth(platform),
            json={
                "email": "solo@example.com",
                "organization_id": None,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        independent_id = invited.json()["id"]
        independent_as_org = client.post(
            f"/v1/admin/users/{independent_id}/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert independent_as_org.status_code == 404

        org_on_platform = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert org_on_platform.status_code == 403

        platform_with_org = client.post(
            "/v1/platform/users/member/disable",
            headers=_auth(org_platform),
            json=_membership_body(ORG_A.id),
        )
        assert platform_with_org.status_code == 403

        still_active = _listed(client, admin_a, "member", "/v1/admin/users")
        assert still_active["status"] == "active"

        unknown_account = client.post(
            "/v1/platform/users/missing/disable",
            headers=_auth(platform),
            json={"scope": "account"},
        )
        assert unknown_account.status_code == 404


def test_patch_status_still_suspends_membership() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member",
        email="member@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    with TestClient(app) as client:
        suspended = client.patch(
            "/v1/admin/users/member/status",
            headers=_auth(admin_a),
            json={"status": "disabled"},
        )
        assert suspended.status_code == 200
        assert suspended.json()["status"] == "disabled"


def test_disable_audit_omits_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member",
        email="member@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    platform = mint_platform_token()
    with caplog.at_level(logging.INFO, logger="user_admin_service.audit"):
        with TestClient(app) as client:
            disabled = client.post(
                "/v1/admin/users/member/disable",
                headers=_auth(admin_a),
                json=_membership_body(ORG_A.id),
            )
            assert disabled.status_code == 204
            blocked = client.post(
                "/v1/platform/users/member/disable",
                headers=_auth(platform),
                json={"scope": "account"},
            )
            assert blocked.status_code == 204
            denied = client.post(
                "/v1/admin/users/member/disable",
                headers=_auth(mint_viewer_token()),
                json=_membership_body(ORG_A.id),
            )
            assert denied.status_code == 403
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "suspend_membership" in joined
    assert "disable_account" in joined
    assert "denied" in joined
    assert admin_a not in joined
    assert platform not in joined
    assert "member@example.com" not in joined
    assert "Bearer" not in joined


def test_independent_personal_ping_stays_up_after_local_suspend() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member",
        email="member@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    personal = mint_token(
        sub="member",
        email="member@example.com",
        roles=["viewer"],
        permissions=[],
        apps=["usm"],
    )
    with TestClient(app) as client:
        disabled = client.post(
            "/v1/admin/users/member/disable",
            headers=_auth(admin_a),
            json=_membership_body(ORG_A.id),
        )
        assert disabled.status_code == 204
        ping = client.get("/v1/admin/ping", headers=_auth(personal))
        assert ping.status_code == 200
        identity = app.state.directory.get_identity(UserId("member"))
        assert identity is not None
        assert identity.account_status is UserStatus.ACTIVE
        membership = app.state.store.memberships[(UserId("member"), ORG_A.id)]
        assert membership.status is UserStatus.DISABLED


def test_disabled_platform_identity_cannot_use_platform_routes() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|platform",
        email="dev-platform@local",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
        apps=[AppId.USM],
    )
    app.state.platform_privileges.grant("platform-b")
    platform = mint_platform_token()
    other_platform = mint_token(
        sub="platform-b",
        email="platform-b@local",
        roles=["admin"],
        permissions=[
            "platform:admin",
            "admin:users",
            "admin:roles",
            "admin:apps",
        ],
        apps=["usm"],
    )
    with TestClient(app) as client:
        listed = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"organization_id": ORG_A.id},
        )
        assert listed.status_code == 200

        blocked = client.post(
            "/v1/platform/users/dev|platform/disable",
            headers=_auth(other_platform),
            json={"scope": "account"},
        )
        assert blocked.status_code == 204
        assert app.state.platform_privileges.is_granted("dev|platform")

        denied = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"organization_id": ORG_A.id},
        )
        assert denied.status_code == 403
        identity = app.state.directory.get_identity(UserId("dev|platform"))
        assert identity is not None
        assert identity.account_status is UserStatus.DISABLED

        restored = client.post(
            "/v1/platform/users/dev|platform/enable",
            headers=_auth(other_platform),
            json={"scope": "account"},
        )
        assert restored.status_code == 204
        allowed = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"organization_id": ORG_A.id},
        )
        assert allowed.status_code == 200
