"""Namespaced claim keys matching docs/auth0-claims.md (USM-7)."""

from user_admin_service.adapters.claim_keys import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
)

# Fixed local secret — documented in .env.example. Never use in production.
DEFAULT_DEV_JWT_SECRET = "usm-dev-jwt-secret-local-only-not-for-production"

__all__ = [
    "AUDIENCE",
    "CLAIM_APPS",
    "CLAIM_ORG_ID",
    "CLAIM_PERMISSIONS",
    "CLAIM_ROLES",
    "DEFAULT_DEV_JWT_SECRET",
]
