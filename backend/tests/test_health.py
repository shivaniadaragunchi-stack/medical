from fastapi.testclient import TestClient

from app.deps import get_health_service
from app.main import app
from app.schemas.health import HealthResponse, ServiceHealth


class _HealthyStubService:
    def check(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            app="Test Telemed Platform",
            environment="test",
            services={
                "database": ServiceHealth(status="ok"),
                "storage": ServiceHealth(status="ok", detail="local"),
                "redis": ServiceHealth(status="ok"),
            },
        )


def test_root(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "API is running" in response.json()["message"]


def test_health_endpoint(client: TestClient) -> None:
    app.dependency_overrides[get_health_service] = lambda: _HealthyStubService()
    try:
        for path in ("/health", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 200
            body = response.json()
            assert body["status"] == "ok"
            assert body["services"]["database"]["status"] == "ok"
            assert body["services"]["storage"]["status"] == "ok"
            assert body["services"]["redis"]["status"] == "ok"
    finally:
        app.dependency_overrides.pop(get_health_service, None)
