import hashlib
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.core.security import UserRole
from app.models.case import PatientCase
from app.models.clinic import User
from app.models.document import DiagnosticDocument
from app.models.patient import Patient
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import PatientConsentRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.governance_repository import AuditLogRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.triage_repository import TriageRepository
from app.schemas.document import DiagnosticDocumentRead
from app.services.malware_scanner import DefaultMalwareScanner, MalwareScanner
from app.services.storage import (
    StorageService,
    build_tenant_storage_key,
    sanitize_filename,
)

_MAGIC_SIGNATURES: tuple[tuple[bytes, str, set[str]], ...] = (
    (b"%PDF-", "application/pdf", {".pdf"}),
    (b"\x89PNG\r\n\x1a\n", "image/png", {".png"}),
    (b"\xff\xd8\xff", "image/jpeg", {".jpg", ".jpeg"}),
)


def detect_verified_mime(raw_bytes: bytes, filename: str) -> str:
    """
    Verify diagnostic file type strictly via magic bytes and filename extension.
    Never trusts client-supplied Content-Type headers.
    """
    ext = Path(filename).suffix.lower()
    for signature, mime_type, valid_exts in _MAGIC_SIGNATURES:
        if raw_bytes.startswith(signature):
            if ext and ext not in valid_exts:
                raise HTTPException(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    detail="File extension does not match verified file signature",
                )
            return mime_type

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Unsupported diagnostic file signature (allowed: PDF, JPG, PNG only)",
    )


