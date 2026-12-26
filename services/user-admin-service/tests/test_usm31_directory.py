"""USM-31 — Super Administrator global directory and independent user management."""

from __future__ import annotations

import ast
import logging
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
    mint_platform_token,
    mint_token,
)
from user_admin_service.adapters.memory import seed_identity_membership
from user_admin_service.api.app import create_app
from user_admin_service.domain import AppId, Organization, Role, UserId, UserStatus

ORG_A = Organization(id="org_a", name="Org A", allowed_apps=(AppId.USM, AppId.MUL))
ORG_B = Organization(id="org_b", name="Org B", allowed_apps=(AppId.USM,))

ADMIN_A = "dev|admin-a"
ADMIN_B = "dev|admin-b"
SHARED = "dev|shared"
SOLO_ADMIN = "dev|solo-admin"
GOOGLE_SUBJECT = "google-oauth2|usm31"
IDENTITIES = "/v1/platform/identities"
ENTRY_KEYS = {"id", "email", "account_status", "independent", "personal", "memberships"}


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
    _seed(app, ADMIN_B, "admin-b@local", ORG_B.id, [Role.ADMIN], [AppId.USM])
    _seed(app, SHARED, "Shared@Example.com", ORG_A.id, [Role.VIEWER], [AppId.USM])
    _seed(app, SHARED, "Shared@Example.com", ORG_B.id, [Role.EDITOR], [AppId.USM])
    _seed(app, SOLO_ADMIN, "solo-admin@local", ORG_A.id, [Role.ADMIN], [AppId.USM])
    identities = app.state.store.identities
    identities[UserId(SHARED)] = replace(
        identities[UserId(SHARED)], personal_apps=(AppId.USM,)
    )
    identities[UserId(SOLO_ADMIN)] = replace(
        identities[UserId(SOLO_ADMIN)],
        personal_roles=(Role.VIEWER,),
        personal_apps=(AppId.USM,),
    )
    app.state.platform_privileges.grant("dev|platform")
    return app


def _platform() -> dict[str, str]:
    return _auth(mint_platform_token())


def _admin(sub: str, org_id: str) -> dict[str, str]:
    return _auth(mint_admin_token(org_id=org_id, sub=sub, email=f"{sub}@local"))


def _org_platform_token() -> str:
    return mint_token(
        sub="dev|platform",
        email="dev-platform@local",
        roles=["admin"],
        permissions=["platform:admin", "admin:users", "admin:roles", "admin:apps"],
        apps=["usm"],
        org_id=ORG_A.id,
    )


def _viewer_token() -> str:
    return mint_token(
        sub="dev|viewer",
        email="dev-viewer@local",
        roles=["viewer"],
        permissions=[],
        apps=["usm"],
    )


