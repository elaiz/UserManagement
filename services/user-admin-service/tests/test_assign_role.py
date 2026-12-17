"""Role, app, and disable flows against in-memory ports (offline)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from user_admin_service.adapters.memory import build_memory_ports
from user_admin_service.application import (
    assign_apps,
    assign_apps_in_organization,
    assign_roles,
    assign_roles_in_organization,
    get_user,
    invite_user,
    set_user_blocked,
)
from user_admin_service.domain import AppId, Email, Organization, Role, UserStatus

ORG = Organization(id="org_test", name="Test Org")

_SRC = Path(__file__).resolve().parents[1] / "src" / "user_admin_service"


def _seed_invited_user():
    directory, invitation, organizations, _ = build_memory_ports(
        seed_organizations=[ORG]
    )
    user = invite_user(
        invitation,
        organizations,
        Email("editor@example.com"),
        ORG.id,
        [Role.VIEWER],
        [AppId.USM],
    )
    return directory, user


def test_assign_role() -> None:
    directory, user = _seed_invited_user()

    updated = assign_roles(directory, user.id, [Role.EDITOR, Role.ADMIN])

    assert updated.roles == (Role.EDITOR, Role.ADMIN)
    assert get_user(directory, user.id) == updated


def test_assign_apps() -> None:
    directory, user = _seed_invited_user()

    updated = assign_apps(directory, user.id, [AppId.USM, AppId.MUL])

    assert updated.apps == (AppId.USM, AppId.MUL)
    assert get_user(directory, user.id) == updated


def test_assign_in_other_organization_does_not_change_the_user() -> None:
    directory, user = _seed_invited_user()

    with pytest.raises(KeyError, match="Unknown user"):
        assign_roles_in_organization(
            directory, user.id, [Role.ADMIN], "org_other"
        )
    with pytest.raises(KeyError, match="Unknown user"):
        assign_apps_in_organization(
            directory, user.id, [AppId.MUL], "org_other"
        )

    unchanged = get_user(directory, user.id)
    assert unchanged is not None
    assert unchanged.roles == (Role.VIEWER,)
    assert unchanged.apps == (AppId.USM,)


def test_set_blocked_disables_user() -> None:
    directory, user = _seed_invited_user()

    disabled = set_user_blocked(directory, user.id, True)
    assert disabled.status is UserStatus.DISABLED

    reactivated = set_user_blocked(directory, user.id, False)
    assert reactivated.status is UserStatus.INVITED


def test_use_cases_do_not_import_fastapi_or_auth0() -> None:
    path = _SRC / "application" / "use_cases.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
            if node.module.startswith("user_admin_service."):
                imported.add(node.module)

    assert "fastapi" not in imported
    assert "user_admin_service.api" not in imported
    assert not any(
        name == "user_admin_service.adapters.auth0"
        or name.startswith("user_admin_service.adapters.auth0.")
        for name in imported
    )
