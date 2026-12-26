"""Auth0 adapters: JWT validation plus Management API stubs (USM-12+)."""

from user_admin_service.adapters.auth0.app_metadata import (
    replace_scoped_apps,
    replace_scoped_roles,
)
from user_admin_service.adapters.auth0.jwt_adapter import Auth0JwtAdapter, Auth0JwtError
from user_admin_service.adapters.auth0.stubs import (
    Auth0Invitation,
    Auth0Organization,
    Auth0PlatformPrivilege,
    Auth0UserDirectory,
)

__all__ = [
    "Auth0Invitation",
    "Auth0JwtAdapter",
    "Auth0JwtError",
    "Auth0Organization",
    "Auth0PlatformPrivilege",
    "Auth0UserDirectory",
    "replace_scoped_apps",
    "replace_scoped_roles",
]
