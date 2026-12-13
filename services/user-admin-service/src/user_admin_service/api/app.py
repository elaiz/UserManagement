from fastapi import FastAPI

from user_admin_service.api.routers import health


def create_app() -> FastAPI:
    app = FastAPI(title="UserManagement Admin API")
    app.include_router(health.router)
    return app


app = create_app()
