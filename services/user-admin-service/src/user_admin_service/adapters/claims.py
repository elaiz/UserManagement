"""Map verified JWT claims onto a Principal for DevAuth and Auth0."""

from __future__ import annotations

from collections.abc import Mapping

from user_admin_service.adapters.claim_keys import (
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
)
from user_admin_service.adapters.principal import Principal


class ClaimMappingError(ValueError):
    """Raised when a namespaced claim is present but not a list of strings."""


def _string_list(payload: Mapping[str, object], claim: str) -> list[str]:
    value = payload.get(claim)
    if value is None:
        return []
    if not isinstance(value, list):
        raise ClaimMappingError(f"Invalid {claim} claim")
    return [str(item) for item in value]


def principal_from_claims(payload: Mapping[str, object]) -> Principal:
    """Build a Principal from namespaced Elaiz claims.

    Auth0 access tokens often omit ``email``. Callers must not treat a missing
    email as proof of identity; the SPA reads email from the ID token user.
    """
    return Principal(
        sub=str(payload["sub"]),
        email=str(payload.get("email") or ""),
        roles=_string_list(payload, CLAIM_ROLES),
        permissions=_string_list(payload, CLAIM_PERMISSIONS),
        apps=_string_list(payload, CLAIM_APPS),
        org_id=str(payload.get(CLAIM_ORG_ID) or ""),
    )
