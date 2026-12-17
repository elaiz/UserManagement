"""Namespaced claim keys matching docs/auth0-claims.md (USM-7)."""

CLAIM_ROLES = "https://elaiz.app/roles"
CLAIM_PERMISSIONS = "https://elaiz.app/permissions"
CLAIM_APPS = "https://elaiz.app/apps"
CLAIM_ORG_ID = "https://elaiz.app/org_id"

AUDIENCE = "https://api.usm.elaiz.local"

# Fixed local secret — documented in .env.example. Never use in production.
DEFAULT_DEV_JWT_SECRET = "usm-dev-jwt-secret-local-only-not-for-production"
