from fastapi.testclient import TestClient

from user_admin_service.api.app import create_app


def test_health() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/v1/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
