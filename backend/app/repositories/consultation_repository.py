from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.consultation import Consultation, ConsultationMessage


class ConsultationRepository:
    """Tenant-isolated data access for asynchronous consultations."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_by_clinic(
        self,
        clinic_id: int,
        *,
        patient_ids: list[int] | None = None,
        specialist_id: int | None = None,
    ) -> list[Consultation]:
        stmt = (
            select(Consultation)
            .options(selectinload(Consultation.messages))
            .where(Consultation.clinic_id == clinic_id)
        )
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(Consultation.patient_id.in_(patient_ids))
        if specialist_id is not None:
            stmt = stmt.where(Consultation.specialist_id == specialist_id)
        stmt = stmt.order_by(Consultation.updated_at.desc(), Consultation.id.desc())
        return list(self._db.scalars(stmt).all())

    def get_by_id(
        self, clinic_id: int, consultation_id: int
    ) -> Consultation | None:
        stmt = (
            select(Consultation)
            .options(selectinload(Consultation.messages))
            .where(
                Consultation.clinic_id == clinic_id,
                Consultation.id == consultation_id,
            )
        )
        return self._db.scalar(stmt)

    def create_consultation(
        self,
        *,
        clinic_id: int,
        patient_id: int,
        triage_case_id: int | None,
        specialist_id: int | None,
        subject: str,
        sender_id: int | None,
        sender_role: str,
        initial_message: str,
    ) -> Consultation:
        consultation = Consultation(
            clinic_id=clinic_id,
            patient_id=patient_id,
            triage_case_id=triage_case_id,
            specialist_id=specialist_id,
            subject=subject,
            status="pending_specialist",
        )
        self._db.add(consultation)
        self._db.flush()

        msg = ConsultationMessage(
            clinic_id=clinic_id,
            consultation_id=consultation.id,
            sender_id=sender_id,
            sender_role=sender_role,
            body=initial_message,
            is_internal_note=False,
        )
        self._db.add(msg)
        self._db.commit()
        return self.get_by_id(clinic_id, consultation.id)  # type: ignore[return-value]

    def add_message(
        self,
        *,
        clinic_id: int,
        consultation: Consultation,
        sender_id: int | None,
        sender_role: str,
        body: str,
        is_internal_note: bool,
        next_status: str | None = None,
    ) -> ConsultationMessage:
        msg = ConsultationMessage(
            clinic_id=clinic_id,
            consultation_id=consultation.id,
            sender_id=sender_id,
            sender_role=sender_role,
            body=body,
            is_internal_note=is_internal_note,
        )
        self._db.add(msg)
        if next_status is not None:
            consultation.status = next_status
        self._db.commit()
        self._db.refresh(msg)
        return msg

    def update_status(
        self, consultation: Consultation, status: str
    ) -> Consultation:
        consultation.status = status
        self._db.commit()
        self._db.refresh(consultation)
        return consultation
