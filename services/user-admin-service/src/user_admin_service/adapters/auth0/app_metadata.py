"""Scoped Auth0 ``app_metadata.elaiz`` writes (see docs/auth0-claims.md)."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

from user_admin_service.domain import AppId, Role


def _scope_entry(updated: dict[str, Any], organization_id: str | None) -> dict:
    elaiz = updated.get("elaiz")
    if not isinstance(elaiz, dict):
        raise KeyError("Unknown user")
    if organization_id is None:
        scope = elaiz.get("personal")
    else:
        organizations = elaiz.get("organizations")
        scope = (
            organizations.get(organization_id)
            if isinstance(organizations, dict)
            else None
        )
    if not isinstance(scope, dict):
        raise KeyError("Unknown user")
    return scope


def replace_scoped_roles(
    app_metadata: Mapping[str, Any],
    organization_id: str | None,
    roles: Sequence[Role],
) -> dict[str, Any]:
    """Return a copy of ``app_metadata`` with only one scope's roles replaced.

    ``organization_id`` selects ``elaiz.organizations[organization_id]``;
    ``None`` selects ``elaiz.personal``. Flat top-level ``roles`` / ``apps``
    are never written, and every other key is preserved. A missing scope
    entry raises ``KeyError`` so callers can map it to 404.
    """
    updated = copy.deepcopy(dict(app_metadata))
    _scope_entry(updated, organization_id)["roles"] = [
        Role(role).value for role in roles
    ]
    return updated


def replace_scoped_apps(
    app_metadata: Mapping[str, Any],
    organization_id: str | None,
    apps: Sequence[AppId],
) -> dict[str, Any]:
    """Return a copy of ``app_metadata`` with only one scope's apps replaced.

    ``organization_id`` selects ``elaiz.organizations[organization_id]``;
    ``None`` selects ``elaiz.personal``. An empty ``apps`` clears that scope
    only. Flat top-level ``roles`` / ``apps`` are never written, and every
    other key (``roles``, ``status``, ``platform_granted``, ...) is preserved.
    A missing scope entry raises ``KeyError`` so callers can map it to 404.
    """
    updated = copy.deepcopy(dict(app_metadata))
    _scope_entry(updated, organization_id)["apps"] = [
        AppId(app).value for app in apps
    ]
    return updated
