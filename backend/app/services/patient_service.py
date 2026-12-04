import math

from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.clinic import User
from app.models.patient import Patient, PatientConsent, PatientMedicalHistory
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import (
    MedicalHistoryRepository,
    PatientConsentRepository,
)
from app.repositories.governance_repository import AuditLogRepository
from app.repositories.patient_repository import PatientRepository
from app.schemas.governance import (
    MedicalHistoryCreate,
    MedicalHistoryUpdate,
    PatientConsentCreate,
)
from app.schemas.patient import (
    PaginatedPatientsResponse,
    PatientCreate,
    PatientRead,
    PatientSelfUpdate,
    PatientUpdate,
)


class PatientService:
    """Tenant-isolated patient, consent, and medical history management."""

    def __init__(
        self,
        repository: PatientRepository,
        consent_repo: PatientConsentRepository | None = None,
        history_repo: MedicalHistoryRepository | None = None,
        audit_repo: AuditLogRepository | None = None,
        clinic_repo: ClinicRepository | None = None,
    ) -> None:
        self._repo = repository
        db = repository._db
        self._consent_repo = consent_repo or PatientConsentRepository(db)
        self._history_repo = history_repo or MedicalHistoryRepository(db)
        self._audit = audit_repo or AuditLogRepository(db)
        self._clinic_repo = clinic_repo or ClinicRepository(db)

    def list_patients(self, current_user: User) -> list[Patient]:
        if current_user.role == UserRole.PATIENT.value:
            return self._repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
        return self._repo.list_by_clinic(current_user.clinic_id)

    def search_patients(
        self,
        current_user: User,
        *,
        q: str | None = None,
        sex: str | None = None,
        blood_group: str | None = None,
        consent_given: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedPatientsResponse:
        portal_uid = (
            current_user.id
            if current_user.role == UserRole.PATIENT.value
            else None
        )
        items, total = self._repo.search_paginated(
            current_user.clinic_id,
            q=q,
            sex=sex,
            blood_group=blood_group,
            consent_given=consent_given,
            portal_user_id=portal_uid,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedPatientsResponse(
            items=[PatientRead.model_validate(p) for p in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_my_profile(self, current_user: User) -> Patient:
        patient = self._repo.get_by_portal_user(
            current_user.clinic_id, current_user.id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No linked patient profile found for this account",
            )
        return patient

    def update_my_profile(
        self, current_user: User, payload: PatientSelfUpdate
    ) -> Patient:
        if current_user.role != UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Self-service endpoint is restricted to PATIENT accounts",
            )
        patient = self.get_my_profile(current_user)
        updates = payload.model_dump(exclude_unset=True)
        updated = self._repo.update(patient, updates)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="patient_self_updated",
            resource_type="patient",
            resource_id=updated.id,
        )
        return updated

    def get_patient(self, current_user: User, patient_id: int) -> Patient:
        patient = self._repo.get_by_id(current_user.clinic_id, patient_id)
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
                detail="Patients may only access their own record",
            )
        return patient

    def create_patient(
        self, current_user: User, payload: PatientCreate
    ) -> Patient:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinic staff can register patient records",
            )
        mrn = payload.mrn.strip() if payload.mrn else None
        if mrn:
            existing = self._repo.get_by_mrn(current_user.clinic_id, mrn)
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Patient MRN already exists in this clinic",
                )
        else:
            clinic = self._clinic_repo.get_clinic_by_id(current_user.clinic_id)
            slug = clinic.slug if clinic is not None else f"c{current_user.clinic_id}"
            mrn = self._repo.generate_unique_mrn(current_user.clinic_id, slug)

        patient = self._repo.create(
            clinic_id=current_user.clinic_id,
            mrn=mrn,
            full_name=payload.full_name,
            date_of_birth=payload.date_of_birth,
            sex=payload.sex,
            phone=payload.phone,
            email=payload.email,
            address=payload.address,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
            emergency_contact_relation=payload.emergency_contact_relation,
            blood_group=payload.blood_group,
            allergies=payload.allergies,
            existing_conditions=payload.existing_conditions,
            current_medications=payload.current_medications,
            consent_given=payload.consent_given,
            portal_user_id=payload.portal_user_id,
            created_by_id=current_user.id,
        )
        if payload.consent_given:
            self._consent_repo.create(
                clinic_id=current_user.clinic_id,
                patient_id=patient.id,
                consent_type="telemedicine",
                granted=True,
                scope="clinic_care",
                recorded_by_id=current_user.id,
            )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="patient_created",
            resource_type="patient",
            resource_id=patient.id,
        )
        return patient

    def update_patient(
        self, current_user: User, patient_id: int, payload: PatientUpdate
    ) -> Patient:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients must use /patients/me for permitted contact updates",
            )
        patient = self.get_patient(current_user, patient_id)
        updates = payload.model_dump(exclude_unset=True)
        updated = self._repo.update(patient, updates)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="patient_updated",
            resource_type="patient",
            resource_id=updated.id,
        )
        return updated

    def delete_patient(self, current_user: User, patient_id: int) -> None:
        if current_user.role != UserRole.CLINIC_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinic administrators can delete patient records",
            )
        deleted = self._repo.delete_for_tenant(current_user.clinic_id, patient_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="patient_deleted",
            resource_type="patient",
            resource_id=patient_id,
        )

    def list_consents(
        self, current_user: User, patient_id: int
    ) -> list[PatientConsent]:
        patient = self.get_patient(current_user, patient_id)
        return self._consent_repo.list_for_patient(
            current_user.clinic_id, patient.id
        )

    def record_consent(
        self, current_user: User, patient_id: int, payload: PatientConsentCreate
    ) -> PatientConsent:
        patient = self.get_patient(current_user, patient_id)
        consent = self._consent_repo.create(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            consent_type=payload.consent_type,
            granted=payload.granted,
            granted_to_clinic_id=payload.granted_to_clinic_id,
            scope=payload.scope,
            expires_at=payload.expires_at,
            recorded_by_id=current_user.id,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="consent_recorded",
            resource_type="patient_consent",
            resource_id=consent.id,
            target_clinic_id=payload.granted_to_clinic_id,
            metadata_json={
                "consent_type": payload.consent_type,
                "granted": payload.granted,
            },
        )
        return consent

    def revoke_consent(
        self, current_user: User, patient_id: int, consent_id: int
    ) -> PatientConsent:
        patient = self.get_patient(current_user, patient_id)
        consent = self._consent_repo.get_by_id(current_user.clinic_id, consent_id)
        if consent is None or consent.patient_id != patient.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Consent record not found for this patient",
            )
        revoked = self._consent_repo.revoke(consent)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="consent_revoked",
            resource_type="patient_consent",
            resource_id=revoked.id,
        )
        return revoked

    def list_medical_histories(
        self, current_user: User, patient_id: int
    ) -> list[PatientMedicalHistory]:
        patient = self.get_patient(current_user, patient_id)
        return self._history_repo.list_for_patient(
            current_user.clinic_id, patient.id
        )

    def add_medical_history(
        self, current_user: User, patient_id: int, payload: MedicalHistoryCreate
    ) -> PatientMedicalHistory:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinical staff can record medical history entries",
            )
        patient = self.get_patient(current_user, patient_id)
        entry = self._history_repo.create(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            recorded_by_id=current_user.id,
            category=payload.category,
            summary=payload.summary,
            details=payload.details,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="medical_history_recorded",
            resource_type="patient_medical_history",
            resource_id=entry.id,
        )
        return entry

    def update_medical_history(
        self,
        current_user: User,
        patient_id: int,
        history_id: int,
        payload: MedicalHistoryUpdate,
    ) -> PatientMedicalHistory:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinical staff can modify medical history entries",
            )
        patient = self.get_patient(current_user, patient_id)
        entry = self._history_repo.get_by_id(current_user.clinic_id, history_id)
        if entry is None or entry.patient_id != patient.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medical history entry not found for this patient",
            )
        updated = self._history_repo.update(
            entry, payload.model_dump(exclude_unset=True)
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="medical_history_updated",
            resource_type="patient_medical_history",
            resource_id=updated.id,
        )
        return updated

    def delete_medical_history(
        self, current_user: User, patient_id: int, history_id: int
    ) -> None:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to remove medical history entries",
            )
        patient = self.get_patient(current_user, patient_id)
        entry = self._history_repo.get_by_id(current_user.clinic_id, history_id)
        if entry is None or entry.patient_id != patient.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medical history entry not found for this patient",
            )
        self._history_repo.delete(entry)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="medical_history_deleted",
            resource_type="patient_medical_history",
            resource_id=history_id,
        )
