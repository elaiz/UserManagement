import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from user_admin_service.adapters.devauth.fixtures import (
    MIXED_ORGANIZATIONS,
    MIXED_SEED_PROFILE,
    seed_mixed_accounts,
)
from user_admin_service.adapters.memory import (
    MemoryPlatformPrivilege,
    build_memory_ports,
    seed_identity_membership,
)
from user_admin_service.api.audit import configure_audit_logging
from user_admin_service.api.auth import ForbiddenError, UnauthorizedError
from user_admin_service.api.errors import ConflictError, NotFoundError, ValidationError
from user_admin_service.api.routers import admin, health, identities, platform, users
from user_admin_service.api.routers import organizations as organization_routes
from user_admin_service.domain import AppId, Organization, Role, UserStatus

# Matches DevAuth demo org_id so invite works with local tokens.
# Seeded organizations keep both products so existing admin fixtures retain MUL.
_DEFAULT_ORG = Organization(
    id="org_local",
    name="Local Dev Org",
    allowed_apps=(AppId.USM, AppId.MUL),
)
_DEFAULT_CORS_ORIGINS = (
    "http://localhost:5174",
    "http://127.0.0.1:5174",
)


def _auth_mode() -> str:
    return os.getenv("AUTH_MODE", "auth0").strip().lower()


def _dev_seed_profile() -> str:
    """Optional AUTH_MODE=dev fixture set. Unknown values fail at startup."""
    profile = (os.getenv("DEV_SEED_PROFILE") or "").strip().lower()
    if profile and profile != MIXED_SEED_PROFILE:
        raise ValueError(f"Unknown DEV_SEED_PROFILE: {profile}")
    return profile


def _cors_origins() -> list[str]:
    raw = (os.getenv("CORS_ORIGINS") or "").strip()
    if not raw:
        return list(_DEFAULT_CORS_ORIGINS)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _seed_dev_directory(store, platform_privileges: MemoryPlatformPrivilege) -> None:
    """Local AUTH_MODE=dev fixtures: org admin membership and platform grant."""
    if "org_local" not in store.organizations:
        return
    seed_identity_membership(
        store,
        user_id="dev|admin",
        email="dev-admin@local",
        organization_id="org_local",
        roles=[Role.ADMIN],
        apps=[AppId.USM, AppId.MUL],
        status=UserStatus.ACTIVE,
    )
    platform_privileges.grant("dev|platform")


def _bootstrap_auth0_platform_grant(
    platform_privileges: MemoryPlatformPrivilege,
) -> None:
    """Optional local AUTH_MODE=auth0 operator grant. Never inferred from org_id."""
    subject = (os.getenv("AUTH0_PLATFORM_SUBJECT") or "").strip()
    if subject:
        platform_privileges.grant(subject)


def create_app(
    seed_organizations: list[Organization] | None = None,
) -> FastAPI:
    configure_audit_logging()
    app = FastAPI(title="UserManagement Admin API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    auth_mode = _auth_mode()
    # DEV_SEED_PROFILE is ignored under Auth0 so no fixture can reach a real tenant.
    seed_profile = _dev_seed_profile() if auth_mode == "dev" else ""
    organizations_to_seed = (
        [_DEFAULT_ORG] if seed_organizations is None else list(seed_organizations)
    )
    if seed_profile == MIXED_SEED_PROFILE:
        seeded_ids = {organization.id for organization in organizations_to_seed}
        organizations_to_seed.extend(
            organization
            for organization in MIXED_ORGANIZATIONS
            if organization.id not in seeded_ids
        )
    directory, invitation, organizations, store = build_memory_ports(
        seed_organizations=organizations_to_seed
    )
    platform_privileges = MemoryPlatformPrivilege(store)
    if auth_mode == "dev":
        _seed_dev_directory(store, platform_privileges)
        if seed_profile == MIXED_SEED_PROFILE:
            seed_mixed_accounts(store, platform_privileges)
    elif auth_mode == "auth0":
        _bootstrap_auth0_platform_grant(platform_privileges)

    app.state.directory = directory
    app.state.invitation = invitation
    app.state.organizations = organizations
    app.state.platform_privileges = platform_privileges
    app.state.store = store

    app.include_router(health.router)
    app.include_router(admin.router)
    app.include_router(users.router)
    app.include_router(platform.router)
    app.include_router(identities.router)
    app.include_router(organization_routes.router)

    @app.exception_handler(UnauthorizedError)
    async def unauthorized_handler(
        _request: Request, exc: UnauthorizedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"error": "unauthorized", "message": exc.message},
        )

    @app.exception_handler(ForbiddenError)
    async def forbidden_handler(
        _request: Request, exc: ForbiddenError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=403,
            content={"error": "forbidden", "message": exc.message},
        )

    @app.exception_handler(NotFoundError)
    async def not_found_handler(
        _request: Request, exc: NotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "message": exc.message},
        )

    @app.exception_handler(ConflictError)
    async def conflict_handler(
        _request: Request, exc: ConflictError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"error": "conflict", "message": exc.message},
        )

    @app.exception_handler(ValidationError)
    async def api_validation_handler(
        _request: Request, exc: ValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "message": "Invalid request"},
        )

    return app


app = create_app()
