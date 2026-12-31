"""USM-33 — mixed-account regression: personas, delegation, and scope boundaries."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from user_admin_service.adapters.devauth import (
    DEFAULT_DEV_JWT_SECRET,
    mint_admin_token,
)
from user_admin_service.adapters.devauth.fixtures import (
    ORG_A_ID,
    ORG_B_ID,
    PERSONAS,
    main,
    mint_persona_tokens,
    seed_mixed_accounts,
)
from user_admin_service.api.app import create_app
from user_admin_service.domain import AppId, Role, UserId, UserStatus

SHARED = "dev|shared"
ORG_A_ADMIN = "dev|org-a-admin"
ORG_B_ADMIN = "dev|org-b-admin"
NONADMIN = "dev|nonadmin"
INDEPENDENT = "dev|independent"

TOKENS = {
    key: value["token"] for key, value in mint_persona_tokens().items()
}


@pytest.fixture(autouse=True)
def _mixed_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DEV_SEED_PROFILE", "mixed")
    monkeypatch.setenv("DEV_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    monkeypatch.delenv("AUTH0_PLATFORM_SUBJECT", raising=False)


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def _auth(persona_or_token: str) -> dict[str, str]:
    token = TOKENS.get(persona_or_token, persona_or_token)
    return {"Authorization": f"Bearer {token}"}


def _store_snapshot(app) -> dict[str, object]:
    store = app.state.store
    return {
        "identities": dict(store.identities),
        "memberships": dict(store.memberships),
        "emails": dict(store.emails),
        "organizations": dict(store.organizations),
        "platform_subjects": set(store.platform_subjects),
    }


def _member_ids(response) -> set[str]:
    assert response.status_code == 200
    return {row["id"] for row in response.json()}


def _platform_row(client: TestClient, organization_id: str, user_id: str) -> dict:
    response = client.get(
        "/v1/platform/users",
        headers=_auth("platform"),
        params={"organization_id": organization_id},
    )
    assert response.status_code == 200
    return next(row for row in response.json() if row["id"] == user_id)


def _identity(client: TestClient, user_id: str) -> dict:
    response = client.get(
        f"/v1/platform/identities/{user_id}", headers=_auth("platform")
    )
    assert response.status_code == 200
    return response.json()


def _membership(entry: dict, organization_id: str) -> dict:
    return next(
        item
        for item in entry["memberships"]
        if item["organization_id"] == organization_id
    )


def _assert_forbidden_without_member_data(response) -> None:
    assert response.status_code == 403
    body = response.json()
    assert body["error"] == "forbidden"
    assert "@local" not in response.text
    assert SHARED not in response.text


# --- Seed and personas -------------------------------------------------------


def test_mixed_profile_seeds_organizations_personas_and_defaults(app) -> None:
    store = app.state.store
    assert {"org_local", ORG_A_ID, ORG_B_ID} <= set(store.organizations)
    assert store.organizations[ORG_A_ID].allowed_apps == (AppId.USM, AppId.MUL)
    assert store.organizations[ORG_B_ID].allowed_apps == (AppId.USM,)
    assert {"dev|platform"} == store.platform_subjects
    # Default DevAuth fixtures keep working next to the mixed personas.
    assert (UserId("dev|admin"), "org_local") in store.memberships

    shared_a = store.memberships[(UserId(SHARED), ORG_A_ID)]
    shared_b = store.memberships[(UserId(SHARED), ORG_B_ID)]
    assert shared_a.roles == (Role.EDITOR,)
    assert shared_a.apps == (AppId.USM, AppId.MUL)
    assert shared_b.roles == (Role.VIEWER,)
    assert shared_b.apps == (AppId.USM,)

    independent = store.identities[UserId(INDEPENDENT)]
    assert store.memberships_for(UserId(INDEPENDENT)) == []
    assert independent.personal_roles == (Role.VIEWER,)
    assert independent.personal_apps == (AppId.USM,)
    assert independent.personal_status is UserStatus.ACTIVE


def test_mixed_seed_is_idempotent(app) -> None:
    before = _store_snapshot(app)
    seed_mixed_accounts(app.state.store, app.state.platform_privileges)
    assert _store_snapshot(app) == before


def test_profile_is_ignored_under_auth0(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "auth0")
    store = create_app().state.store
    assert ORG_A_ID not in store.organizations
    assert ORG_B_ID not in store.organizations
    assert store.identities == {}
    assert store.platform_subjects == set()


def test_blank_profile_keeps_default_dev_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEV_SEED_PROFILE", "  ")
    store = create_app().state.store
    assert set(store.organizations) == {"org_local"}
    assert set(store.identities) == {UserId("dev|admin")}


def test_unknown_profile_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEV_SEED_PROFILE", "mixd")
    with pytest.raises(ValueError, match="DEV_SEED_PROFILE"):
        create_app()


def test_persona_tokens_are_deterministic_and_written_by_cli(tmp_path: Path) -> None:
    first = mint_persona_tokens()
    assert first == mint_persona_tokens()
    assert set(first) == {persona.key for persona in PERSONAS}
    assert len(first) == 7
    assert first["shared_org_a"]["sub"] == first["shared_org_b"]["sub"] == SHARED
    assert first["platform"]["org_id"] is None
    assert first["independent"]["org_id"] is None
    assert mint_persona_tokens("usm33-alternate-dev-secret-local-only") != first

    out = tmp_path / "nested" / "personas.json"
    assert main(["--out", str(out)]) == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written == first


def test_persona_sessions_carry_one_context(client: TestClient) -> None:
    expected = {
        "platform": None,
        "org_a_admin": ORG_A_ID,
        "org_b_admin": ORG_B_ID,
        "shared_org_a": ORG_A_ID,
        "shared_org_b": ORG_B_ID,
        "independent": None,
        "nonadmin": ORG_A_ID,
    }
    for key, org_id in expected.items():
        response = client.get("/v1/admin/session", headers=_auth(key))
        assert response.status_code == 200, key
        assert response.json()["org_id"] == org_id, key
    shared_a = client.get("/v1/admin/session", headers=_auth("shared_org_a")).json()
    shared_b = client.get("/v1/admin/session", headers=_auth("shared_org_b")).json()
    assert shared_a["roles"] == ["editor"]
    assert shared_a["apps"] == ["usm", "mul"]
    assert shared_b["roles"] == ["viewer"]
    assert shared_b["apps"] == ["usm"]
    assert shared_b["permissions"] == []


# --- Organization lifecycle ---------------------------------------------------


def test_organization_lifecycle_gates_admin_routes(client: TestClient) -> None:
    created = client.post(
        "/v1/platform/organizations",
        headers=_auth("platform"),
        json={"name": "Org C"},
    )
    assert created.status_code == 201
    org_c = created.json()["id"]

    duplicate = client.post(
        "/v1/platform/organizations",
        headers=_auth("platform"),
        json={"name": "org c"},
    )
    assert duplicate.status_code == 409

    attached = client.post(
        f"/v1/platform/identities/{ORG_B_ADMIN}/memberships",
        headers=_auth("platform"),
        json={
            "organization_id": org_c,
            "roles": ["admin"],
            "apps": ["usm"],
            "status": "active",
        },
    )
    assert attached.status_code == 201
    org_c_admin = mint_admin_token(
        org_id=org_c, sub=ORG_B_ADMIN, email="org-b-admin@local"
    )
    assert client.get("/v1/admin/users", headers=_auth(org_c_admin)).status_code == 200

    deactivated = client.post(
        f"/v1/platform/organizations/{org_c}/deactivate", headers=_auth("platform")
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False
    assert client.get("/v1/admin/users", headers=_auth(org_c_admin)).status_code == 403
    # The same person's Org B membership is not affected.
    assert client.get("/v1/admin/users", headers=_auth("org_b_admin")).status_code == 200

    reactivated = client.post(
        f"/v1/platform/organizations/{org_c}/reactivate", headers=_auth("platform")
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["active"] is True
    assert client.get("/v1/admin/users", headers=_auth(org_c_admin)).status_code == 200


# --- Delegation ---------------------------------------------------------------


def test_delegation_appoint_and_revoke_shared_member_in_org_b(
    client: TestClient,
) -> None:
    shared_b_admin = mint_admin_token(
        org_id=ORG_B_ID, sub=SHARED, email="shared@local"
    )
    assert client.get("/v1/admin/users", headers=_auth(shared_b_admin)).status_code == 403

    appointed = client.post(
        f"/v1/platform/organizations/{ORG_B_ID}/administrators",
        headers=_auth("platform"),
        json={"user_id": SHARED},
    )
    assert appointed.status_code == 201
    assert "admin" in appointed.json()["roles"]
    listed = client.get("/v1/admin/users", headers=_auth(shared_b_admin))
    assert _member_ids(listed) == {ORG_B_ADMIN, SHARED}
    # Org A is untouched: still editor, and not an Org A administrator.
    assert _platform_row(client, ORG_A_ID, SHARED)["roles"] == ["editor"]

    revoked = client.delete(
        f"/v1/platform/organizations/{ORG_B_ID}/administrators/{SHARED}",
        headers=_auth("platform"),
    )
    assert revoked.status_code == 200
    assert revoked.json()["roles"] == ["viewer"]
    assert client.get("/v1/admin/users", headers=_auth(shared_b_admin)).status_code == 403
    kept = _membership(_identity(client, SHARED), ORG_B_ID)
    assert kept["roles"] == ["viewer"]
    assert kept["status"] == "active"


# --- Independent onboarding ---------------------------------------------------


def test_independent_onboarding_with_pinned_google_subject(
    client: TestClient,
) -> None:
    subject = "google-oauth2|usm33-fixture"
    onboarded = client.post(
        "/v1/platform/identities",
        headers=_auth("platform"),
        json={
            "email": "usm33-google@local",
            "subject": subject,
            "roles": ["viewer"],
            "apps": ["usm"],
        },
    )
    assert onboarded.status_code == 201
    entry = onboarded.json()
    assert entry["id"] == subject
    assert entry["independent"] is True
    personal_before = entry["personal"]

    same_subject = client.post(
        "/v1/platform/identities",
        headers=_auth("platform"),
        json={"email": "usm33-other@local", "subject": subject},
    )
    same_email = client.post(
        "/v1/platform/identities",
        headers=_auth("platform"),
        json={"email": "USM33-google@local", "subject": "google-oauth2|other"},
    )
    assert same_subject.status_code == 409
    assert same_email.status_code == 409

    attached = client.post(
        f"/v1/platform/identities/{subject}/memberships",
        headers=_auth("platform"),
        json={"organization_id": ORG_B_ID, "roles": ["viewer"], "apps": ["usm"]},
    )
    assert attached.status_code == 201
    assert attached.json()["independent"] is False
    assert attached.json()["personal"] == personal_before

    removed = client.delete(
        f"/v1/platform/identities/{subject}/memberships/{ORG_B_ID}",
        headers=_auth("platform"),
    )
    assert removed.status_code == 204
    after = _identity(client, subject)
    assert after["independent"] is True
    assert after["personal"] == personal_before


# --- Membership, roles, and apps ---------------------------------------------


def test_org_a_role_and_app_changes_leave_org_b_unchanged(
    client: TestClient,
) -> None:
    org_b_before = _platform_row(client, ORG_B_ID, SHARED)

    role = client.put(
        f"/v1/admin/users/{SHARED}/roles",
        headers=_auth("org_a_admin"),
        json={"roles": ["viewer"]},
    )
    assert role.status_code == 200
    assert role.json()["organization_id"] == ORG_A_ID
    assert role.json()["roles"] == ["viewer"]
    assert _platform_row(client, ORG_B_ID, SHARED) == org_b_before

    removed_mul = client.put(
        f"/v1/admin/users/{SHARED}/apps",
        headers=_auth("org_a_admin"),
        json={"apps": ["usm"]},
    )
    assert removed_mul.status_code == 200
    granted_mul = client.put(
        f"/v1/admin/users/{SHARED}/apps",
        headers=_auth("org_a_admin"),
        json={"apps": ["usm", "mul"]},
    )
    assert granted_mul.status_code == 200
    assert granted_mul.json()["apps"] == ["usm", "mul"]
    assert _platform_row(client, ORG_B_ID, SHARED) == org_b_before

    # Org B's ceiling is usm only, so neither admin can grant mul there.
    denied_org_admin = client.put(
        f"/v1/admin/users/{SHARED}/apps",
        headers=_auth("org_b_admin"),
        json={"apps": ["usm", "mul"]},
    )
    denied_platform = client.put(
        f"/v1/platform/users/{SHARED}/apps",
        headers=_auth("platform"),
        json={"organization_id": ORG_B_ID, "apps": ["usm", "mul"]},
    )
    assert denied_org_admin.status_code == 403
    assert denied_platform.status_code == 403


def test_mul_grant_outside_org_b_ceiling_stays_ineffective(
    client: TestClient,
) -> None:
    widened = client.patch(
        f"/v1/platform/organizations/{ORG_B_ID}/allowed-apps",
        headers=_auth("platform"),
        json={"allowed_apps": ["usm", "mul"]},
    )
    assert widened.status_code == 200
    granted = client.put(
        f"/v1/platform/users/{SHARED}/apps",
        headers=_auth("platform"),
        json={"organization_id": ORG_B_ID, "apps": ["usm", "mul"]},
    )
    assert granted.status_code == 200
    narrowed = client.patch(
        f"/v1/platform/organizations/{ORG_B_ID}/allowed-apps",
        headers=_auth("platform"),
        json={"allowed_apps": ["usm"]},
    )
    assert narrowed.status_code == 200

    org_b = _membership(_identity(client, SHARED), ORG_B_ID)
    assert org_b["apps"] == ["usm", "mul"]
    assert org_b["effective_apps"] == ["usm"]
    org_a = _membership(_identity(client, SHARED), ORG_A_ID)
    assert org_a["effective_apps"] == ["usm", "mul"]


# --- Boundaries ---------------------------------------------------------------


def test_org_admins_list_only_their_own_members(client: TestClient) -> None:
    org_a = client.get("/v1/admin/users", headers=_auth("org_a_admin"))
    org_b = client.get("/v1/admin/users", headers=_auth("org_b_admin"))
    assert _member_ids(org_a) == {ORG_A_ADMIN, SHARED, NONADMIN}
    assert _member_ids(org_b) == {ORG_B_ADMIN, SHARED}
    assert all(row["organization_id"] == ORG_A_ID for row in org_a.json())
    assert all(row["organization_id"] == ORG_B_ID for row in org_b.json())
    assert "org-b-admin@local" not in org_a.text
    assert "org-a-admin@local" not in org_b.text
    assert "nonadmin@local" not in org_b.text


def test_org_a_admin_cannot_touch_org_b_only_member(client: TestClient) -> None:
    attempts = [
        client.put(
            f"/v1/admin/users/{ORG_B_ADMIN}/roles",
            headers=_auth("org_a_admin"),
            json={"roles": ["viewer"]},
        ),
        client.put(
            f"/v1/admin/users/{ORG_B_ADMIN}/apps",
            headers=_auth("org_a_admin"),
            json={"apps": ["usm"]},
        ),
        client.patch(
            f"/v1/admin/users/{ORG_B_ADMIN}/status",
            headers=_auth("org_a_admin"),
            json={"status": "disabled"},
        ),
        client.post(
            f"/v1/admin/users/{ORG_B_ADMIN}/disable",
            headers=_auth("org_a_admin"),
            json={"scope": "membership", "organization_id": ORG_A_ID},
        ),
    ]
    # The membership does not exist in the caller's organization.
    assert [response.status_code for response in attempts] == [404, 404, 404, 404]

    cross_org = client.post(
        f"/v1/admin/users/{SHARED}/disable",
        headers=_auth("org_a_admin"),
        json={"scope": "membership", "organization_id": ORG_B_ID},
    )
    assert cross_org.status_code == 403
    assert _platform_row(client, ORG_B_ID, ORG_B_ADMIN)["status"] == "active"
    assert _platform_row(client, ORG_B_ID, SHARED)["status"] == "active"


_PLATFORM_ROUTES: list[tuple[str, str, dict | None]] = [
    ("GET", "/v1/platform/users", None),
    (
        "POST",
        "/v1/platform/users",
        {
            "email": "usm33-sneak@local",
            "organization_id": None,
            "roles": ["viewer"],
            "apps": ["usm"],
        },
    ),
    ("PUT", f"/v1/platform/users/{SHARED}/roles", {"organization_id": ORG_B_ID, "roles": ["admin"]}),
    ("PUT", f"/v1/platform/users/{SHARED}/apps", {"organization_id": None, "apps": ["usm", "mul"]}),
    ("PATCH", f"/v1/platform/users/{SHARED}/status", {"organization_id": ORG_B_ID, "status": "disabled"}),
    ("POST", f"/v1/platform/users/{ORG_B_ADMIN}/disable", {"scope": "account"}),
    ("POST", f"/v1/platform/users/{SHARED}/enable", {"scope": "account"}),
    ("GET", "/v1/platform/organizations", None),
    ("POST", "/v1/platform/organizations", {"name": "Sneaky Org"}),
    ("GET", f"/v1/platform/organizations/{ORG_B_ID}", None),
    ("PATCH", f"/v1/platform/organizations/{ORG_B_ID}", {"name": "Renamed B"}),
    ("POST", f"/v1/platform/organizations/{ORG_B_ID}/deactivate", None),
    ("POST", f"/v1/platform/organizations/{ORG_A_ID}/reactivate", None),
    ("PATCH", f"/v1/platform/organizations/{ORG_B_ID}/allowed-apps", {"allowed_apps": ["usm", "mul"]}),
    ("GET", f"/v1/platform/organizations/{ORG_B_ID}/administrators", None),
    ("POST", f"/v1/platform/organizations/{ORG_B_ID}/administrators", {"user_id": SHARED}),
    ("DELETE", f"/v1/platform/organizations/{ORG_B_ID}/administrators/{ORG_B_ADMIN}", None),
    ("GET", "/v1/platform/identities?scope=all", None),
    ("GET", f"/v1/platform/identities/{SHARED}", None),
    ("POST", "/v1/platform/identities", {"email": "usm33-sneak2@local"}),
    (
        "POST",
        f"/v1/platform/identities/{ORG_A_ADMIN}/memberships",
        {"organization_id": ORG_B_ID, "roles": ["admin"], "apps": ["usm"], "status": "active"},
    ),
    ("DELETE", f"/v1/platform/identities/{SHARED}/memberships/{ORG_B_ID}", None),
]


@pytest.mark.parametrize(("method", "path", "body"), _PLATFORM_ROUTES)
def test_org_admin_is_denied_every_platform_route(
    app, client: TestClient, method: str, path: str, body: dict | None
) -> None:
    before = _store_snapshot(app)
    response = client.request(method, path, headers=_auth("org_a_admin"), json=body)
    _assert_forbidden_without_member_data(response)
    assert _store_snapshot(app) == before
    assert app.state.store.platform_subjects == {"dev|platform"}


@pytest.mark.parametrize(
    "persona", ["nonadmin", "independent", "shared_org_a", "shared_org_b"]
)
def test_non_admin_personas_get_no_member_data(
    client: TestClient, persona: str
) -> None:
    for path in ("/v1/admin/users", "/v1/platform/users", "/v1/platform/organizations"):
        _assert_forbidden_without_member_data(
            client.get(path, headers=_auth(persona))
        )
    _assert_forbidden_without_member_data(
        client.get("/v1/platform/identities?scope=all", headers=_auth(persona))
    )


def test_scope_switch_returns_one_projection_per_organization(
    client: TestClient,
) -> None:
    in_a = _platform_row(client, ORG_A_ID, SHARED)
    in_b = _platform_row(client, ORG_B_ID, SHARED)
    assert (in_a["organization_id"], in_a["roles"], in_a["apps"]) == (
        ORG_A_ID,
        ["editor"],
        ["usm", "mul"],
    )
    assert (in_b["organization_id"], in_b["roles"], in_b["apps"]) == (
        ORG_B_ID,
        ["viewer"],
        ["usm"],
    )
    org_b_list = client.get(
        "/v1/platform/users",
        headers=_auth("platform"),
        params={"organization_id": ORG_B_ID},
    ).json()
    assert {row["organization_id"] for row in org_b_list} == {ORG_B_ID}
    assert NONADMIN not in {row["id"] for row in org_b_list}

    org_a_view = next(
        row
        for row in client.get("/v1/admin/users", headers=_auth("org_a_admin")).json()
        if row["id"] == SHARED
    )
    org_b_view = next(
        row
        for row in client.get("/v1/admin/users", headers=_auth("org_b_admin")).json()
        if row["id"] == SHARED
    )
    assert org_a_view == in_a
    assert org_b_view == in_b


# --- Global vs membership suspension -----------------------------------------


def test_membership_suspension_versus_account_disable(client: TestClient) -> None:
    def ping(persona: str) -> int:
        return client.get("/v1/admin/ping", headers=_auth(persona)).status_code

    assert (ping("shared_org_a"), ping("shared_org_b")) == (200, 200)

    suspended = client.post(
        f"/v1/admin/users/{SHARED}/disable",
        headers=_auth("org_a_admin"),
        json={"scope": "membership", "organization_id": ORG_A_ID},
    )
    assert suspended.status_code == 204
    assert (ping("shared_org_a"), ping("shared_org_b")) == (403, 200)
    org_b_view = next(
        row
        for row in client.get("/v1/admin/users", headers=_auth("org_b_admin")).json()
        if row["id"] == SHARED
    )
    assert org_b_view["status"] == "active"

    disabled = client.post(
        f"/v1/platform/users/{SHARED}/disable",
        headers=_auth("platform"),
        json={"scope": "account"},
    )
    assert disabled.status_code == 204
    assert (ping("shared_org_a"), ping("shared_org_b")) == (403, 403)

    enabled = client.post(
        f"/v1/platform/users/{SHARED}/enable",
        headers=_auth("platform"),
        json={"scope": "account"},
    )
    assert enabled.status_code == 204
    assert (ping("shared_org_a"), ping("shared_org_b")) == (403, 200)
    entry = _identity(client, SHARED)
    assert entry["account_status"] == "active"
    assert _membership(entry, ORG_A_ID)["status"] == "disabled"
    assert _membership(entry, ORG_B_ID)["status"] == "active"


def test_disabling_an_org_admin_account_blocks_admin_routes(
    client: TestClient,
) -> None:
    assert client.get("/v1/admin/users", headers=_auth("org_a_admin")).status_code == 200
    disabled = client.post(
        f"/v1/platform/users/{ORG_A_ADMIN}/disable",
        headers=_auth("platform"),
        json={"scope": "account"},
    )
    assert disabled.status_code == 204
    assert client.get("/v1/admin/users", headers=_auth("org_a_admin")).status_code == 403
    assert client.get("/v1/admin/users", headers=_auth("org_b_admin")).status_code == 200
