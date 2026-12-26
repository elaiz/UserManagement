"""DevAuth — local-only HS256 JWTs for API practice before Auth0."""

from user_admin_service.adapters.devauth.adapter import DevAuthAdapter
from user_admin_service.adapters.devauth.claims import (
    AUDIENCE,
    CLAIM_APPS,
    CLAIM_ORG_ID,
    CLAIM_PERMISSIONS,
    CLAIM_ROLES,
    DEFAULT_DEV_JWT_SECRET,
)
from user_admin_service.adapters.devauth.tokens import (
    mint_admin_token,
    mint_independent_token,
    mint_platform_token,
    mint_token,
    mint_viewer_token,
)
from user_admin_service.adapters.principal import Principal

__all__ = [
    "AUDIENCE",
    "CLAIM_APPS",
    "CLAIM_ORG_ID",
    "CLAIM_PERMISSIONS",
    "CLAIM_ROLES",
    "DEFAULT_DEV_JWT_SECRET",
    "DevAuthAdapter",
    "Principal",
    "mint_admin_token",
    "mint_independent_token",
    "mint_platform_token",
    "mint_token",
    "mint_viewer_token",
]
