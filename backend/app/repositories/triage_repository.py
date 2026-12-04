from sqlalchemy.orm import Session

from app.models.triage import TriageCase
from app.repositories.base import TenantScopedRepository


class TriageRepository(TenantScopedRepository[TriageCase]):
    """Tenant-isolated data access for clinical decision-support triage cases."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, TriageCase)

    def list_by_clinic(
        self,
        clinic_id: int,
        *,
        patient_ids: list[int] | None = None,
        specialist_id: int | None = None,
    ) -> list[TriageCase]:
        stmt = self.scoped_select(clinic_id)
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(TriageCase.patient_id.in_(patient_ids))
        if specialist_id is not None:
            stmt = stmt.where(TriageCase.assigned_specialist_id == specialist_id)
        stmt = stmt.order_by(
            TriageCase.priority_score.desc(), TriageCase.created_at.desc()
        )
        return list(self._db.scalars(stmt).all())

    def get_by_id(self, clinic_id: int, case_id: int) -> TriageCase | None:
        return self.get_for_tenant(clinic_id, case_id)

    def create(self, **kwargs: object) -> TriageCase:
        case = TriageCase(**kwargs)
        self._db.add(case)
        self._db.commit()
        self._db.refresh(case)
        return case

    def update(
        self, case: TriageCase, updates: dict[str, object]
    ) -> TriageCase:
        for field, value in updates.items():
            setattr(case, field, value)
        self._db.commit()
        self._db.refresh(case)
        return case
