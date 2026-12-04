from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.case import VitalSign
from app.repositories.base import TenantScopedRepository


class VitalSignRepository(TenantScopedRepository[VitalSign]):
    """Tenant-isolated data access preserving immutable vital-sign history."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, VitalSign)

    def create(self, **kwargs: object) -> VitalSign:
        row = VitalSign(**kwargs)
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)
        return row

    def list_readings(
        self,
        clinic_id: int,
        *,
        patient_id: int | None = None,
        patient_ids: list[int] | None = None,
        patient_case_id: int | None = None,
        source: str | None = None,
        ascending: bool = False,
        limit: int = 200,
    ) -> list[VitalSign]:
        stmt = self.scoped_select(clinic_id)
        if patient_id is not None:
            stmt = stmt.where(VitalSign.patient_id == patient_id)
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(VitalSign.patient_id.in_(patient_ids))
        if patient_case_id is not None:
            stmt = stmt.where(VitalSign.patient_case_id == patient_case_id)
        if source is not None:
            stmt = stmt.where(VitalSign.source == source)

        order_col = (
            VitalSign.measured_at.asc()
            if ascending
            else VitalSign.measured_at.desc()
        )
        stmt = stmt.order_by(order_col, VitalSign.id.asc() if ascending else VitalSign.id.desc()).limit(limit)
        return list(self._db.scalars(stmt).all())
