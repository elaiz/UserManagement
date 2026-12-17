"""Invite + list flows against in-memory ports (offline)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from user_admin_service.adapters.memory import build_memory_ports
from user_admin_service.application import invite_user, list_users
from user_admin_service.domain import AppId, Email, Organization, Role, UserStatus

ORG = Organization(id="org_test", name="Test Org")

_MEMORY_SRC = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "user_admin_service"
    / "adapters"
    / "memory"
)


def test_invite() -> None:
    directory, invitation, organizations, _ = build_memory_ports(
        seed_organizations=[ORG]
    )

    user = invite_user(
        invitation,
        organizations,
        Email("new.user@example.com"),
        ORG.id,
        [Role.VIEWER],
        [AppId.USM],
    )

    assert user.status is UserStatus.INVITED
    assert user.email == Email("new.user@example.com")
    assert user.organization_id == ORG.id
    assert user.roles == (Role.VIEWER,)
    assert user.apps == (AppId.USM,)

    listed = list_users(directory)
    assert len(listed) == 1
    assert listed[0].id == user.id


def test_invite_unknown_organization_fails() -> None:
    _, invitation, organizations, _ = build_memory_ports(seed_organizations=[ORG])

    with pytest.raises(ValueError, match="Unknown organization"):
        invite_user(
            invitation,
            organizations,
            Email("stranger@example.com"),
            "org_missing",
            [Role.VIEWER],
            [AppId.USM],
        )


def test_memory_path_has_no_httpx_or_auth0_sdk() -> None:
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
                root = name.split(".")[0]
                if root in forbidden_roots:
                    found.add(name)
    assert not found, f"memory adapters import network/Auth0 modules: {found}"