def _search(client: TestClient, **params) -> dict:
    response = client.get(IDENTITIES, headers=_platform(), params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _ids(page: dict) -> list[str]:
    return [item["id"] for item in page["items"]]


def _entry(client: TestClient, user_id: str) -> dict:
    response = client.get(f"{IDENTITIES}/{user_id}", headers=_platform())
    assert response.status_code == 200, response.text
    return response.json()


def _membership(entry: dict, org_id: str) -> dict:
    return next(m for m in entry["memberships"] if m["organization_id"] == org_id)


def _onboard(client: TestClient, **body) -> dict:
    payload = {"email": "solo@example.com", "roles": ["viewer"], "apps": ["usm"]}
    payload.update(body)
    response = client.post(IDENTITIES, headers=_platform(), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _audit_payloads(caplog: pytest.LogCaptureFixture) -> list[dict]:
    payloads = []
    for record in caplog.records:
        message = record.getMessage()
        if message.startswith("privileged_operation "):
            payloads.append(
                ast.literal_eval(message.removeprefix("privileged_operation "))
            )
    return payloads


def test_onboard_independent_google_identity() -> None:
    with TestClient(_build_app()) as client:
        created = _onboard(client, subject=GOOGLE_SUBJECT)
        assert set(created) == ENTRY_KEYS
        assert created["id"] == GOOGLE_SUBJECT
        assert created["independent"] is True
        assert created["memberships"] == []
        assert created["account_status"] == "active"
        assert created["personal"] == {
            "status": "invited",
            "roles": ["viewer"],
            "apps": ["usm"],
        }

        assert GOOGLE_SUBJECT in _ids(_search(client, scope="independent"))
        assert GOOGLE_SUBJECT in _ids(_search(client, scope="all"))
        assert GOOGLE_SUBJECT not in _ids(
            _search(client, scope="organization", organization_id=ORG_A.id)
        )

        personal = _auth(
            mint_token(
                sub=GOOGLE_SUBJECT,
                email="solo@example.com",
                roles=["viewer"],
                permissions=[],
                apps=["usm"],
            )
        )
        assert client.get("/v1/admin/session", headers=personal).status_code == 200
        assert client.get("/v1/admin/users", headers=personal).status_code == 403

        repeat_email = client.post(
            IDENTITIES,
            headers=_platform(),
            json={"email": "SOLO@example.com", "subject": "auth0|other"},
        )
        repeat_subject = client.post(
            IDENTITIES,
            headers=_platform(),
            json={"email": "other@example.com", "subject": GOOGLE_SUBJECT},
        )
        privileged = client.post(
            IDENTITIES,
            headers=_platform(),
            json={"email": "boss@example.com", "roles": ["platform:admin"]},
        )
        with_org = client.post(
            IDENTITIES,
            headers=_platform(),
            json={"email": "org@example.com", "organization_id": ORG_A.id},
        )
        blank_subject = client.post(
            IDENTITIES,
            headers=_platform(),
            json={"email": "blank@example.com", "subject": "  "},
        )
        assert repeat_email.status_code == 409
        assert repeat_subject.status_code == 409
        assert privileged.status_code == 403
        assert with_org.status_code == 422
        assert blank_subject.status_code == 422
        assert _search(client, scope="all", q="example.com")["total"] == 2


def test_onboard_without_subject_mints_id_and_ignores_org_ceiling() -> None:
    with TestClient(_build_app()) as client:
        created = _onboard(client, apps=["usm", "mul"])
        assert created["id"]
        assert created["personal"]["apps"] == ["usm", "mul"]


def test_member_of_two_organizations_is_one_identity() -> None:
    with TestClient(_build_app()) as client:
        everything = _search(client, scope="all")
        assert _ids(everything).count(SHARED) == 1
        assert everything["total"] == len(client.app.state.store.identities) == 4
        shared = next(item for item in everything["items"] if item["id"] == SHARED)
        assert shared["independent"] is False
        assert shared["personal"] == {"status": "invited", "roles": [], "apps": ["usm"]}
        assert [m["organization_id"] for m in shared["memberships"]] == [
            ORG_A.id,
            ORG_B.id,
        ]
        org_a = _membership(shared, ORG_A.id)
        org_b = _membership(shared, ORG_B.id)
        assert org_a["roles"] == ["viewer"]
        assert org_b["roles"] == ["editor"]
        assert org_a["organization_name"] == "Org A"
        assert org_a["organization_active"] is True
        assert org_b["effective_apps"] == ["usm"]

        in_b = _search(client, scope="organization", organization_id=ORG_B.id)
        assert set(_ids(in_b)) == {ADMIN_B, SHARED}
        assert in_b["total"] == 2

        assert _ids(_search(client, scope="all", q="SHARED@example")) == [SHARED]
        assert _ids(_search(client, scope="all", q="dev|SHA")) == [SHARED]
        assert _search(client, scope="all", q="nobody")["total"] == 0


def test_paging_is_stable_and_total_is_constant() -> None:
    with TestClient(_build_app()) as client:
        full = _ids(_search(client, scope="all", limit=200))
        assert full == [ADMIN_A, ADMIN_B, SHARED, SOLO_ADMIN]
        first = _search(client, scope="all", offset=0, limit=2)
        second = _search(client, scope="all", offset=2, limit=2)
        beyond = _search(client, scope="all", offset=10, limit=2)
        assert _ids(first) + _ids(second) == full
        assert first["total"] == second["total"] == beyond["total"] == 4
        assert beyond["items"] == []
        assert (first["offset"], first["limit"]) == (0, 2)
        assert _search(client, scope="all")["limit"] == 50


def test_attach_and_remove_membership() -> None:
    with TestClient(_build_app()) as client:
        _onboard(client, subject=GOOGLE_SUBJECT)
        attached = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_A.id, "roles": ["editor"], "apps": ["mul"]},
        )
        assert attached.status_code == 201
        body = attached.json()
        assert body["id"] == GOOGLE_SUBJECT
        assert body["independent"] is False
        assert body["personal"] == {
            "status": "invited",
            "roles": ["viewer"],
            "apps": ["usm"],
        }
        assert _membership(body, ORG_A.id)["status"] == "invited"
        assert _membership(body, ORG_A.id)["roles"] == ["editor"]
        assert GOOGLE_SUBJECT not in _ids(_search(client, scope="independent"))
        assert GOOGLE_SUBJECT in _ids(
            _search(client, scope="organization", organization_id=ORG_A.id)
        )

        duplicate = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_A.id, "roles": ["viewer"]},
        )
        unknown_org = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": "org_missing"},
        )
        unknown_user = client.post(
            f"{IDENTITIES}/nobody/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id},
        )
        beyond_ceiling = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id, "apps": ["mul"]},
        )
        bad_status = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id, "status": "disabled"},
        )
        by_email = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id, "email": "solo@example.com"},
        )
        assert duplicate.status_code == 409
        assert unknown_org.status_code == 404
        assert unknown_user.status_code == 404
        assert beyond_ceiling.status_code == 403
        assert bad_status.status_code == 422
        assert by_email.status_code == 422
        assert [
            m["organization_id"] for m in _entry(client, GOOGLE_SUBJECT)["memberships"]
        ] == [ORG_A.id]

        active = client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id, "roles": ["viewer"], "status": "active"},
        )
        assert active.status_code == 201
        assert _membership(active.json(), ORG_B.id)["status"] == "active"

        removed = client.delete(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships/{ORG_A.id}",
            headers=_platform(),
        )
        assert removed.status_code == 204
        assert removed.content == b""
        after = _entry(client, GOOGLE_SUBJECT)
        assert [m["organization_id"] for m in after["memberships"]] == [ORG_B.id]
        assert _membership(after, ORG_B.id)["status"] == "active"
        assert _membership(after, ORG_B.id)["roles"] == ["viewer"]

        missing = client.delete(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships/{ORG_A.id}",
            headers=_platform(),
        )
        missing_user = client.delete(
            f"{IDENTITIES}/nobody/memberships/{ORG_A.id}",
            headers=_platform(),
        )
        assert missing.status_code == 404
        assert missing_user.status_code == 404


