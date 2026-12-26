"""USM-32 — organization lifecycle, delegation, and membership suspend."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_independent_token,
    mint_platform_token,
    mint_token,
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

_MEMORY_SRC = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "user_admin_service"
    / "adapters"
    / "memory"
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


def test_platform_organization_lifecycle_and_duplicate_names() -> None:
    app = _platform_app(ORG_A, ORG_B)
    token = mint_platform_token()
    with TestClient(app) as client:
        created = client.post(
            "/v1/platform/organizations",
            headers=_auth(token),
            json={"name": "  Northwind  "},
        )
        assert created.status_code == 201
        body = created.json()
        assert body["name"] == "Northwind"
        assert body["active"] is True
        assert body["allowed_apps"] == ["usm"]
        assert body["id"].startswith("org_")
        org_id = body["id"]

        duplicate = client.post(
            "/v1/platform/organizations",
            headers=_auth(token),
            json={"name": "northwind"},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"] == "conflict"

        empty = client.post(
            "/v1/platform/organizations",
            headers=_auth(token),
            json={"name": "   "},
        )
        assert empty.status_code == 422

        listed = client.get("/v1/platform/organizations", headers=_auth(token))
        assert listed.status_code == 200
        assert any(item["id"] == org_id for item in listed.json())

        renamed = client.patch(
            f"/v1/platform/organizations/{org_id}",
            headers=_auth(token),
            json={"name": "Northwind Traders"},
        )
        assert renamed.status_code == 200
        assert renamed.json()["name"] == "Northwind Traders"

        same = client.patch(
            f"/v1/platform/organizations/{org_id}",
            headers=_auth(token),
            json={"name": "Northwind Traders"},
        )
        assert same.status_code == 200

        deactivated = client.post(
            f"/v1/platform/organizations/{org_id}/deactivate",
            headers=_auth(token),
        )
        assert deactivated.status_code == 200
        assert deactivated.json()["active"] is False

        again = client.post(
            f"/v1/platform/organizations/{org_id}/deactivate",
            headers=_auth(token),
        )
        assert again.status_code == 200
        assert again.json()["active"] is False

        listed_inactive = client.get(
            "/v1/platform/organizations", headers=_auth(token)
        )
        match = next(item for item in listed_inactive.json() if item["id"] == org_id)
        assert match["active"] is False

        retrieved = client.get(
            f"/v1/platform/organizations/{org_id}", headers=_auth(token)
        )
        assert retrieved.status_code == 200
        assert retrieved.json()["active"] is False

        reactivated = client.post(
            f"/v1/platform/organizations/{org_id}/reactivate",
            headers=_auth(token),
        )
        assert reactivated.status_code == 200
        assert reactivated.json()["active"] is True

        missing = client.get(
            "/v1/platform/organizations/org_missing", headers=_auth(token)
        )
        assert missing.status_code == 404


def test_org_admin_cannot_manage_organizations_or_grant_admin() -> None:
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
        user_id="member-a",
        email="member-a@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    _seed_member(
        app,
        user_id="admin-a2",
        email="admin-a2@example.com",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
    )
    token = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    with TestClient(app) as client:
        created = client.post(
            "/v1/platform/organizations",
            headers=_auth(token),
            json={"name": "Nope"},
        )
        listed = client.get("/v1/platform/organizations", headers=_auth(token))
        designate = client.post(
            f"/v1/platform/organizations/{ORG_A.id}/administrators",
            headers=_auth(token),
            json={"user_id": "member-a"},
        )
        promote = client.patch(
            "/v1/admin/users/member-a/roles",
            headers=_auth(token),
            json={"roles": ["admin"]},
        )
        demote = client.patch(
            "/v1/admin/users/admin-a2/roles",
            headers=_auth(token),
            json={"roles": ["viewer"]},
        )
        invite_admin = client.post(
            "/v1/admin/users",
            headers=_auth(token),
            json={
                "email": "new-admin@example.com",
                "organization_id": ORG_A.id,
                "roles": ["admin"],
                "apps": ["usm"],
            },
        )
        assert created.status_code == 403
        assert listed.status_code == 403
        assert designate.status_code == 403
        assert promote.status_code == 403
        assert demote.status_code == 403
        assert invite_admin.status_code == 403


def test_org_admin_cannot_remove_usm_from_administrators() -> None:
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
        user_id="admin-a2",
        email="admin-a2@example.com",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
    )
    _seed_member(
        app,
        user_id="member-a",
        email="member-a@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
        apps=[AppId.USM, AppId.MUL],
    )
    token = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    with TestClient(app) as client:
        stripped_peer = client.patch(
            "/v1/admin/users/admin-a2/apps",
            headers=_auth(token),
            json={"apps": ["mul"]},
        )
        stripped_self = client.patch(
            "/v1/admin/users/dev|admin-a/apps",
            headers=_auth(token),
            json={"apps": []},
        )
        kept_usm = client.patch(
            "/v1/admin/users/admin-a2/apps",
            headers=_auth(token),
            json={"apps": ["usm"]},
        )
        viewer_apps = client.patch(
            "/v1/admin/users/member-a/apps",
            headers=_auth(token),
            json={"apps": ["mul"]},
        )
        still_admin = client.get("/v1/admin/users", headers=_auth(token))

        assert stripped_peer.status_code == 403
        assert stripped_self.status_code == 403
        assert kept_usm.status_code == 200
        assert kept_usm.json()["apps"] == ["usm"]
        assert viewer_apps.status_code == 200
        assert still_admin.status_code == 200
        peer = next(row for row in still_admin.json() if row["id"] == "admin-a2")
        actor = next(row for row in still_admin.json() if row["id"] == "dev|admin-a")
        assert "usm" in peer["apps"]
        assert "admin" in peer["roles"]
        assert "usm" in actor["apps"]
        assert "admin" in actor["roles"]


def test_delegation_respects_allowed_apps_and_recovery() -> None:
    app = _platform_app(ORG_A, ORG_B)
    _seed_member(
        app,
        user_id="dev|admin-b",
        email="admin-b@local",
        organization_id=ORG_B.id,
        roles=[Role.ADMIN],
    )
    _seed_member(
        app,
        user_id="member-b",
        email="member-b@example.com",
        organization_id=ORG_B.id,
        roles=[Role.VIEWER],
    )
    admin_b = _org_admin_token("dev|admin-b", ORG_B.id, "admin-b@local")
    platform = mint_platform_token()
    with TestClient(app) as client:
        denied_mul = client.patch(
            "/v1/admin/users/member-b/apps",
            headers=_auth(admin_b),
            json={"apps": ["usm", "mul"]},
        )
        assert denied_mul.status_code == 403

        allowed = client.patch(
            "/v1/admin/users/member-b/apps",
            headers=_auth(admin_b),
            json={"apps": ["usm"]},
        )
        assert allowed.status_code == 200

        platform_denied = client.patch(
            "/v1/platform/users/member-b/apps",
            headers=_auth(platform),
            json={"organization_id": ORG_B.id, "apps": ["usm", "mul"]},
        )
        assert platform_denied.status_code == 403

        designated = client.post(
            f"/v1/platform/organizations/{ORG_B.id}/administrators",
            headers=_auth(platform),
            json={"user_id": "member-b"},
        )
        assert designated.status_code == 201
        assert "admin" in designated.json()["roles"]
        assert "usm" in designated.json()["apps"]

        listed = client.get(
            f"/v1/platform/organizations/{ORG_B.id}/administrators",
            headers=_auth(platform),
        )
        assert listed.status_code == 200
        assert {row["id"] for row in listed.json()} >= {"dev|admin-b", "member-b"}

        revoked = client.delete(
            f"/v1/platform/organizations/{ORG_B.id}/administrators/dev|admin-b",
            headers=_auth(platform),
        )
        assert revoked.status_code == 200
        assert "admin" not in revoked.json()["roles"]
        still_member = next(
            row
            for row in client.get(
                "/v1/platform/users",
                headers=_auth(platform),
                params={"organization_id": ORG_B.id},
            ).json()
            if row["id"] == "dev|admin-b"
        )
        assert still_member["status"] == "active"

        recovered = client.post(
            f"/v1/platform/organizations/{ORG_B.id}/administrators",
            headers=_auth(platform),
            json={"user_id": "dev|admin-b"},
        )
        assert recovered.status_code == 201
        assert "admin" in recovered.json()["roles"]


def test_designate_requires_existing_membership() -> None:
    app = _platform_app(ORG_A, ORG_B)
    _seed_member(
        app,
        user_id="only-a",
        email="only-a@example.com",
        organization_id=ORG_A.id,
        roles=[Role.VIEWER],
    )
    platform = mint_platform_token()
    with TestClient(app) as client:
        missing = client.post(
            f"/v1/platform/organizations/{ORG_B.id}/administrators",
            headers=_auth(platform),
            json={"user_id": "nobody"},
        )
        unattached = client.post(
            f"/v1/platform/organizations/{ORG_B.id}/administrators",
            headers=_auth(platform),
            json={"user_id": "only-a"},
        )
        assert missing.status_code == 404
        assert unattached.status_code == 409
        assert "USM-31" in unattached.json()["message"]


def test_suspend_and_restore_are_membership_scoped() -> None:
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
        user_id="shared",
        email="shared@example.com",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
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
    _seed_member(
        app,
        user_id="dev|admin-b",
        email="admin-b@local",
        organization_id=ORG_B.id,
        roles=[Role.ADMIN],
    )
    invite = None
    platform = mint_platform_token()
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    admin_b = _org_admin_token("dev|admin-b", ORG_B.id, "admin-b@local")
    shared_b = mint_token(
        sub="shared",
        email="shared@example.com",
        roles=["viewer"],
        permissions=[],
        apps=["usm"],
        org_id=ORG_B.id,
    )
    with TestClient(app) as client:
        invite = client.post(
            "/v1/platform/users",
            headers=_auth(platform),
            json={
                "email": "solo@example.com",
                "organization_id": None,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert invite.status_code == 201
        independent_id = invite.json()["id"]

        invited = client.post(
            "/v1/admin/users",
            headers=_auth(admin_a),
            json={
                "email": "pending@example.com",
                "organization_id": ORG_A.id,
                "roles": ["viewer"],
                "apps": ["usm"],
            },
        )
        assert invited.status_code == 201
        pending_id = invited.json()["id"]
        assert invited.json()["status"] == "invited"

        suspended_pending = client.patch(
            f"/v1/admin/users/{pending_id}/status",
            headers=_auth(admin_a),
            json={"status": "disabled"},
        )
        assert suspended_pending.status_code == 200
        assert suspended_pending.json()["status"] == "disabled"

        restored_pending = client.patch(
            f"/v1/admin/users/{pending_id}/status",
            headers=_auth(admin_a),
            json={"status": "active"},
        )
        assert restored_pending.status_code == 200
        assert restored_pending.json()["status"] == "invited"

        suspended = client.patch(
            "/v1/admin/users/shared/status",
            headers=_auth(admin_a),
            json={"status": "disabled"},
        )
        assert suspended.status_code == 200
        assert suspended.json()["status"] == "disabled"
        assert suspended.json()["organization_id"] == ORG_A.id

        listed_b = client.get("/v1/admin/users", headers=_auth(admin_b))
        member_b = next(row for row in listed_b.json() if row["id"] == "shared")
        assert member_b["status"] == "active"
        assert member_b["roles"] == ["viewer"]

        as_b = client.get("/v1/admin/ping", headers=_auth(shared_b))
        assert as_b.status_code == 200

        independent = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"independent": True},
        )
        solo = next(row for row in independent.json() if row["id"] == independent_id)
        assert solo["status"] == "invited"

        identity = app.state.directory.get_identity(UserId("shared"))
        assert identity is not None
        assert identity.account_status is UserStatus.ACTIVE

        restored = client.patch(
            "/v1/platform/users/shared/status",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id, "status": "active"},
        )
        assert restored.status_code == 200
        assert restored.json()["status"] == "active"
        assert restored.json()["roles"] == ["admin"]


def test_last_active_admin_cannot_be_suspended_by_org_admin() -> None:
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
        blocked = client.patch(
            "/v1/admin/users/dev|admin-a/status",
            headers=_auth(token),
            json={"status": "disabled"},
        )
        assert blocked.status_code == 409

        allowed = client.patch(
            "/v1/platform/users/dev|admin-a/status",
            headers=_auth(platform),
            json={"organization_id": ORG_A.id, "status": "disabled"},
        )
        assert allowed.status_code == 200
        assert allowed.json()["status"] == "disabled"


def test_deactivation_revokes_org_access_without_touching_other_memberships() -> None:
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
    platform = mint_platform_token()
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    admin_b = _org_admin_token("dev|admin-b", ORG_B.id, "admin-b@local")
    personal = mint_independent_token()
    with TestClient(app) as client:
        deactivated = client.post(
            f"/v1/platform/organizations/{ORG_A.id}/deactivate",
            headers=_auth(platform),
        )
        assert deactivated.status_code == 200

        denied_a = client.get("/v1/admin/users", headers=_auth(admin_a))
        assert denied_a.status_code == 403

        allowed_b = client.get("/v1/admin/users", headers=_auth(admin_b))
        assert allowed_b.status_code == 200
        shared_b = next(row for row in allowed_b.json() if row["id"] == "shared")
        assert shared_b["status"] == "active"
        assert shared_b["roles"] == ["viewer"]

        personal_ping = client.get("/v1/admin/ping", headers=_auth(personal))
        assert personal_ping.status_code == 200

        listed_a = client.get(
            "/v1/platform/users",
            headers=_auth(platform),
            params={"organization_id": ORG_A.id},
        )
        assert listed_a.status_code == 200
        assert any(row["id"] == "shared" for row in listed_a.json())
        assert any(row["id"] == "dev|admin-a" for row in listed_a.json())

        reactivated = client.post(
            f"/v1/platform/organizations/{ORG_A.id}/reactivate",
            headers=_auth(platform),
        )
        assert reactivated.status_code == 200
        restored_access = client.get("/v1/admin/users", headers=_auth(admin_a))
        assert restored_access.status_code == 200
        shared_a = next(
            row for row in restored_access.json() if row["id"] == "shared"
        )
        assert shared_a["roles"] == ["editor"]
        assert shared_a["status"] == "active"


def test_reducing_allowed_apps_takes_effect_on_next_protected_call() -> None:
    app = _platform_app(ORG_A)
    _seed_member(
        app,
        user_id="dev|admin-a",
        email="admin-a@local",
        organization_id=ORG_A.id,
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
    )
    platform = mint_platform_token()
    admin_a = _org_admin_token("dev|admin-a", ORG_A.id, "admin-a@local")
    with TestClient(app) as client:
        before = client.get("/v1/admin/users", headers=_auth(admin_a))
        assert before.status_code == 200

        reduced = client.patch(
            f"/v1/platform/organizations/{ORG_A.id}/allowed-apps",
            headers=_auth(platform),
            json={"allowed_apps": ["mul"]},
        )
        assert reduced.status_code == 200

        after = client.get("/v1/admin/users", headers=_auth(admin_a))
        assert after.status_code == 403

        stored = app.state.directory.get_membership(
            UserId("dev|admin-a"), ORG_A.id
        )
        assert stored is not None
        assert AppId.USM in stored.apps


def test_unauthorized_organization_routes() -> None:
    app = _platform_app(ORG_A)
    with TestClient(app) as client:
        missing = client.get("/v1/platform/organizations")
        missing_status = client.patch(
            "/v1/admin/users/anyone/status", json={"status": "disabled"}
        )
        assert missing.status_code == 401
        assert missing_status.status_code == 401

        viewer = mint_token(
            sub="dev|viewer",
            email="dev-viewer@local",
            roles=["viewer"],
            permissions=[],
            apps=["usm"],
            org_id=ORG_A.id,
        )
        forbidden = client.get(
            "/v1/platform/organizations", headers=_auth(viewer)
        )
        assert forbidden.status_code == 403


def test_memory_adapters_have_no_auth0_sdk() -> None:
    forbidden_roots = {"httpx", "auth0"}
    found: set[str] = set()
    for path in _MEMORY_SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            for name in names:
                if name.split(".")[0] in forbidden_roots:
                    found.add(name)
    assert not found


def test_openapi_documents_new_organization_and_status_routes() -> None:
    with TestClient(create_app()) as client:
        schema = client.get("/openapi.json").json()
        paths = schema["paths"]
        for path_key in (
            "/v1/platform/organizations",
            "/v1/platform/organizations/{organization_id}",
            "/v1/platform/organizations/{organization_id}/deactivate",
            "/v1/platform/organizations/{organization_id}/reactivate",
            "/v1/platform/organizations/{organization_id}/allowed-apps",
            "/v1/platform/organizations/{organization_id}/administrators",
            "/v1/admin/users/{user_id}/status",
            "/v1/platform/users/{user_id}/status",
        ):
            assert path_key in paths
            for operation in paths[path_key].values():
                assert "401" in operation.get("responses", {})
                assert "403" in operation.get("responses", {})
