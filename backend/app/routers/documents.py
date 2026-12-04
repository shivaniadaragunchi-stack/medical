from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.deps import get_document_service, require_permission
from app.models.clinic import User
from app.schemas.document import DiagnosticDocumentRead
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DiagnosticDocumentRead])
def list_documents(
    patient_id: int | None = Query(default=None),
    current_user: User = Depends(require_permission("documents:read")),
    service: DocumentService = Depends(get_document_service),
) -> list[DiagnosticDocumentRead]:
    """List diagnostic document metadata scoped to the user's clinic."""
    return service.list_documents(current_user, patient_id=patient_id)


@router.get("/{document_id}", response_model=DiagnosticDocumentRead)
def get_document_metadata(
    document_id: int,
    current_user: User = Depends(require_permission("documents:read")),
    service: DocumentService = Depends(get_document_service),
) -> DiagnosticDocumentRead:
    """Retrieve metadata for a single diagnostic document."""
    return service.get_document_metadata(current_user, document_id)


@router.post(
    "/upload",
    response_model=DiagnosticDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    patient_id: int = Form(...),
    category: str = Form(default="other"),
    triage_case_id: int | None = Form(default=None),
    patient_case_id: int | None = Form(default=None),
    notes: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("documents:write")),
    service: DocumentService = Depends(get_document_service),
) -> DiagnosticDocumentRead:
    """Upload a verified PDF/JPG/PNG diagnostic report into private tenant storage."""
    return await service.upload_document(
        current_user=current_user,
        patient_id=patient_id,
        file=file,
        category=category,
        triage_case_id=triage_case_id,
        patient_case_id=patient_case_id,
        notes=notes,
    )


@router.get("/{document_id}/preview")
def preview_document(
    document_id: int,
    current_user: User = Depends(require_permission("documents:read")),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    """Serve an authenticated inline preview stream after consent, role, and tenant checks."""
    doc, content = service.retrieve_document_bytes(
        current_user, document_id, mode="preview"
    )
    return Response(
        content=content,
        media_type=doc.content_type,
        headers={
            "Content-Disposition": f'inline; filename="{doc.filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "X-Content-SHA256": doc.sha256_checksum,
        },
    )


@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    current_user: User = Depends(require_permission("documents:read")),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    """Securely download a diagnostic document after verifying consent, tenant, and role access."""
    doc, content = service.retrieve_document_bytes(
        current_user, document_id, mode="download"
    )
    return Response(
        content=content,
        media_type=doc.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{doc.filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "X-Content-SHA256": doc.sha256_checksum,
        },
    )
