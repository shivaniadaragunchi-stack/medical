from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.clinic import User
from app.models.document import DiagnosticDocument
from app.models.governance import CrossClinicShare
from app.models.patient import Patient
from app.models.triage import TriageCase
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import PatientConsentRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.governance_repository import (
    AuditLogRepository,
    CrossClinicShareRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.repositories.triage_repository import TriageRepository
from app.schemas.governance import CrossClinicShareCreate, CrossClinicShareDecision
from app.services.storage import StorageService


class CrossClinicShareService:
    """Explicit, consent-backed, and audited cross-clinic sharing workflow."""

    def __init__(
        self,
        share_repo: CrossClinicShareRepository,
        patient_repo: PatientRepository,
        consent_repo: PatientConsentRepository,
        clinic_repo: ClinicRepository,
        triage_repo: TriageRepository,
        doc_repo: DocumentRepository,
        storage: StorageService,
        audit_repo: AuditLogRepository,
    ) -> None:
        self._share_repo = share_repo
        self._patient_repo = patient_repo
        self._consent_repo = consent_repo
        self._clinic_repo = clinic_repo
        self._triage_repo = triage_repo
        self._doc_repo = doc_repo
        self._storage = storage
        self._audit = audit_repo

    def list_shares(self, current_user: User) -> list[CrossClinicShare]:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinical staff can view cross-clinic share requests",
            )
        return self._share_repo.list_for_clinic(current_user.clinic_id)

    def request_share(
        self, current_user: User, payload: CrossClinicShareCreate
    ) -> CrossClinicShare:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot initiate cross-clinic provider share requests",
            )
        if payload.source_clinic_id == current_user.clinic_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source clinic must be different from the requesting clinic",
            )

        source_clinic = self._clinic_repo.get_clinic_by_id(payload.source_clinic_id)
        if source_clinic is None or not source_clinic.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Source clinic not found",
            )

        # Verify patient exists in source clinic without exposing details yet
        patient = self._patient_repo.get_by_id(
            payload.source_clinic_id, payload.patient_id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in source clinic",
            )

        share = self._share_repo.create(
            source_clinic_id=payload.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            patient_case_id=payload.patient_case_id,
            scope=payload.scope,
            status="pending",
            reason=payload.reason,
            requested_by_id=current_user.id,
            expires_at=payload.expires_at,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cross_clinic_share_requested",
            resource_type="cross_clinic_share",
            resource_id=share.id,
            source_clinic_id=payload.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            metadata_json={"scope": payload.scope},
        )
        return share

    def decide_share(
        self,
        current_user: User,
        share_id: int,
        payload: CrossClinicShareDecision,
    ) -> CrossClinicShare:
        if current_user.role != UserRole.CLINIC_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the source clinic administrator can approve or reject shares",
            )
        share = self._share_repo.get_by_id(share_id)
        if share is None or share.source_clinic_id != current_user.clinic_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Share request not found for this source clinic",
            )
        if share.status != "pending":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only pending share requests can be decided",
            )

        if not payload.approve:
            updated = self._share_repo.update(
                share,
                {"status": "rejected", "approved_by_id": current_user.id},
            )
            self._audit.record(
                clinic_id=current_user.clinic_id,
                actor_user_id=current_user.id,
                actor_role=current_user.role,
                action="cross_clinic_share_rejected",
                resource_type="cross_clinic_share",
                resource_id=share.id,
                source_clinic_id=share.source_clinic_id,
                target_clinic_id=share.target_clinic_id,
            )
            return updated

        consent = self._consent_repo.get_active_cross_clinic_consent(
            clinic_id=share.source_clinic_id,
            patient_id=share.patient_id,
            target_clinic_id=share.target_clinic_id,
        )
        if consent is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Active patient cross_clinic_share consent is required before approval",
            )

        updates: dict[str, object] = {
            "status": "approved",
            "approved_by_id": current_user.id,
            "consent_id": consent.id,
        }
        if payload.expires_at is not None:
            updates["expires_at"] = payload.expires_at

        updated = self._share_repo.update(share, updates)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cross_clinic_share_approved",
            resource_type="cross_clinic_share",
            resource_id=share.id,
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=share.target_clinic_id,
            metadata_json={"consent_id": consent.id, "scope": share.scope},
        )
        return updated

    def revoke_share(
        self, current_user: User, share_id: int
    ) -> CrossClinicShare:
        if current_user.role != UserRole.CLINIC_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the source clinic administrator can revoke shares",
            )
        share = self._share_repo.get_by_id(share_id)
        if share is None or share.source_clinic_id != current_user.clinic_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Share grant not found for this source clinic",
            )
        updated = self._share_repo.update(
            share,
            {"status": "revoked", "revoked_at": datetime.now(timezone.utc)},
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cross_clinic_share_revoked",
            resource_type="cross_clinic_share",
            resource_id=share.id,
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=share.target_clinic_id,
        )
        return updated

    def get_shared_records(
        self, current_user: User, share_id: int
    ) -> dict[str, object]:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot query cross-clinic provider shares",
            )
        share = self._share_repo.get_by_id(share_id)
        if share is None or share.target_clinic_id != current_user.clinic_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Authorized share not found for this clinic",
            )

        active = self._share_repo.get_active_share(
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            patient_id=share.patient_id,
        )
        if active is None:
            self._audit.record(
                clinic_id=current_user.clinic_id,
                actor_user_id=current_user.id,
                actor_role=current_user.role,
                action="cross_clinic_read_denied",
                resource_type="cross_clinic_share",
                resource_id=share.id,
                source_clinic_id=share.source_clinic_id,
                target_clinic_id=share.target_clinic_id,
                status="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-clinic share is not active, expired, or revoked",
            )

        consent = self._consent_repo.get_active_cross_clinic_consent(
            clinic_id=share.source_clinic_id,
            patient_id=share.patient_id,
            target_clinic_id=current_user.clinic_id,
        )
        if consent is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patient cross-clinic consent is no longer active",
            )

        patient: Patient | None = self._patient_repo.get_by_id(
            share.source_clinic_id, share.patient_id
        )
        triage_cases: list[TriageCase] = self._triage_repo.list_by_clinic(
            share.source_clinic_id, patient_ids=[share.patient_id]
        )
        documents: list[DiagnosticDocument] = []
        if share.scope in {"read_documents", "full_consult"}:
            documents = self._doc_repo.list_by_clinic(
                share.source_clinic_id, patient_id=share.patient_id
            )

        # Audit on both source (owner) and target (accessor) clinics
        self._audit.record(
            clinic_id=share.source_clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cross_clinic_record_accessed",
            resource_type="patient",
            resource_id=share.patient_id,
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            metadata_json={"share_id": share.id, "scope": share.scope},
        )
        return {
            "share_id": share.id,
            "source_clinic_id": share.source_clinic_id,
            "scope": share.scope,
            "patient": patient,
            "triage_cases": triage_cases,
            "documents": documents,
        }

    def download_shared_document(
        self, current_user: User, share_id: int, document_id: int
    ) -> tuple[DiagnosticDocument, bytes]:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot query cross-clinic provider shares",
            )
        share = self._share_repo.get_by_id(share_id)
        if share is None or share.target_clinic_id != current_user.clinic_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Authorized share not found for this clinic",
            )
        active = self._share_repo.get_active_share(
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            patient_id=share.patient_id,
            required_scope="read_documents",
        )
        if active is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-clinic share does not permit document downloads or is inactive",
            )
        doc = self._doc_repo.get_by_id(share.source_clinic_id, document_id)
        if doc is None or doc.patient_id != share.patient_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared diagnostic document not found",
            )
        content = self._storage.read_bytes(doc.storage_key)
        self._audit.record(
            clinic_id=share.source_clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cross_clinic_document_downloaded",
            resource_type="diagnostic_document",
            resource_id=doc.id,
            source_clinic_id=share.source_clinic_id,
            target_clinic_id=current_user.clinic_id,
            metadata_json={"share_id": share.id},
        )
        return doc, content
