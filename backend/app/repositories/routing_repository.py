from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.case import CaseAssignment, PatientCase, TriageAssessment
from app.models.specialist import (
    ClinicRoutingPolicy,
    MedicalSpecialty,
    Specialist,
    SpecialistAvailability,
    SpecialistLeave,
)


class RoutingRepository:
    """Tenant-isolated data access for Specialists, Leaves, Policies, and CaseAssignments."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_or_create_policy(self, clinic_id: int) -> ClinicRoutingPolicy:
        stmt = select(ClinicRoutingPolicy).where(
            ClinicRoutingPolicy.clinic_id == clinic_id
        )
        policy = self._db.scalar(stmt)
        if policy is None:
            policy = ClinicRoutingPolicy(
                clinic_id=clinic_id,
                auto_assign_enabled=False,
                allow_cross_clinic_routing=False,
                default_max_active_cases=10,
            )
            self._db.add(policy)
            self._db.commit()
            self._db.refresh(policy)
        return policy

    def update_policy(
        self, policy: ClinicRoutingPolicy, updates: dict[str, object]
    ) -> ClinicRoutingPolicy:
        for k, v in updates.items():
            setattr(policy, k, v)
        self._db.commit()
        self._db.refresh(policy)
        return policy

    def list_specialists(self, clinic_id: int) -> list[Specialist]:
        stmt = (
            select(Specialist)
            .options(
                selectinload(Specialist.specialty),
                selectinload(Specialist.availabilities),
                selectinload(Specialist.leaves),
            )
            .where(Specialist.clinic_id == clinic_id)
            .order_by(Specialist.id.asc())
        )
        return list(self._db.scalars(stmt).all())

    def get_specialist_by_id(
        self, clinic_id: int, specialist_id: int
    ) -> Specialist | None:
        stmt = (
            select(Specialist)
            .options(
                selectinload(Specialist.specialty),
                selectinload(Specialist.availabilities),
                selectinload(Specialist.leaves),
            )
            .where(
                Specialist.clinic_id == clinic_id,
                Specialist.id == specialist_id,
            )
        )
        return self._db.scalar(stmt)

    def get_specialist_for_update(
        self, clinic_id: int, specialist_id: int
    ) -> Specialist | None:
        stmt = (
            select(Specialist)
            .where(
                Specialist.clinic_id == clinic_id,
                Specialist.id == specialist_id,
            )
            .with_for_update()
        )
        return self._db.scalar(stmt)

    def get_specialist_by_user(
        self, clinic_id: int, user_id: int
    ) -> Specialist | None:
        stmt = (
            select(Specialist)
            .options(
                selectinload(Specialist.specialty),
                selectinload(Specialist.availabilities),
                selectinload(Specialist.leaves),
            )
            .where(
                Specialist.clinic_id == clinic_id,
                Specialist.user_id == user_id,
            )
        )
        return self._db.scalar(stmt)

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

    def create_specialist(self, **kwargs: object) -> Specialist:
        spec = Specialist(**kwargs)
        self._db.add(spec)
        self._db.commit()
        return self.get_specialist_by_id(int(spec.clinic_id), int(spec.id))  # type: ignore[return-value]

    def update_specialist(
        self, specialist: Specialist, updates: dict[str, object]
    ) -> Specialist:
        for k, v in updates.items():
            setattr(specialist, k, v)
        self._db.commit()
        return self.get_specialist_by_id(
            specialist.clinic_id, specialist.id
        )  # type: ignore[return-value]

    def add_availability(self, **kwargs: object) -> SpecialistAvailability:
        slot = SpecialistAvailability(**kwargs)
        self._db.add(slot)
        self._db.commit()
        self._db.refresh(slot)
        return slot

    def delete_availability(
        self, clinic_id: int, specialist_id: int, slot_id: int
    ) -> bool:
        stmt = select(SpecialistAvailability).where(
            SpecialistAvailability.clinic_id == clinic_id,
            SpecialistAvailability.specialist_id == specialist_id,
            SpecialistAvailability.id == slot_id,
        )
        slot = self._db.scalar(stmt)
        if slot is None:
            return False
        self._db.delete(slot)
        self._db.commit()
        return True

    def add_leave(self, **kwargs: object) -> SpecialistLeave:
        leave = SpecialistLeave(**kwargs)
        self._db.add(leave)
        self._db.commit()
        self._db.refresh(leave)
        return leave

    def get_leave(
        self, clinic_id: int, specialist_id: int, leave_id: int
    ) -> SpecialistLeave | None:
        stmt = select(SpecialistLeave).where(
            SpecialistLeave.clinic_id == clinic_id,
            SpecialistLeave.specialist_id == specialist_id,
            SpecialistLeave.id == leave_id,
        )
        return self._db.scalar(stmt)

    def cancel_leave(self, leave: SpecialistLeave) -> SpecialistLeave:
        leave.status = "cancelled"
        self._db.commit()
        self._db.refresh(leave)
        return leave

    def is_on_leave(self, specialist: Specialist, on_date: date) -> bool:
        return any(
            lv.status != "cancelled" and lv.start_date <= on_date <= lv.end_date
            for lv in specialist.leaves
        )

    def count_active_workload(
        self, clinic_id: int, specialist_id: int
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(CaseAssignment)
            .where(
                CaseAssignment.clinic_id == clinic_id,
                CaseAssignment.specialist_id == specialist_id,
                CaseAssignment.is_active.is_(True),
            )
        )
        return int(self._db.scalar(stmt) or 0)

    def get_patient_case(
        self, clinic_id: int, patient_case_id: int
    ) -> PatientCase | None:
        stmt = select(PatientCase).where(
            PatientCase.clinic_id == clinic_id,
            PatientCase.id == patient_case_id,
        )
        return self._db.scalar(stmt)

    def list_patient_cases(self, clinic_id: int) -> list[PatientCase]:
        stmt = (
            select(PatientCase)
            .where(PatientCase.clinic_id == clinic_id)
            .order_by(PatientCase.created_at.desc(), PatientCase.id.desc())
        )
        return list(self._db.scalars(stmt).all())

    def get_latest_assessment_for_case(
        self, clinic_id: int, patient_case_id: int
    ) -> TriageAssessment | None:
        stmt = (
            select(TriageAssessment)
            .where(
                TriageAssessment.clinic_id == clinic_id,
                TriageAssessment.patient_case_id == patient_case_id,
            )
            .order_by(TriageAssessment.created_at.desc(), TriageAssessment.id.desc())
            .limit(1)
        )
        return self._db.scalar(stmt)

    def get_active_assignment_for_case(
        self, clinic_id: int, patient_case_id: int
    ) -> CaseAssignment | None:
        stmt = select(CaseAssignment).where(
            CaseAssignment.clinic_id == clinic_id,
            CaseAssignment.patient_case_id == patient_case_id,
            CaseAssignment.is_active.is_(True),
        )
        return self._db.scalar(stmt)

    def get_assignment_by_id(
        self, clinic_id: int, assignment_id: int
    ) -> CaseAssignment | None:
        stmt = select(CaseAssignment).where(
            CaseAssignment.clinic_id == clinic_id,
            CaseAssignment.id == assignment_id,
        )
        return self._db.scalar(stmt)

    def list_assignments(
        self,
        clinic_id: int,
        *,
        specialist_id: int | None = None,
        patient_case_id: int | None = None,
        status: str | None = None,
        active_only: bool = False,
    ) -> list[CaseAssignment]:
        stmt = select(CaseAssignment).where(
            CaseAssignment.clinic_id == clinic_id
        )
        if specialist_id is not None:
            stmt = stmt.where(CaseAssignment.specialist_id == specialist_id)
        if patient_case_id is not None:
            stmt = stmt.where(CaseAssignment.patient_case_id == patient_case_id)
        if status is not None:
            stmt = stmt.where(CaseAssignment.status == status)
        if active_only:
            stmt = stmt.where(CaseAssignment.is_active.is_(True))
        stmt = stmt.order_by(
            CaseAssignment.is_active.desc(),
            CaseAssignment.assigned_at.desc(),
            CaseAssignment.id.desc(),
        )
        return list(self._db.scalars(stmt).all())

    def create_assignment(self, **kwargs: object) -> CaseAssignment:
        row = CaseAssignment(**kwargs)
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)
        return row
