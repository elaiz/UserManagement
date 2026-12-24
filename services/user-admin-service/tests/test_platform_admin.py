"""USM-29 — platform privilege, memberships, and personal accounts."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_independent_token,
    mint_platform_token,
    mint_token,
    mint_viewer_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.application import get_user
from user_admin_service.domain import (
    AppId,
    Membership,
    Organization,
    Role,
    UserId,
    UserStatus,
)

ORG_A = Organization(id="org_a", name="Org A")
ORG_B = Organization(id="org_b", name="Org B")
LOCAL = Organization(id="org_local", name="Local Dev Org")


@pytest.fixture(autouse=True)
def _devauth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _admin_token(sub: str, org_id: str, email: str) -> str:
    return mint_admin_token(org_id=org_id, sub=sub, email=email)


def _seed_admin(app, sub: str, email: str, organization_id: str) -> None:
    seed_identity_membership(
        app.state.store,
        user_id=sub,
        email=email,
        organization_id=organization_id,
        roles=[Role.ADMIN],
        apps=[AppId.USM],
        status=UserStatus.ACTIVE,
    )


def _seed_shared_member(app, user_id: str, email: str) -> None:
    seed_identity_membership(
        app.state.store,
        user_id=user_id,
        email=email,
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
        apps=[AppId.USM],
        status=UserStatus.ACTIVE,
    )
    seed_identity_membership(
        app.state.store,
        user_id=user_id,
        email=email,
        organization_id=ORG_B.id,
        roles=[Role.VIEWER],
        apps=[AppId.USM],
        status=UserStatus.ACTIVE,
    )


def test_platform_admin_invites_across_orgs_and_independently() -> None:
    app = create_app(seed_organizations=[ORG_A, ORG_B])
    app.state.platform_privileges.grant("dev|platform")
    token = mint_platform_token()
    with TestClient(app) as client:
        first = client.post(
            "/v1/platform/users",
            headers=_auth(token),
            json={
                "email": "member-a@example.com",
                "organization_id": ORG_A.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert first.status_code == 201

        second = client.post(
            "/v1/platform/users",
            headers=_auth(token),
            json={
                "email": "member-b@example.com",
                "organization_id": ORG_B.id,
                "roles": ["editor"],
                "apps": ["usm"],
            },
        )
        assert second.status_code == 201
        assert second.json()["organization_id"] == ORG_B.id
        assert second.json()["roles"] == ["editor"]

        existing = client.post(
            "/v1/platform/users",
            headers=_auth(token),
            json={
                "email": "member-a@example.com",
                "organization_id": ORG_B.id,
                "roles": ["editor"],
                "apps": ["usm"],
            },
        )
        assert existing.status_code == 409
        assert existing.json()["error"] == "conflict"

        independent = client.post(
            "/v1/platform/users",
            headers=_auth(token),
            json={
                "email": "solo@example.com",
                "organization_id": None,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert independent.status_code == 201
        assert independent.json()["organization_id"] is None

        listed_a = client.get(
            "/v1/platform/users",
            headers=_auth(token),
            params={"organization_id": ORG_A.id},
        )
        listed_b = client.get(
            "/v1/platform/users",
            headers=_auth(token),
            params={"organization_id": ORG_B.id},
        )
        listed_independent = client.get(
            "/v1/platform/users",
            headers=_auth(token),
            params={"independent": True},
        )
        assert listed_a.status_code == 200
        assert any(user["email"] == "member-a@example.com" for user in listed_a.json())
        assert any(user["email"] == "member-b@example.com" for user in listed_b.json())
        assert any(
            user["email"] == "solo@example.com" for user in listed_independent.json()
        )


def test_two_org_admins_are_isolated() -> None:
    app = create_app(seed_organizations=[ORG_A, ORG_B])
    _seed_admin(app, "dev|admin-a", "admin-a@local", ORG_A.id)
    _seed_admin(app, "dev|admin-b", "admin-b@local", ORG_B.id)
    token_a = _admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    token_b = _admin_token("dev|admin-b", ORG_B.id, "admin-b@local")

    with TestClient(app) as client:
        invited_a = client.post(
            "/v1/admin/users",
            headers=_auth(token_a),
            json={
                "email": "a-user@example.com",
                "organization_id": ORG_A.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        invited_b = client.post(
            "/v1/admin/users",
            headers=_auth(token_b),
            json={
                "email": "b-user@example.com",
                "organization_id": ORG_B.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert invited_a.status_code == 201
        assert invited_b.status_code == 201
        user_a = invited_a.json()["id"]
        user_b = invited_b.json()["id"]

        list_a = client.get("/v1/admin/users", headers=_auth(token_a)).json()
        list_b = client.get("/v1/admin/users", headers=_auth(token_b)).json()
        assert {user["id"] for user in list_a} >= {user_a, "dev|admin-a"}
        assert user_b not in {user["id"] for user in list_a}
        assert {user["id"] for user in list_b} >= {user_b, "dev|admin-b"}
        assert user_a not in {user["id"] for user in list_b}

        cross = client.patch(
            f"/v1/admin/users/{user_b}/roles",
            headers=_auth(token_a),
            json={"roles": ["admin"]},
        )
        assert cross.status_code == 404
        assert "organization" not in cross.json()["message"].lower()


def test_shared_member_does_not_union_memberships() -> None:
    app = create_app(seed_organizations=[ORG_A, ORG_B])
    _seed_admin(app, "dev|admin-a", "admin-a@local", ORG_A.id)
    token_a = _admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    platform = mint_platform_token()
    app.state.platform_privileges.grant("dev|platform")
    shared_id = "dev|shared"
    _seed_shared_member(app, shared_id, "shared@example.com")

    with TestClient(app) as client:
        assert get_user(app.state.directory, UserId(shared_id)) is None

        shared_a = mint_token(
            sub=shared_id,
            email="shared@example.com",
            roles=["admin"],
            permissions=[
                "admin:users",
                "admin:roles",
                "admin:apps",
                "media:submit",
            ],
            apps=["usm"],
            org_id=ORG_A.id,
        )
        shared_b = mint_token(
            sub=shared_id,
            email="shared@example.com",
            roles=["viewer"],
            permissions=[],
            apps=["usm"],
            org_id=ORG_B.id,
        )

        as_a = client.get("/v1/admin/users", headers=_auth(shared_a))
        as_b = client.get("/v1/admin/users", headers=_auth(shared_b))
        assert as_a.status_code == 200
        assert as_b.status_code == 403

        changed = client.patch(
            f"/v1/platform/users/{shared_id}/roles",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id, "roles": ["editor"]},
        )
        assert changed.status_code == 200
        assert changed.json()["roles"] == ["editor"]

        listed_b = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"organization_id": ORG_B.id},
        )
        member_b = next(user for user in listed_b.json() if user["id"] == shared_id)
        assert member_b["roles"] == ["viewer"]

        demoted = client.get("/v1/admin/users", headers=_auth(shared_a))
        assert demoted.status_code == 403

        org_admin_patch = client.patch(
            f"/v1/admin/users/{shared_id}/roles",
            headers=_auth(token_a),
            json={"roles": ["viewer"]},
        )
        assert org_admin_patch.status_code == 200
        still_b = next(
            user
            for user in client.get(
                "/v1/platform/users",
                headers=_auth(platform),
                params={"organization_id": ORG_B.id},
            ).json()
            if user["id"] == shared_id
        )
        assert still_b["roles"] == ["viewer"]


def test_independent_person_cannot_administrate() -> None:
    token = mint_independent_token()
    with TestClient(create_app()) as client:
        admin_list = client.get("/v1/admin/users", headers=_auth(token))
        platform_list = client.get("/v1/platform/users", headers=_auth(token))
        assert admin_list.status_code == 403
        assert platform_list.status_code == 403
        assert admin_list.json()["error"] == "forbidden"
        assert platform_list.json()["error"] == "forbidden"


def test_missing_org_id_on_admin_token_is_403() -> None:
    token = mint_admin_token(org_id="")
    with TestClient(create_app()) as client:
        org_list = client.get("/v1/admin/users", headers=_auth(token))
        platform_list = client.get("/v1/platform/users", headers=_auth(token))
        assert org_list.status_code == 403
        assert platform_list.status_code == 403


def test_platform_claim_without_server_grant_is_403() -> None:
    token = mint_token(
        sub="dev|claimed-platform",
        email="claimed@local",
        roles=["admin"],
        permissions=["platform:admin", "admin:users", "admin:roles", "admin:apps"],
        apps=["usm"],
        org_id=None,
    )
    with TestClient(create_app()) as client:
        response = client.get("/v1/platform/users", headers=_auth(token))
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"


def test_revoking_server_grant_removes_platform_access() -> None:
    app = create_app()
    token = mint_platform_token()
    with TestClient(app) as client:
        allowed = client.get("/v1/platform/users", headers=_auth(token))
        assert allowed.status_code == 200
        app.state.platform_privileges.revoke("dev|platform")
        denied = client.get("/v1/platform/users", headers=_auth(token))
        assert denied.status_code == 403


def test_inactive_membership_or_organization_is_403() -> None:
    app = create_app(seed_organizations=[LOCAL])
    token = mint_admin_token()
    with TestClient(app) as client:
        store = app.state.store
        membership = store.memberships[(UserId("dev|admin"), LOCAL.id)]
        store.memberships[(UserId("dev|admin"), LOCAL.id)] = Membership(
            identity_id=membership.identity_id,
            organization_id=LOCAL.id,
            status=UserStatus.DISABLED,
            roles=membership.roles,
            apps=membership.apps,
        )
        inactive_member = client.get("/v1/admin/users", headers=_auth(token))
        assert inactive_member.status_code == 403

        store.memberships[(UserId("dev|admin"), LOCAL.id)] = membership
        store.organizations[LOCAL.id] = Organization(
            id=LOCAL.id, name=LOCAL.name, active=False
        )
        inactive_org = client.get("/v1/admin/users", headers=_auth(token))
        assert inactive_org.status_code == 403


def test_invite_and_role_apis_cannot_assign_platform_privilege() -> None:
    token = mint_admin_token()
    platform = mint_platform_token()
    with TestClient(create_app()) as client:
        invite = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "nope@example.com",
                "organization_id": "org_local",
                "roles": ["platform:admin"],
                "apps": ["usm"],
            },
        )
        created = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "member@example.com",
                "organization_id": "org_local",
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert created.status_code == 201
        roles = client.patch(
            f"/v1/admin/users/{created.json()['id']}/roles",
            headers=_auth(token),
            json={"roles": ["Super Administrator"]},
        )
        platform_invite = client.post(
            "/v1/platform/users",
            headers=_auth(platform),
            json={
                "email": "plat@example.com",
                "organization_id": "org_local",
                "roles": ["platform:admin"],
                "apps": ["usm"],
            },
        )
        assert invite.status_code == 403
        assert roles.status_code == 403
        assert platform_invite.status_code == 403


def test_org_admin_cannot_call_platform_routes() -> None:
    token = mint_admin_token()
    with TestClient(create_app()) as client:
        response = client.get("/v1/platform/users", headers=_auth(token))
        assert response.status_code == 403


def test_platform_admin_org_token_cannot_call_platform_routes() -> None:
    app = create_app()
    app.state.platform_privileges.grant("dev|admin")
    token = mint_token(
        sub="dev|admin",
        email="dev-admin@local",
        roles=["admin"],
        permissions=[
            "platform:admin",
            "admin:users",
            "admin:roles",
            "admin:apps",
            "host:apps",
            "media:submit",
        ],
        apps=["usm", "mul"],
        org_id="org_local",
    )
    with TestClient(app) as client:
        response = client.get("/v1/platform/users", headers=_auth(token))
        assert response.status_code == 403


def test_missing_token_is_401_and_viewer_is_403_on_user_routes() -> None:
    with TestClient(create_app()) as client:
        missing = client.get("/v1/admin/users")
        missing_platform = client.get("/v1/platform/users")
        viewer = client.get(
            "/v1/admin/users",
            headers=_auth(mint_viewer_token()),
        )
        ping = client.get(
            "/v1/admin/ping",
            headers=_auth(mint_viewer_token()),
        )
        assert missing.status_code == 401
        assert missing_platform.status_code == 401
        assert viewer.status_code == 403
        assert ping.status_code == 200


def test_seeded_dev_admin_happy_path_still_works() -> None:
    token = mint_admin_token()
    with TestClient(create_app()) as client:
        invited = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "new.user@example.com",
                "organization_id": "org_local",
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert invited.status_code == 201
        listed = client.get("/v1/admin/users", headers=_auth(token))
        assert listed.status_code == 200
        assert any(user["id"] == invited.json()["id"] for user in listed.json())


def test_audit_log_omits_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = mint_admin_token()
    viewer = mint_viewer_token()
    with caplog.at_level(logging.INFO, logger="user_admin_service.audit"):
        with TestClient(create_app()) as client:
            response = client.post(
                "/v1/admin/users",
                headers=_auth(token),
                json={
                    "email": "audit.user@example.com",
                    "organization_id": "org_local",
                    "roles": ["viewer"],
                    "apps": ["usm"],
                },
            )
            assert response.status_code == 201
            listed = client.get("/v1/admin/users", headers=_auth(token))
            assert listed.status_code == 200
            denied = client.get("/v1/admin/users", headers=_auth(viewer))
            assert denied.status_code == 403
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "dev|admin" in joined
    assert "invite_user" in joined
    assert "list_users" in joined
    assert "allowed" in joined
    assert "organization" in joined
    assert "dev|viewer" in joined
    assert "denied" in joined
    assert token not in joined
    assert viewer not in joined
    assert "audit.user@example.com" not in joined
    assert "Bearer" not in joined


def test_legacy_migration_and_rollback_round_trip() -> None:
    from user_admin_service.adapters.memory.store import InMemoryStore, RollbackError
    from user_admin_service.domain import Email, User

    store = InMemoryStore()
    legacy = {
        UserId("user-1"): User(
            id=UserId("user-1"),
            email=Email("one@example.com"),
            organization_id="org_local",
            roles=(Role.VIEWER,),
            apps=(AppId.USM,),
            status=UserStatus.INVITED,
        )
    }
    store.import_legacy_users(legacy)
    restored = store.rollback_to_legacy_users()
    assert restored[UserId("user-1")].organization_id == "org_local"
    assert restored[UserId("user-1")].email == Email("one@example.com")

    store.memberships[(UserId("user-1"), "org_other")] = Membership(
        identity_id=UserId("user-1"),
        organization_id="org_other",
        status=UserStatus.INVITED,
        roles=(Role.VIEWER,),
        apps=(AppId.USM,),
    )
    with pytest.raises(RollbackError):
        store.rollback_to_legacy_users()


def test_org_invite_does_not_merge_existing_email() -> None:
    app = create_app(seed_organizations=[LOCAL])
    token = mint_admin_token()
    with TestClient(app) as client:
        first = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "dup@example.com",
                "organization_id": "org_local",
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        second = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "dup@example.com",
                "organization_id": "org_local",
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert first.status_code == 201
        assert second.status_code == 409


def test_auth0_mode_does_not_seed_platform_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_MODE", "auth0")
    app = create_app()
    assert not app.state.platform_privileges.is_granted("dev|platform")
    assert app.state.directory.get_identity(UserId("dev|admin")) is None


def test_dev_mode_seeds_platform_grant_only_with_org_local() -> None:
    seeded = create_app(seed_organizations=[LOCAL])
    assert seeded.state.platform_privileges.is_granted("dev|platform")
    assert seeded.state.directory.active_membership("dev|admin", LOCAL.id) is not None

    omitted = create_app(seed_organizations=[ORG_A, ORG_B])
    assert not omitted.state.platform_privileges.is_granted("dev|platform")
    token = mint_platform_token()
    with TestClient(omitted) as client:
        denied = client.get("/v1/platform/users", headers=_auth(token))
        assert denied.status_code == 403
        omitted.state.platform_privileges.grant("dev|platform")
        allowed = client.get("/v1/platform/users", headers=_auth(token))
        assert allowed.status_code == 200


def test_audit_logger_emits_on_process_handler() -> None:
    from user_admin_service.api.audit import logger as audit_logger

    create_app()
    assert audit_logger.level == logging.INFO
    assert audit_logger.propagate is True
    assert any(
        getattr(handler, "_user_admin_service_audit_handler", False)
        for handler in audit_logger.handlers
    )