def test_remove_last_membership_falls_back_to_personal_grants() -> None:
    with TestClient(_build_app()) as client:
        solo_admin = _admin(SOLO_ADMIN, ORG_A.id)
        assert client.get("/v1/admin/users", headers=solo_admin).status_code == 200

        removed = client.delete(
            f"{IDENTITIES}/{SOLO_ADMIN}/memberships/{ORG_A.id}",
            headers=_platform(),
        )
        assert removed.status_code == 204

        entry = _entry(client, SOLO_ADMIN)
        assert entry["independent"] is True
        assert entry["memberships"] == []
        assert entry["account_status"] == "active"
        assert entry["personal"]["roles"] == ["viewer"]
        assert entry["personal"]["apps"] == ["usm"]
        assert SOLO_ADMIN in _ids(_search(client, scope="independent"))
        assert client.get("/v1/admin/users", headers=solo_admin).status_code == 403

        listed = client.get(
            "/v1/platform/users", headers=_platform(), params={"independent": True}
        ).json()
        solo = next(row for row in listed if row["id"] == SOLO_ADMIN)
        assert solo["roles"] == ["viewer"]
        assert solo["organization_id"] is None


def test_remove_drops_saved_suspend_state() -> None:
    with TestClient(_build_app()) as client:
        suspended = client.post(
            f"/v1/platform/users/{SHARED}/disable",
            headers=_platform(),
            json={"scope": "membership", "organization_id": ORG_A.id},
        )
        assert suspended.status_code == 204
        key = (UserId(SHARED), ORG_A.id)
        assert key in client.app.state.store.membership_status_before_suspend

        removed = client.delete(
            f"{IDENTITIES}/{SHARED}/memberships/{ORG_A.id}", headers=_platform()
        )
        assert removed.status_code == 204
        assert key not in client.app.state.store.membership_status_before_suspend

        reattached = client.post(
            f"{IDENTITIES}/{SHARED}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_A.id, "roles": ["viewer"]},
        )
        assert reattached.status_code == 201
        assert _membership(reattached.json(), ORG_A.id)["status"] == "invited"


