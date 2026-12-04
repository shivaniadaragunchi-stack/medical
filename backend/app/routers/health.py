from fastapi import APIRouter, Depends

from app.deps import get_health_service
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    health_service: HealthService = Depends(get_health_service),
) -> HealthResponse:
    """Report application and backing-service health."""
    return health_service.check()
