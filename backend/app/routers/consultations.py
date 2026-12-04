from fastapi import APIRouter, Depends, status

from app.deps import get_consultation_service, require_permission
from app.models.clinic import User
from app.schemas.consultation import (
    ConsultationCreate,
    ConsultationMessageCreate,
    ConsultationMessageRead,
    ConsultationRead,
    ConsultationStatusUpdate,
)
from app.services.consultation_service import ConsultationService

router = APIRouter(prefix="/consultations", tags=["consultations"])


@router.get("", response_model=list[ConsultationRead])
def list_consultations(
    current_user: User = Depends(require_permission("consultations:read")),
    service: ConsultationService = Depends(get_consultation_service),
) -> list[ConsultationRead]:
    """List asynchronous specialist consultations for the caller's clinic."""
    return service.list_consultations(current_user)


@router.post("", response_model=ConsultationRead, status_code=status.HTTP_201_CREATED)
def create_consultation(
    payload: ConsultationCreate,
    current_user: User = Depends(require_permission("consultations:write")),
    service: ConsultationService = Depends(get_consultation_service),
) -> ConsultationRead:
    """Initiate a new asynchronous consultation thread."""
    return service.create_consultation(current_user, payload)


@router.get("/{consultation_id}", response_model=ConsultationRead)
def get_consultation(
    consultation_id: int,
    current_user: User = Depends(require_permission("consultations:read")),
    service: ConsultationService = Depends(get_consultation_service),
) -> ConsultationRead:
    """Retrieve a single asynchronous consultation with authorized messages."""
    return service.get_consultation(current_user, consultation_id)


@router.post(
    "/{consultation_id}/messages",
    response_model=ConsultationMessageRead,
    status_code=status.HTTP_201_CREATED,
)
def post_consultation_message(
    consultation_id: int,
    payload: ConsultationMessageCreate,
    current_user: User = Depends(require_permission("consultations:write")),
    service: ConsultationService = Depends(get_consultation_service),
) -> ConsultationMessageRead:
    """Append a message or internal clinician note to an asynchronous consultation."""
    msg = service.add_message(current_user, consultation_id, payload)
    return ConsultationMessageRead.model_validate(msg)


@router.patch("/{consultation_id}/status", response_model=ConsultationRead)
def update_consultation_status(
    consultation_id: int,
    payload: ConsultationStatusUpdate,
    current_user: User = Depends(require_permission("triage:assign")),
    service: ConsultationService = Depends(get_consultation_service),
) -> ConsultationRead:
    """Update consultation workflow status."""
    return service.update_status(current_user, consultation_id, payload)