def test_platform_personal_entitlements_for_a_member() -> None:
    with TestClient(_build_app()) as client:
        apps = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_platform(),
            json={"organization_id": None, "apps": ["usm", "mul"]},
        )
        roles = client.put(
            f"/v1/platform/users/{SHARED}/roles",
            headers=_platform(),
            json={"organization_id": None, "roles": ["editor"]},
        )
        assert apps.status_code == 200
        assert roles.status_code == 200
        assert roles.json()["organization_id"] is None
        entry = _entry(client, SHARED)
        assert entry["personal"]["apps"] == ["usm", "mul"]
        assert entry["personal"]["roles"] == ["editor"]
        assert _membership(entry, ORG_A.id)["apps"] == ["usm"]
        assert _membership(entry, ORG_A.id)["roles"] == ["viewer"]
        assert _membership(entry, ORG_B.id)["apps"] == ["usm"]
        assert _membership(entry, ORG_B.id)["roles"] == ["editor"]

        unknown = client.put(
            "/v1/platform/users/nobody/apps",
            headers=_platform(),
            json={"organization_id": None, "apps": ["usm"]},
        )
        assert unknown.status_code == 404


def test_global_suspension_and_restoration(caplog: pytest.LogCaptureFixture) -> None:
    with (
        caplog.at_level(logging.INFO, logger="user_admin_service.audit"),
        TestClient(_build_app()) as client,
    ):
        suspended = client.post(
            f"/v1/platform/users/{SHARED}/disable",
            headers=_platform(),
            json={"scope": "membership", "organization_id": ORG_A.id},
        )
        assert suspended.status_code == 204
        disabled = client.post(
            f"/v1/platform/users/{SHARED}/disable",
            headers=_platform(),
            json={"scope": "account"},
        )
        assert disabled.status_code == 204

        blocked = _entry(client, SHARED)
        assert blocked["account_status"] == "disabled"
        assert _membership(blocked, ORG_A.id)["status"] == "disabled"
        assert _membership(blocked, ORG_B.id)["status"] == "active"
        assert blocked["personal"]["status"] == "invited"

        enabled = client.post(
            f"/v1/platform/users/{SHARED}/enable",
            headers=_platform(),
            json={"scope": "account"},
        )
        assert enabled.status_code == 204
        restored = _entry(client, SHARED)
        assert restored["account_status"] == "active"
        assert _membership(restored, ORG_A.id)["status"] == "disabled"
        assert _membership(restored, ORG_B.id)["status"] == "active"

        personal = client.put(
            f"/v1/platform/users/{SHARED}/apps",
            headers=_platform(),
            json={"organization_id": None, "apps": []},
        )
        assert personal.status_code == 200

    payloads = _audit_payloads(caplog)

    def _find(action: str) -> dict:
        return next(
            p for p in payloads if p["action"] == action and p["outcome"] == "allowed"
        )

    for action in ("disable_account", "enable_account"):
        line = _find(action)
        assert line["actor"] == "dev|platform"
        assert line["target"] == SHARED
        assert line["target_scope"] == "account"
        assert line["organization_id"] is None
    membership = _find("suspend_membership")
    assert membership["target_scope"] == "membership"
    assert membership["organization_id"] == ORG_A.id
    assert _find("assign_apps")["target_scope"] == "personal"
    assert _find("get_identity")["target_scope"] == "directory"
    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "Shared@Example.com" not in joined
    assert "Bearer" not in joined


