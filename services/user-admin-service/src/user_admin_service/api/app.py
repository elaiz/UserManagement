from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from user_admin_service.adapters.memory import build_memory_ports
from user_admin_service.api.auth import ForbiddenError, UnauthorizedError
from user_admin_service.api.errors import NotFoundError
from user_admin_service.api.routers import admin, health, users
from user_admin_service.domain import Organization

# Matches DevAuth demo org_id so invite works with local tokens.
_DEFAULT_ORG = Organization(id="org_local", name="Local Dev Org")


def create_app(
    seed_organizations: list[Organization] | None = None,
) -> FastAPI:
    app = FastAPI(title="UserManagement Admin API")

    directory, invitation, organizations, _store = build_memory_ports(
        seed_organizations=(
            [_DEFAULT_ORG] if seed_organizations is None else seed_organizations
        )
    )
    app.state.directory = directory
    app.state.invitation = invitation
    app.state.organizations = organizations

    app.include_router(health.router)
    app.include_router(admin.router)
    app.include_router(users.router)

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

    return app


app = create_app()