class DocumentService:
    """Tenant-isolated diagnostic report vault with consent, malware scan, and audit logs."""

    def __init__(
        self,
        doc_repo: DocumentRepository,
        patient_repo: PatientRepository,
        triage_repo: TriageRepository,
        storage: StorageService,
        consent_repo: PatientConsentRepository | None = None,
        audit_repo: AuditLogRepository | None = None,
        clinic_repo: ClinicRepository | None = None,
        scanner: MalwareScanner | None = None,
    ) -> None:
        self._doc_repo = doc_repo
        self._patient_repo = patient_repo
        self._triage_repo = triage_repo
        self._storage = storage
        db = doc_repo._db
        self._consent_repo = consent_repo or PatientConsentRepository(db)
        self._audit = audit_repo or AuditLogRepository(db)
        self._clinic_repo = clinic_repo or ClinicRepository(db)
        self._scanner = scanner or DefaultMalwareScanner()

    def _to_read(self, doc: DiagnosticDocument) -> DiagnosticDocumentRead:
        model = DiagnosticDocumentRead.model_validate(doc)
        if doc.uploaded_by_id is not None:
            uploader = self._clinic_repo.get_user_by_id(
                doc.clinic_id, doc.uploaded_by_id
            )
            if uploader is not None:
                model.uploaded_by_name = uploader.full_name
        return model

    def _ensure_patient_storage_consent(
        self, clinic_id: int, patient: Patient
    ) -> None:
        consents = self._consent_repo.list_for_patient(clinic_id, patient.id)
        has_active_storage = any(
            c.granted
            and c.revoked_at is None
            and c.consent_type in {"diagnostic_storage", "telemedicine", "treatment"}
            for c in consents
        )
        if not patient.consent_given and not has_active_storage:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Active patient consent is required for diagnostic document access",
            )

    def list_documents(
        self, current_user: User, *, patient_id: int | None = None
    ) -> list[DiagnosticDocumentRead]:
        if current_user.role == UserRole.PATIENT.value:
            patients = self._patient_repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
            allowed_ids = [p.id for p in patients]
            if patient_id is not None and patient_id not in allowed_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients may only list their own diagnostic documents",
                )
            docs = self._doc_repo.list_by_clinic(
                current_user.clinic_id,
                patient_id=patient_id,
                patient_ids=allowed_ids,
            )
            return [self._to_read(d) for d in docs]

        if patient_id is not None:
            patient = self._patient_repo.get_by_id(
                current_user.clinic_id, patient_id
            )
            if patient is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Patient not found in this clinic",
                )

        docs = self._doc_repo.list_by_clinic(
            current_user.clinic_id, patient_id=patient_id
        )
        return [self._to_read(d) for d in docs]

    def get_document_metadata(
        self, current_user: User, document_id: int
    ) -> DiagnosticDocumentRead:
        doc = self._get_authorized_doc(current_user, document_id)
        return self._to_read(doc)

    async def upload_document(
        self,
        *,
        current_user: User,
        patient_id: int,
        file: UploadFile,
        category: str,
        triage_case_id: int | None = None,
        patient_case_id: int | None = None,
        notes: str | None = None,
    ) -> DiagnosticDocumentRead:
        patient = self._patient_repo.get_by_id(
            current_user.clinic_id, patient_id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        if (
            current_user.role == UserRole.PATIENT.value
            and patient.portal_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients may only upload documents to their own record",
            )

        self._ensure_patient_storage_consent(current_user.clinic_id, patient)

        if triage_case_id is not None:
            case = self._triage_repo.get_by_id(
                current_user.clinic_id, triage_case_id
            )
            if case is None or case.patient_id != patient.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Triage case does not belong to this patient and clinic",
                )

        if patient_case_id is not None:
            pcase = self._doc_repo._db.get(PatientCase, patient_case_id)
            if (
                pcase is None
                or pcase.clinic_id != current_user.clinic_id
                or pcase.patient_id != patient.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Patient case does not belong to this patient and clinic",
                )

        raw_bytes = await file.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(raw_bytes) == 0 or len(raw_bytes) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size must be between 1 byte and {settings.MAX_UPLOAD_SIZE_MB} MB",
            )

        safe_filename = sanitize_filename(file.filename or "diagnostic.bin")
        verified_mime = detect_verified_mime(raw_bytes, safe_filename)

        scan_result = self._scanner.scan_bytes(raw_bytes, safe_filename)
        if not scan_result.clean:
            self._audit.record(
                clinic_id=current_user.clinic_id,
                actor_user_id=current_user.id,
                actor_role=current_user.role,
                action="document_upload_blocked_malware",
                resource_type="diagnostic_document",
                status="denied",
                metadata_json={
                    "scanner": scan_result.scanner_name,
                    "reason": scan_result.detail or "blocked",
                },
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"File rejected by security scanner: {scan_result.detail}",
            )

        checksum = hashlib.sha256(raw_bytes).hexdigest()
        storage_key = build_tenant_storage_key(
            current_user.clinic_id, patient.id, safe_filename
        )
        self._storage.save_bytes(storage_key, raw_bytes, verified_mime)

        doc = self._doc_repo.create(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            triage_case_id=triage_case_id,
            patient_case_id=patient_case_id,
            uploaded_by_id=current_user.id,
            filename=safe_filename,
            content_type=verified_mime,
            size_bytes=len(raw_bytes),
            category=category,
            storage_key=storage_key,
            sha256_checksum=checksum,
            scan_status="clean",
            scanner_name=scan_result.scanner_name,
            notes=notes,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="document_uploaded",
            resource_type="diagnostic_document",
            resource_id=doc.id,
            metadata_json={
                "category": category,
                "verified_mime": verified_mime,
                "size_bytes": len(raw_bytes),
                "scan_status": "clean",
            },
        )
        return self._to_read(doc)

    def _get_authorized_doc(
        self, current_user: User, document_id: int
    ) -> DiagnosticDocument:
        doc = self._doc_repo.get_by_id(current_user.clinic_id, document_id)
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Diagnostic document not found in this clinic",
            )
        patient = self._patient_repo.get_by_id(
            current_user.clinic_id, doc.patient_id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        if (
            current_user.role == UserRole.PATIENT.value
            and patient.portal_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to another patient's diagnostic document",
            )
        self._ensure_patient_storage_consent(current_user.clinic_id, patient)
        return doc

    def retrieve_document_bytes(
        self, current_user: User, document_id: int, *, mode: str = "download"
    ) -> tuple[DiagnosticDocument, bytes]:
        doc = self._get_authorized_doc(current_user, document_id)
        try:
            content = self._storage.read_bytes(doc.storage_key)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Diagnostic file payload missing from storage",
            ) from exc

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action=(
                "document_previewed"
                if mode == "preview"
                else "document_downloaded"
            ),
            resource_type="diagnostic_document",
            resource_id=doc.id,
        )
        return doc, content

    def download_document(
        self, current_user: User, document_id: int
    ) -> tuple[DiagnosticDocument, bytes]:
        return self.retrieve_document_bytes(
            current_user, document_id, mode="download"
        )