def test_directory_mutations_are_audited(caplog: pytest.LogCaptureFixture) -> None:
    with (
        caplog.at_level(logging.INFO, logger="user_admin_service.audit"),
        TestClient(_build_app()) as client,
    ):
        _onboard(client, subject=GOOGLE_SUBJECT)
        client.post(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_A.id},
        )
        client.delete(
            f"{IDENTITIES}/{GOOGLE_SUBJECT}/memberships/{ORG_A.id}",
            headers=_platform(),
        )
        client.get(IDENTITIES, headers=_platform(), params={"scope": "all"})
    outcomes = {
        (p["action"], p.get("target_scope"))
        for p in _audit_payloads(caplog)
        if p["outcome"] == "allowed"
    }
    assert ("onboard_identity", "personal") in outcomes
    assert ("attach_membership", "membership") in outcomes
    assert ("remove_membership", "membership") in outcomes
    assert ("list_directory", "directory") in outcomes
    assert "solo@example.com" not in " ".join(r.getMessage() for r in caplog.records)


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", IDENTITIES + "?scope=all", None),
        ("get", f"{IDENTITIES}/{SHARED}", None),
        ("post", IDENTITIES, {"email": "x@example.com"}),
        ("post", f"{IDENTITIES}/{ADMIN_B}/memberships", {"organization_id": ORG_A.id}),
        ("delete", f"{IDENTITIES}/{SHARED}/memberships/{ORG_B.id}", None),
    ],
)
def test_cross_scope_callers_are_denied(method: str, path: str, body) -> None:
    tokens = {
        "org_admin": mint_admin_token(
            org_id=ORG_A.id, sub=ADMIN_A, email="admin-a@local"
        ),
        "platform_with_org": _org_platform_token(),
        "viewer": _viewer_token(),
    }
    with TestClient(_build_app()) as client:
        before = _search(client, scope="all", limit=200)
        for token in tokens.values():
            kwargs = {"headers": _auth(token)}
            if body is not None:
                kwargs["json"] = body
            response = client.request(method.upper(), path, **kwargs)
            assert response.status_code == 403
            assert response.json()["error"] == "forbidden"
        kwargs = {"json": body} if body is not None else {}
        assert client.request(method.upper(), path, **kwargs).status_code == 401
        assert _search(client, scope="all", limit=200) == before


def test_denied_calls_record_audit(caplog: pytest.LogCaptureFixture) -> None:
    with (
        caplog.at_level(logging.INFO, logger="user_admin_service.audit"),
        TestClient(_build_app()) as client,
    ):
        response = client.delete(
            f"{IDENTITIES}/{SHARED}/memberships/{ORG_B.id}",
            headers=_admin(ADMIN_A, ORG_A.id),
        )
        assert response.status_code == 403
    denied = [
        p
        for p in _audit_payloads(caplog)
        if p["action"] == "remove_membership" and p["outcome"] == "denied"
    ]
    assert denied and denied[0]["actor"] == ADMIN_A
    assert denied[0]["target"] == SHARED
    assert denied[0]["target_scope"] == "membership"


@pytest.mark.parametrize(
    ("method", "path", "body", "action", "target_scope"),
    [
        ("get", IDENTITIES + "?scope=all", None, "list_directory", "directory"),
        ("get", f"{IDENTITIES}/{SHARED}", None, "get_identity", "directory"),
        ("post", IDENTITIES, {"email": "x@example.com"}, "onboard_identity", "personal"),
        (
            "post",
            f"{IDENTITIES}/{ADMIN_B}/memberships",
            {"organization_id": ORG_A.id},
            "attach_membership",
            "membership",
        ),
        (
            "delete",
            f"{IDENTITIES}/{SHARED}/memberships/{ORG_B.id}",
            None,
            "remove_membership",
            "membership",
        ),
    ],
)
def test_denied_identity_calls_record_target_scope(
    caplog: pytest.LogCaptureFixture,
    method: str,
    path: str,
    body,
    action: str,
    target_scope: str,
) -> None:
    with (
        caplog.at_level(logging.INFO, logger="user_admin_service.audit"),
        TestClient(_build_app()) as client,
    ):
        kwargs = {"headers": _admin(ADMIN_A, ORG_A.id)}
        if body is not None:
            kwargs["json"] = body
        response = client.request(method.upper(), path, **kwargs)
        assert response.status_code == 403
    denied = [
        p
        for p in _audit_payloads(caplog)
        if p["action"] == action and p["outcome"] == "denied"
    ]
    assert denied and denied[0]["target_scope"] == target_scope


