from fastapi import APIRouter, Depends, Query, status

from app.deps import get_vital_service, require_permission
from app.models.clinic import User
from app.schemas.vitals import VitalSignCreate, VitalSignRead, VitalTrendsResponse
from app.services.vital_service import VitalSignService

router = APIRouter(prefix="/vitals", tags=["vital-signs"])


@router.get("", response_model=list[VitalSignRead])
def list_vital_signs(
    patient_id: int | None = Query(default=None),
    patient_case_id: int | None = Query(default=None),
    source: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_permission("triage:read")),
    service: VitalSignService = Depends(get_vital_service),
) -> list[VitalSignRead]:
    """List preserved historical vital sign readings scoped strictly to the clinic."""
    return [
        VitalSignRead.model_validate(v)
        for v in service.list_vitals(
            current_user,
            patient_id=patient_id,
            patient_case_id=patient_case_id,
            source=source,
            limit=limit,
        )
    ]


@router.post("", response_model=VitalSignRead, status_code=status.HTTP_201_CREATED)
def submit_vital_sign(
    payload: VitalSignCreate,
    current_user: User = Depends(require_permission("triage:write")),
    service: VitalSignService = Depends(get_vital_service),
) -> VitalSignRead:
    """Record a new immutable vital sign measurement with unit validation and warning flags."""
    return VitalSignRead.model_validate(
        service.record_vital_sign(current_user, payload)
    )


@router.get("/patient/{patient_id}/trends", response_model=VitalTrendsResponse)
def get_patient_vital_trends(
    patient_id: int,
    current_user: User = Depends(require_permission("triage:read")),
    service: VitalSignService = Depends(get_vital_service),
) -> VitalTrendsResponse:
    """Return chronological vital sign readings and summary counts for trend visualization."""
    return service.get_patient_trends(current_user, patient_id)
