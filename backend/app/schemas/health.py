from pydantic import BaseModel


class ServiceHealth(BaseModel):
    status: str
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    services: dict[str, ServiceHealth]
