from fastapi import APIRouter, Depends, Response, status

from app.core.security import UserRole
from app.deps import get_share_service, require_permission, require_roles
from app.models.clinic import User
from app.schemas.document import DiagnosticDocumentRead
from app.schemas.governance import (
    CrossClinicShareCreate,
    CrossClinicShareDecision,
    CrossClinicShareRead,
)
from app.schemas.patient import PatientRead
from app.schemas.triage import TriageCaseRead
from app.services.share_service import CrossClinicShareService

router = APIRouter(prefix="/shares", tags=["cross-clinic-shares"])


@router.get("", response_model=list[CrossClinicShareRead])
def list_shares(
    current_user: User = Depends(
        require_roles(
            UserRole.CLINIC_ADMIN,
            UserRole.TRIAGE_NURSE,
            UserRole.SPECIALIST,
        )
    ),
    service: CrossClinicShareService = Depends(get_share_service),
) -> list[CrossClinicShareRead]:
    """List incoming and outgoing cross-clinic share records for this clinic."""
    return [
        CrossClinicShareRead.model_validate(s)
        for s in service.list_shares(current_user)
    ]


@router.post(
    "",
    response_model=CrossClinicShareRead,
    status_code=status.HTTP_201_CREATED,
)
def request_cross_clinic_share(
    payload: CrossClinicShareCreate,
    current_user: User = Depends(require_permission("shares:request")),
    service: CrossClinicShareService = Depends(get_share_service),
) -> CrossClinicShareRead:
    """Request authorized cross-clinic access to a patient record."""
    return CrossClinicShareRead.model_validate(
        service.request_share(current_user, payload)
    )


@router.post("/{share_id}/decision", response_model=CrossClinicShareRead)
def decide_cross_clinic_share(
    share_id: int,
    payload: CrossClinicShareDecision,
    current_user: User = Depends(require_permission("shares:approve")),
    service: CrossClinicShareService = Depends(get_share_service),
) -> CrossClinicShareRead:
    """Approve or reject an outgoing share request (requires active patient consent)."""
    return CrossClinicShareRead.model_validate(
        service.decide_share(current_user, share_id, payload)
    )


@router.post("/{share_id}/revoke", response_model=CrossClinicShareRead)
def revoke_cross_clinic_share(
    share_id: int,
    current_user: User = Depends(require_permission("shares:approve")),
    service: CrossClinicShareService = Depends(get_share_service),
) -> CrossClinicShareRead:
    """Immediately revoke an active cross-clinic share grant."""
    return CrossClinicShareRead.model_validate(
        service.revoke_share(current_user, share_id)
    )


@router.get("/{share_id}/records")
def get_shared_patient_records(
    share_id: int,
    current_user: User = Depends(
        require_roles(
            UserRole.CLINIC_ADMIN,
            UserRole.TRIAGE_NURSE,
            UserRole.SPECIALIST,
        )
    ),
    service: CrossClinicShareService = Depends(get_share_service),
) -> dict[str, object]:
    """Read authorized, consent-backed shared patient records with audit logging."""
    bundle = service.get_shared_records(current_user, share_id)
    return {
        "share_id": bundle["share_id"],
        "source_clinic_id": bundle["source_clinic_id"],
        "scope": bundle["scope"],
        "patient": (
            PatientRead.model_validate(bundle["patient"])
            if bundle["patient"] is not None
            else None
        ),
        "triage_cases": [
            TriageCaseRead.model_validate(c)
            for c in bundle["triage_cases"]  # type: ignore[union-attr]
        ],
        "documents": [
            DiagnosticDocumentRead.model_validate(d)
            for d in bundle["documents"]  # type: ignore[union-attr]
        ],
    }


@router.get("/{share_id}/documents/{document_id}/download")
def download_shared_document(
    share_id: int,
    document_id: int,
    current_user: User = Depends(
        require_roles(
            UserRole.CLINIC_ADMIN,
            UserRole.TRIAGE_NURSE,
            UserRole.SPECIALIST,
        )
    ),
    service: CrossClinicShareService = Depends(get_share_service),
) -> Response:
    """Download a diagnostic document authorized by an active cross-clinic share."""
    doc, content = service.download_shared_document(
        current_user, share_id, document_id
    )
    return Response(
        content=content,
        media_type=doc.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{doc.filename}"',
            "X-Content-SHA256": doc.sha256_checksum,
        },
    )
