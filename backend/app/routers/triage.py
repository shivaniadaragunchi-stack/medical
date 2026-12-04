from fastapi import APIRouter, Depends, status

from app.deps import get_triage_service, require_permission
from app.models.clinic import User
from app.schemas.triage import TriageCaseCreate, TriageCaseRead, TriageCaseUpdate
from app.services.triage_service import TriageService

router = APIRouter(prefix="/triage", tags=["triage"])


@router.get("", response_model=list[TriageCaseRead])
def list_triage_cases(
    current_user: User = Depends(require_permission("triage:read")),
    service: TriageService = Depends(get_triage_service),
) -> list[TriageCaseRead]:
    """List clinical decision-support triage cases ordered by priority score."""
    return [
        TriageCaseRead.model_validate(c)
        for c in service.list_cases(current_user)
    ]


@router.post("", response_model=TriageCaseRead, status_code=status.HTTP_201_CREATED)
def submit_triage_case(
    payload: TriageCaseCreate,
    current_user: User = Depends(require_permission("triage:write")),
    service: TriageService = Depends(get_triage_service),
) -> TriageCaseRead:
    """Score intake vitals/symptoms for triage acuity and specialist routing (non-diagnostic)."""
    return TriageCaseRead.model_validate(
        service.create_case(current_user, payload)
    )


@router.get("/{case_id}", response_model=TriageCaseRead)
def get_triage_case(
    case_id: int,
    current_user: User = Depends(require_permission("triage:read")),
    service: TriageService = Depends(get_triage_service),
) -> TriageCaseRead:
    """Get a single triage case."""
    return TriageCaseRead.model_validate(service.get_case(current_user, case_id))


@router.patch("/{case_id}", response_model=TriageCaseRead)
def update_triage_case(
    case_id: int,
    payload: TriageCaseUpdate,
    current_user: User = Depends(require_permission("triage:assign")),
    service: TriageService = Depends(get_triage_service),
) -> TriageCaseRead:
    """Update specialist assignment or triage queue status."""
    return TriageCaseRead.model_validate(
        service.update_case(current_user, case_id, payload)
    )
