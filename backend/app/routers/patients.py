from fastapi import APIRouter, Depends, Query, status

from app.core.security import UserRole
from app.deps import (
    get_patient_service,
    require_permission,
    require_roles,
)
from app.models.clinic import User
from app.schemas.governance import (
    MedicalHistoryCreate,
    MedicalHistoryRead,
    MedicalHistoryUpdate,
    PatientConsentCreate,
    PatientConsentRead,
)
from app.schemas.patient import (
    PaginatedPatientsResponse,
    PatientCreate,
    PatientRead,
    PatientSelfUpdate,
    PatientUpdate,
)
from app.services.patient_service import PatientService

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=list[PatientRead])
def list_patients(
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> list[PatientRead]:
    """List patients scoped to the authenticated user's clinic (and self if patient role)."""
    return [
        PatientRead.model_validate(p)
        for p in service.list_patients(current_user)
    ]


@router.get("/search", response_model=PaginatedPatientsResponse)
def search_patients(
    q: str | None = Query(default=None, max_length=120),
    sex: str | None = Query(default=None, max_length=24),
    blood_group: str | None = Query(default=None, max_length=12),
    consent_given: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> PaginatedPatientsResponse:
    """Search, filter, and paginate tenant-isolated patient records."""
    return service.search_patients(
        current_user,
        q=q,
        sex=sex,
        blood_group=blood_group,
        consent_given=consent_given,
        page=page,
        page_size=page_size,
    )


@router.get("/me", response_model=PatientRead)
def get_my_patient_profile(
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
    service: PatientService = Depends(get_patient_service),
) -> PatientRead:
    """Allow an authenticated PATIENT to view their own linked profile."""
    return PatientRead.model_validate(service.get_my_profile(current_user))


@router.patch("/me", response_model=PatientRead)
def update_my_patient_profile(
    payload: PatientSelfUpdate,
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
    service: PatientService = Depends(get_patient_service),
) -> PatientRead:
    """Allow an authenticated PATIENT to update only permitted personal contact info."""
    return PatientRead.model_validate(
        service.update_my_profile(current_user, payload)
    )


@router.post("", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreate,
    current_user: User = Depends(require_permission("patients:write")),
    service: PatientService = Depends(get_patient_service),
) -> PatientRead:
    """Register a new patient record in the caller's clinic (auto-generates unique MRN if omitted)."""
    return PatientRead.model_validate(
        service.create_patient(current_user, payload)
    )


@router.get("/{patient_id}", response_model=PatientRead)
def get_patient(
    patient_id: int,
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> PatientRead:
    """Retrieve a single tenant-isolated patient record."""
    return PatientRead.model_validate(
        service.get_patient(current_user, patient_id)
    )


@router.patch("/{patient_id}", response_model=PatientRead)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    current_user: User = Depends(require_permission("patients:write")),
    service: PatientService = Depends(get_patient_service),
) -> PatientRead:
    """Update full patient profile (clinic administrators and doctors)."""
    return PatientRead.model_validate(
        service.update_patient(current_user, patient_id, payload)
    )


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    patient_id: int,
    current_user: User = Depends(require_roles(UserRole.CLINIC_ADMIN)),
    service: PatientService = Depends(get_patient_service),
) -> None:
    """Delete a patient record within the caller's clinic (clinic_admin only)."""
    service.delete_patient(current_user, patient_id)


@router.get("/{patient_id}/consents", response_model=list[PatientConsentRead])
def list_patient_consents(
    patient_id: int,
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> list[PatientConsentRead]:
    """List consent records for a tenant-isolated patient."""
    return [
        PatientConsentRead.model_validate(c)
        for c in service.list_consents(current_user, patient_id)
    ]


@router.post(
    "/{patient_id}/consents",
    response_model=PatientConsentRead,
    status_code=status.HTTP_201_CREATED,
)
def record_patient_consent(
    patient_id: int,
    payload: PatientConsentCreate,
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> PatientConsentRead:
    """Record a granular consent grant (including cross_clinic_share consent)."""
    return PatientConsentRead.model_validate(
        service.record_consent(current_user, patient_id, payload)
    )


@router.post(
    "/{patient_id}/consents/{consent_id}/revoke",
    response_model=PatientConsentRead,
)
def revoke_patient_consent(
    patient_id: int,
    consent_id: int,
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> PatientConsentRead:
    """Revoke a patient consent record."""
    return PatientConsentRead.model_validate(
        service.revoke_consent(current_user, patient_id, consent_id)
    )


@router.get("/{patient_id}/histories", response_model=list[MedicalHistoryRead])
def list_medical_histories(
    patient_id: int,
    current_user: User = Depends(require_permission("patients:read")),
    service: PatientService = Depends(get_patient_service),
) -> list[MedicalHistoryRead]:
    """List structured medical histories for a tenant-isolated patient."""
    return [
        MedicalHistoryRead.model_validate(h)
        for h in service.list_medical_histories(current_user, patient_id)
    ]


@router.post(
    "/{patient_id}/histories",
    response_model=MedicalHistoryRead,
    status_code=status.HTTP_201_CREATED,
)
def add_medical_history(
    patient_id: int,
    payload: MedicalHistoryCreate,
    current_user: User = Depends(require_permission("histories:write")),
    service: PatientService = Depends(get_patient_service),
) -> MedicalHistoryRead:
    """Add a structured medical history item (allergy, medication, chronic condition)."""
    return MedicalHistoryRead.model_validate(
        service.add_medical_history(current_user, patient_id, payload)
    )


@router.patch(
    "/{patient_id}/histories/{history_id}",
    response_model=MedicalHistoryRead,
)
def update_medical_history(
    patient_id: int,
    history_id: int,
    payload: MedicalHistoryUpdate,
    current_user: User = Depends(require_permission("histories:write")),
    service: PatientService = Depends(get_patient_service),
) -> MedicalHistoryRead:
    """Update a structured medical history item."""
    return MedicalHistoryRead.model_validate(
        service.update_medical_history(
            current_user, patient_id, history_id, payload
        )
    )


@router.delete(
    "/{patient_id}/histories/{history_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_medical_history(
    patient_id: int,
    history_id: int,
    current_user: User = Depends(require_permission("histories:write")),
    service: PatientService = Depends(get_patient_service),
) -> None:
    """Delete a structured medical history item."""
    service.delete_medical_history(current_user, patient_id, history_id)
