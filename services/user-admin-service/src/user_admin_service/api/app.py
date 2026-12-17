from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from user_admin_service.api.auth import UnauthorizedError
from user_admin_service.api.routers import admin, health


def create_app() -> FastAPI:
    app = FastAPI(title="UserManagement Admin API")
    app.include_router(health.router)
    app.include_router(admin.router)

    @app.exception_handler(UnauthorizedError)
    async def unauthorized_handler(
        _request: Request, exc: UnauthorizedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"error": "unauthorized", "message": exc.message},
        )

    return app


app = create_app()
