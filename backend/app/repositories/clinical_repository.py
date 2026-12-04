from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.case import (
    CaseAssignment,
    ClinicalNote,
    PatientCase,
    TriageAssessment,
    TriageRule,
    VitalSign,
)
from app.models.patient import PatientConsent, PatientMedicalHistory
from app.models.specialist import (
    MedicalSpecialty,
    Specialist,
    SpecialistAvailability,
)


class PatientConsentRepository:
    """Tenant-isolated repository for patient consent records."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, **kwargs: object) -> PatientConsent:
        consent = PatientConsent(**kwargs)
        self._db.add(consent)
        self._db.commit()
        self._db.refresh(consent)
        return consent

    def list_for_patient(
        self, clinic_id: int, patient_id: int
    ) -> list[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .where(
                PatientConsent.clinic_id == clinic_id,
                PatientConsent.patient_id == patient_id,
            )
            .order_by(PatientConsent.created_at.desc(), PatientConsent.id.desc())
        )
        return list(self._db.scalars(stmt).all())

    def get_by_id(
        self, clinic_id: int, consent_id: int
    ) -> PatientConsent | None:
        stmt = select(PatientConsent).where(
            PatientConsent.clinic_id == clinic_id,
            PatientConsent.id == consent_id,
        )
        return self._db.scalar(stmt)

    def revoke(self, consent: PatientConsent) -> PatientConsent:
        consent.revoked_at = datetime.now(timezone.utc)
        consent.granted = False
        self._db.commit()
        self._db.refresh(consent)
        return consent

    def get_active_cross_clinic_consent(
        self, *, clinic_id: int, patient_id: int, target_clinic_id: int
    ) -> PatientConsent | None:
        now = datetime.now(timezone.utc)
        stmt = select(PatientConsent).where(
            PatientConsent.clinic_id == clinic_id,
            PatientConsent.patient_id == patient_id,
            PatientConsent.consent_type == "cross_clinic_share",
            PatientConsent.granted.is_(True),
            PatientConsent.revoked_at.is_(None),
        )
        for consent in self._db.scalars(stmt).all():
            if (
                consent.granted_to_clinic_id is not None
                and consent.granted_to_clinic_id != target_clinic_id
            ):
                continue
            if consent.expires_at is not None:
                exp = consent.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= now:
                    continue
            return consent
        return None


class MedicalHistoryRepository:
    """Tenant-isolated repository for patient medical histories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_for_patient(
        self, clinic_id: int, patient_id: int
    ) -> list[PatientMedicalHistory]:
        stmt = (
            select(PatientMedicalHistory)
            .where(
                PatientMedicalHistory.clinic_id == clinic_id,
                PatientMedicalHistory.patient_id == patient_id,
            )
            .order_by(PatientMedicalHistory.recorded_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def create(self, **kwargs: object) -> PatientMedicalHistory:
        item = PatientMedicalHistory(**kwargs)
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def get_by_id(
        self, clinic_id: int, history_id: int
    ) -> PatientMedicalHistory | None:
        stmt = select(PatientMedicalHistory).where(
            PatientMedicalHistory.clinic_id == clinic_id,
            PatientMedicalHistory.id == history_id,
        )
        return self._db.scalar(stmt)

    def update(
        self, item: PatientMedicalHistory, updates: dict[str, object]
    ) -> PatientMedicalHistory:
        for field, value in updates.items():
            setattr(item, field, value)
        self._db.commit()
        self._db.refresh(item)
        return item

    def delete(self, item: PatientMedicalHistory) -> None:
        self._db.delete(item)
        self._db.commit()


class SpecialistRepository:
    """Tenant-isolated repository for specialties, specialists, and availability."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_or_create_specialty(
        self, clinic_id: int, *, code: str, name: str
    ) -> MedicalSpecialty:
        stmt = select(MedicalSpecialty).where(
            MedicalSpecialty.clinic_id == clinic_id,
            MedicalSpecialty.code == code,
        )
        spec = self._db.scalar(stmt)
        if spec is None:
            spec = MedicalSpecialty(clinic_id=clinic_id, code=code, name=name)
            self._db.add(spec)
            self._db.flush()
        return spec

    def get_specialist_by_user(
        self, clinic_id: int, user_id: int
    ) -> Specialist | None:
        stmt = select(Specialist).where(
            Specialist.clinic_id == clinic_id,
            Specialist.user_id == user_id,
        )
        return self._db.scalar(stmt)

    def create_specialist(self, **kwargs: object) -> Specialist:
        specialist = Specialist(**kwargs)
        self._db.add(specialist)
        self._db.commit()
        self._db.refresh(specialist)
        return specialist

    def list_specialists(self, clinic_id: int) -> list[Specialist]:
        stmt = select(Specialist).where(Specialist.clinic_id == clinic_id)
        return list(self._db.scalars(stmt).all())

    def add_availability(self, **kwargs: object) -> SpecialistAvailability:
        slot = SpecialistAvailability(**kwargs)
        self._db.add(slot)
        self._db.commit()
        self._db.refresh(slot)
        return slot


class ClinicalCaseRepository:
    """Tenant-isolated repository for PatientCase, VitalSign, TriageAssessment, CaseAssignment, ClinicalNote."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_patient_case(self, **kwargs: object) -> PatientCase:
        case = PatientCase(**kwargs)
        self._db.add(case)
        self._db.flush()
        return case

    def get_case_by_triage_id(
        self, clinic_id: int, triage_case_id: int
    ) -> PatientCase | None:
        stmt = select(PatientCase).where(
            PatientCase.clinic_id == clinic_id,
            PatientCase.triage_case_id == triage_case_id,
        )
        return self._db.scalar(stmt)

    def add_vital_sign(self, **kwargs: object) -> VitalSign:
        vital = VitalSign(**kwargs)
        self._db.add(vital)
        self._db.flush()
        return vital

    def list_active_triage_rules(self, clinic_id: int) -> list[TriageRule]:
        stmt = select(TriageRule).where(
            TriageRule.clinic_id == clinic_id,
            TriageRule.is_active.is_(True),
        )
        return list(self._db.scalars(stmt).all())

    def add_triage_assessment(self, **kwargs: object) -> TriageAssessment:
        assessment = TriageAssessment(**kwargs)
        self._db.add(assessment)
        self._db.flush()
        return assessment

    def add_case_assignment(self, **kwargs: object) -> CaseAssignment:
        assignment = CaseAssignment(**kwargs)
        self._db.add(assignment)
        self._db.flush()
        return assignment

    def add_clinical_note(self, **kwargs: object) -> ClinicalNote:
        note = ClinicalNote(**kwargs)
        self._db.add(note)
        self._db.commit()
        self._db.refresh(note)
        return note

    def list_clinical_notes(
        self,
        clinic_id: int,
        patient_case_id: int,
        *,
        include_internal: bool = True,
    ) -> list[ClinicalNote]:
        stmt = select(ClinicalNote).where(
            ClinicalNote.clinic_id == clinic_id,
            ClinicalNote.patient_case_id == patient_case_id,
        )
        if not include_internal:
            stmt = stmt.where(ClinicalNote.is_internal.is_(False))
        stmt = stmt.order_by(ClinicalNote.created_at.asc())
        return list(self._db.scalars(stmt).all())
