"""USM-33 mixed-account DevAuth fixtures (local learning and QA only).

One persona catalog drives the ``DEV_SEED_PROFILE=mixed`` API seed, the
service regression tests, and the minted tokens Playwright and Flo'testa use.
Emails are synthetic ``@local`` addresses. Tokens are minted with the DevAuth
HS256 secret and are never valid under ``AUTH_MODE=auth0``.

Run from ``services/user-admin-service``::

    uv run python -m user_admin_service.adapters.devauth.fixtures --out <path>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from user_admin_service.adapters.devauth.claims import DEFAULT_DEV_JWT_SECRET
from user_admin_service.adapters.devauth.tokens import (
    ADMIN_PERMISSIONS,
    PLATFORM_SUB,
    mint_token,
)
from user_admin_service.adapters.memory import (
    InMemoryStore,
    MemoryPlatformPrivilege,
    seed_identity_membership,
)
from user_admin_service.domain import (
    PLATFORM_ADMIN,
    AppId,
    Email,
    Identity,
    Organization,
    Role,
    UserId,
    UserStatus,
    permissions_for_grants,
)

MIXED_SEED_PROFILE = "mixed"

ORG_A_ID = "org_a"
ORG_B_ID = "org_b"

MIXED_ORGANIZATIONS: tuple[Organization, ...] = (
    Organization(id=ORG_A_ID, name="Org A", allowed_apps=(AppId.USM, AppId.MUL)),
    Organization(id=ORG_B_ID, name="Org B", allowed_apps=(AppId.USM,)),
)

ORG_A_ADMIN_SUB = "dev|org-a-admin"
ORG_B_ADMIN_SUB = "dev|org-b-admin"
SHARED_SUB = "dev|shared"
INDEPENDENT_SUB = "dev|independent"
NONADMIN_SUB = "dev|nonadmin"


@dataclass(frozen=True, slots=True)
class SeededMembership:
    organization_id: str
    roles: tuple[Role, ...]
    apps: tuple[AppId, ...]


@dataclass(frozen=True, slots=True)
class Persona:
    """One signed-in context: the token claims a post-login Action would issue."""

    key: str
    sub: str
    email: str
    org_id: str | None
    roles: tuple[str, ...]
    permissions: tuple[str, ...]
    apps: tuple[str, ...]


def _membership_persona(
    key: str, sub: str, email: str, membership: SeededMembership
) -> Persona:
    """Token claims copied from exactly one membership, never a union."""
    return Persona(
        key=key,
        sub=sub,
        email=email,
        org_id=membership.organization_id,
        roles=tuple(role.value for role in membership.roles),
        permissions=tuple(
            sorted(permissions_for_grants(membership.roles, membership.apps))
        ),
        apps=tuple(app.value for app in membership.apps),
    )


SEEDED_MEMBERSHIPS: dict[str, tuple[str, tuple[SeededMembership, ...]]] = {
    ORG_A_ADMIN_SUB: (
        "org-a-admin@local",
        (SeededMembership(ORG_A_ID, (Role.ADMIN,), (AppId.USM, AppId.MUL)),),
    ),
    ORG_B_ADMIN_SUB: (
        "org-b-admin@local",
        (SeededMembership(ORG_B_ID, (Role.ADMIN,), (AppId.USM,)),),
    ),
    SHARED_SUB: (
        "shared@local",
        (
            SeededMembership(ORG_A_ID, (Role.EDITOR,), (AppId.USM, AppId.MUL)),
            SeededMembership(ORG_B_ID, (Role.VIEWER,), (AppId.USM,)),
        ),
    ),
    NONADMIN_SUB: (
        "nonadmin@local",
        (SeededMembership(ORG_A_ID, (Role.VIEWER,), (AppId.USM,)),),
    ),
}

INDEPENDENT_EMAIL = "dev-independent@local"
INDEPENDENT_PERSONAL_ROLES: tuple[Role, ...] = (Role.VIEWER,)
INDEPENDENT_PERSONAL_APPS: tuple[AppId, ...] = (AppId.USM,)

_SHARED_EMAIL, (_SHARED_IN_A, _SHARED_IN_B) = SEEDED_MEMBERSHIPS[SHARED_SUB]

PERSONAS: tuple[Persona, ...] = (
    Persona(
        key="platform",
        sub=PLATFORM_SUB,
        email="dev-platform@local",
        org_id=None,
        roles=("admin",),
        permissions=(PLATFORM_ADMIN, *ADMIN_PERMISSIONS),
        apps=("usm",),
    ),
    Persona(
        key="org_a_admin",
        sub=ORG_A_ADMIN_SUB,
        email=SEEDED_MEMBERSHIPS[ORG_A_ADMIN_SUB][0],
        org_id=ORG_A_ID,
        roles=("admin",),
        permissions=tuple(ADMIN_PERMISSIONS),
        apps=("usm", "mul"),
    ),
    Persona(
        key="org_b_admin",
        sub=ORG_B_ADMIN_SUB,
        email=SEEDED_MEMBERSHIPS[ORG_B_ADMIN_SUB][0],
        org_id=ORG_B_ID,
        roles=("admin",),
        permissions=tuple(ADMIN_PERMISSIONS),
        apps=("usm",),
    ),
    _membership_persona("shared_org_a", SHARED_SUB, _SHARED_EMAIL, _SHARED_IN_A),
    _membership_persona("shared_org_b", SHARED_SUB, _SHARED_EMAIL, _SHARED_IN_B),
    Persona(
        key="independent",
        sub=INDEPENDENT_SUB,
        email=INDEPENDENT_EMAIL,
        org_id=None,
        roles=tuple(role.value for role in INDEPENDENT_PERSONAL_ROLES),
        permissions=(),
        apps=tuple(app.value for app in INDEPENDENT_PERSONAL_APPS),
    ),
    _membership_persona(
        "nonadmin",
        NONADMIN_SUB,
        SEEDED_MEMBERSHIPS[NONADMIN_SUB][0],
        SEEDED_MEMBERSHIPS[NONADMIN_SUB][1][0],
    ),
)


def seed_mixed_accounts(
    store: InMemoryStore, platform_privileges: MemoryPlatformPrivilege
) -> None:
    """Seed Org A, Org B, and every persona. Safe to call more than once.

    Existing organizations and identities are kept as they are, so a second
    call never resets state an operator changed after startup.
    """
    for organization in MIXED_ORGANIZATIONS:
        if organization.id not in store.organizations:
            store.seed_organization(organization)
    for sub, (email, memberships) in SEEDED_MEMBERSHIPS.items():
        for membership in memberships:
            if (UserId(sub), membership.organization_id) in store.memberships:
                continue
            seed_identity_membership(
                store,
                user_id=sub,
                email=email,
                organization_id=membership.organization_id,
                roles=list(membership.roles),
                apps=list(membership.apps),
                status=UserStatus.ACTIVE,
            )
    independent_id = UserId(INDEPENDENT_SUB)
    if independent_id not in store.identities:
        store.identities[independent_id] = Identity(
            id=independent_id,
            email=Email(INDEPENDENT_EMAIL),
            account_status=UserStatus.ACTIVE,
            personal_roles=INDEPENDENT_PERSONAL_ROLES,
            personal_apps=INDEPENDENT_PERSONAL_APPS,
            personal_status=UserStatus.ACTIVE,
        )
        store.emails[INDEPENDENT_EMAIL.lower()] = independent_id
    platform_privileges.grant(PLATFORM_SUB)


def mint_persona_tokens(
    secret: str = DEFAULT_DEV_JWT_SECRET,
) -> dict[str, dict[str, str | None]]:
    """Deterministic HS256 tokens (no ``iat``/``exp``) keyed by persona key."""
    return {
        persona.key: {
            "sub": persona.sub,
            "email": persona.email,
            "org_id": persona.org_id,
            "token": mint_token(
                sub=persona.sub,
                email=persona.email,
                roles=persona.roles,
                permissions=persona.permissions,
                apps=persona.apps,
                org_id=persona.org_id,
                secret=secret,
            ),
        }
        for persona in PERSONAS
    }


def _dev_secret() -> str:
    return (os.getenv("DEV_JWT_SECRET") or "").strip() or DEFAULT_DEV_JWT_SECRET


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write USM-33 DevAuth persona tokens to a git-ignored JSON file.",
    )
    parser.add_argument("--out", required=True, type=Path, help="Output JSON path")
    args = parser.parse_args(argv)
    out: Path = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    personas = mint_persona_tokens(_dev_secret())
    out.write_text(json.dumps(personas, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(personas)} DevAuth personas to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
