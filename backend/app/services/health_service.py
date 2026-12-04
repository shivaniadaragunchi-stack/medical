from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.schemas.health import HealthResponse, ServiceHealth
from app.services.storage import get_minio_client


class HealthService:
    """Checks connectivity to PostgreSQL and optional Redis/MinIO services."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def check(self) -> HealthResponse:
        services: dict[str, ServiceHealth] = {
            "database": self._check_database(),
            "storage": self._check_storage(),
            "redis": self._check_redis(),
        }
        overall = (
            "ok" if services["database"].status == "ok" else "degraded"
        )
        return HealthResponse(
            status=overall,
            app=settings.APP_NAME,
            environment=settings.APP_ENV,
            services=services,
        )

    def _check_database(self) -> ServiceHealth:
        try:
            self._db.execute(text("SELECT 1"))
            return ServiceHealth(status="ok")
        except Exception as exc:  # pragma: no cover - integration path
            return ServiceHealth(status="error", detail=str(exc))

    def _check_storage(self) -> ServiceHealth:
        if settings.STORAGE_BACKEND.lower() != "minio":
            return ServiceHealth(status="ok", detail="local")
        try:
            client = get_minio_client()
            client.list_buckets()
            return ServiceHealth(status="ok", detail="minio")
        except Exception as exc:  # pragma: no cover - integration path
            return ServiceHealth(status="error", detail=str(exc))

    def _check_redis(self) -> ServiceHealth:
        try:
            import redis

            client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
            client.ping()
            return ServiceHealth(status="ok")
        except Exception as exc:  # pragma: no cover - integration path
            return ServiceHealth(status="degraded", detail=str(exc))
