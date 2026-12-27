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

# Loaded lazily: `python -m user_admin_service.adapters.devauth.fixtures` must
# not find the module already imported, or runpy emits a RuntimeWarning.
_FIXTURE_EXPORTS = frozenset(
    {"MIXED_ORGANIZATIONS", "mint_persona_tokens", "seed_mixed_accounts"}
)


def __getattr__(name: str) -> object:
    if name in _FIXTURE_EXPORTS:
        from user_admin_service.adapters.devauth import fixtures

        return getattr(fixtures, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AUDIENCE",
    "CLAIM_APPS",
    "CLAIM_ORG_ID",
    "CLAIM_PERMISSIONS",
    "CLAIM_ROLES",
    "DEFAULT_DEV_JWT_SECRET",
    "MIXED_ORGANIZATIONS",
    "DevAuthAdapter",
    "Principal",
    "mint_admin_token",
    "mint_independent_token",
    "mint_persona_tokens",
    "mint_platform_token",
    "mint_token",
    "mint_viewer_token",
    "seed_mixed_accounts",
]
