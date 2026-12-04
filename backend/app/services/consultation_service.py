from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.clinic import User
from app.models.consultation import Consultation, ConsultationMessage
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.consultation_repository import ConsultationRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.triage_repository import TriageRepository
from app.schemas.consultation import (
    ConsultationCreate,
    ConsultationMessageCreate,
    ConsultationRead,
    ConsultationStatusUpdate,
)


class ConsultationService:
    """Tenant-isolated asynchronous specialist consultation workflow."""

    def __init__(
        self,
        consult_repo: ConsultationRepository,
        patient_repo: PatientRepository,
        triage_repo: TriageRepository,
        clinic_repo: ClinicRepository,
    ) -> None:
        self._consult_repo = consult_repo
        self._patient_repo = patient_repo
        self._triage_repo = triage_repo
        self._clinic_repo = clinic_repo

    def list_consultations(self, current_user: User) -> list[ConsultationRead]:
        if current_user.role == UserRole.PATIENT.value:
            patients = self._patient_repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
            rows = self._consult_repo.list_by_clinic(
                current_user.clinic_id, patient_ids=[p.id for p in patients]
            )
            return [self._serialize_for_user(c, current_user) for c in rows]

        rows = self._consult_repo.list_by_clinic(current_user.clinic_id)
        return [self._serialize_for_user(c, current_user) for c in rows]

    def get_consultation(
        self, current_user: User, consultation_id: int
    ) -> ConsultationRead:
        consultation = self._get_authorized_entity(current_user, consultation_id)
        return self._serialize_for_user(consultation, current_user)

    def create_consultation(
        self, current_user: User, payload: ConsultationCreate
    ) -> ConsultationRead:
        patient = self._patient_repo.get_by_id(
            current_user.clinic_id, payload.patient_id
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
                detail="Patients may only initiate consultations for themselves",
            )

        if payload.triage_case_id is not None:
            triage = self._triage_repo.get_by_id(
                current_user.clinic_id, payload.triage_case_id
            )
            if triage is None or triage.patient_id != patient.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Triage case does not belong to this patient and clinic",
                )

        if payload.specialist_id is not None:
            specialist = self._clinic_repo.get_user_by_id(
                current_user.clinic_id, payload.specialist_id
            )
            if specialist is None or specialist.role != UserRole.SPECIALIST.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Specialist not found in this clinic",
                )

        consultation = self._consult_repo.create_consultation(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            triage_case_id=payload.triage_case_id,
            specialist_id=payload.specialist_id,
            subject=payload.subject,
            sender_id=current_user.id,
            sender_role=current_user.role,
            initial_message=payload.initial_message,
        )
        return self._serialize_for_user(consultation, current_user)

    def add_message(
        self,
        current_user: User,
        consultation_id: int,
        payload: ConsultationMessageCreate,
    ) -> ConsultationMessage:
        consultation = self._get_authorized_entity(current_user, consultation_id)

        if current_user.role == UserRole.PATIENT.value and payload.is_internal_note:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot post internal clinical notes",
            )

        next_status: str | None = None
        if current_user.role == UserRole.SPECIALIST.value and not payload.is_internal_note:
            next_status = "awaiting_patient"
        elif current_user.role == UserRole.PATIENT.value:
            next_status = "pending_specialist"

        return self._consult_repo.add_message(
            clinic_id=current_user.clinic_id,
            consultation=consultation,
            sender_id=current_user.id,
            sender_role=current_user.role,
            body=payload.body,
            is_internal_note=payload.is_internal_note,
            next_status=next_status,
        )

    def update_status(
        self,
        current_user: User,
        consultation_id: int,
        payload: ConsultationStatusUpdate,
    ) -> ConsultationRead:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinical staff can update consultation status",
            )
        consultation = self._get_authorized_entity(current_user, consultation_id)
        updated = self._consult_repo.update_status(consultation, payload.status)
        return self._serialize_for_user(updated, current_user)

    def _get_authorized_entity(
        self, current_user: User, consultation_id: int
    ) -> Consultation:
        consultation = self._consult_repo.get_by_id(
            current_user.clinic_id, consultation_id
        )
        if consultation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Consultation not found in this clinic",
            )
        if current_user.role == UserRole.PATIENT.value:
            patient = self._patient_repo.get_by_id(
                current_user.clinic_id, consultation.patient_id
            )
            if patient is None or patient.portal_user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to another patient's consultation",
                )
        return consultation

    @staticmethod
    def _serialize_for_user(
        consultation: Consultation, current_user: User
    ) -> ConsultationRead:
        model = ConsultationRead.model_validate(consultation)
        if current_user.role == UserRole.PATIENT.value:
            model.messages = [
                m for m in model.messages if not m.is_internal_note
            ]
        return model