def test_org_admin_stays_inside_its_organization() -> None:
    with TestClient(_build_app()) as client:
        admin_a = _admin(ADMIN_A, ORG_A.id)
        personal = client.put(
            f"/v1/admin/users/{SHARED}/apps",
            headers=admin_a,
            json={"organization_id": None, "apps": ["mul"]},
        )
        assert personal.status_code == 403

        listed = client.get("/v1/admin/users", headers=admin_a).json()
        assert {row["organization_id"] for row in listed} == {ORG_A.id}
        shared_rows = [row for row in listed if row["id"] == SHARED]
        assert len(shared_rows) == 1
        assert shared_rows[0]["roles"] == ["viewer"]

        no_org = client.post(
            "/v1/admin/users",
            headers=admin_a,
            json={"email": "new@example.com", "roles": ["viewer"], "apps": ["usm"]},
        )
        assert no_org.status_code == 422

        entry = _entry(client, SHARED)
        assert entry["personal"]["apps"] == ["usm"]
        assert _membership(entry, ORG_B.id)["roles"] == ["editor"]


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"scope": "global"},
        {"scope": "organization"},
        {"scope": "all", "organization_id": ORG_A.id},
        {"scope": "independent", "organization_id": ORG_A.id},
        {"scope": "all", "limit": 0},
        {"scope": "all", "limit": 201},
        {"scope": "all", "offset": -1},
        {"scope": "all", "q": "x" * 255},
    ],
)
def test_directory_validation_is_422(params: dict) -> None:
    with TestClient(_build_app()) as client:
        response = client.get(IDENTITIES, headers=_platform(), params=params)
        assert response.status_code == 422
        assert response.json() == {
            "error": "validation_error",
            "message": "Invalid request",
        }


def test_unknown_organization_and_identity_are_404() -> None:
    with TestClient(_build_app()) as client:
        org = client.get(
            IDENTITIES,
            headers=_platform(),
            params={"scope": "organization", "organization_id": "org_missing"},
        )
        identity = client.get(f"{IDENTITIES}/nobody", headers=_platform())
        for response in (org, identity):
            assert response.status_code == 404
            assert response.json()["error"] == "not_found"


def test_inactive_organization_is_listed_and_attachable() -> None:
    app = _build_app()
    store = app.state.store
    store.organizations[ORG_B.id] = replace(store.organizations[ORG_B.id], active=False)
    with TestClient(app) as client:
        in_b = _search(client, scope="organization", organization_id=ORG_B.id)
        shared = next(item for item in in_b["items"] if item["id"] == SHARED)
        assert _membership(shared, ORG_B.id)["organization_active"] is False
        attached = client.post(
            f"{IDENTITIES}/{SOLO_ADMIN}/memberships",
            headers=_platform(),
            json={"organization_id": ORG_B.id, "roles": ["viewer"]},
        )
        assert attached.status_code == 201


def test_openapi_documents_identity_routes() -> None:
    with TestClient(_build_app()) as client:
        schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    listing = paths[IDENTITIES]["get"]
    assert listing["tags"] == ["platform-identities"]
    assert {"200", "401", "403", "404", "422"} <= set(listing["responses"])
    assert "example" in listing["responses"]["200"]["content"]["application/json"]
    scope = next(p for p in listing["parameters"] if p["name"] == "scope")
    assert scope["required"] is True
    assert {"201", "401", "403", "409", "422"} <= set(
        paths[IDENTITIES]["post"]["responses"]
    )
    attach = paths[IDENTITIES + "/{user_id}/memberships"]["post"]
    assert {"201", "403", "404", "409", "422"} <= set(attach["responses"])
    remove = paths[IDENTITIES + "/{user_id}/memberships/{organization_id}"]["delete"]
    assert {"204", "401", "403", "404"} <= set(remove["responses"])
    assert (
        "personal grants"
        in paths["/v1/platform/users/{user_id}/apps"]["put"]["description"]
    )
