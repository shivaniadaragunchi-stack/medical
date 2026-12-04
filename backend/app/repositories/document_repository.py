from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import DiagnosticDocument


class DocumentRepository:
    """Tenant-isolated data access for diagnostic document metadata."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_by_clinic(
        self,
        clinic_id: int,
        *,
        patient_id: int | None = None,
        patient_ids: list[int] | None = None,
    ) -> list[DiagnosticDocument]:
        stmt = select(DiagnosticDocument).where(
            DiagnosticDocument.clinic_id == clinic_id
        )
        if patient_id is not None:
            stmt = stmt.where(DiagnosticDocument.patient_id == patient_id)
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(DiagnosticDocument.patient_id.in_(patient_ids))
        stmt = stmt.order_by(DiagnosticDocument.created_at.desc())
        return list(self._db.scalars(stmt).all())

    def get_by_id(
        self, clinic_id: int, document_id: int
    ) -> DiagnosticDocument | None:
        stmt = select(DiagnosticDocument).where(
            DiagnosticDocument.clinic_id == clinic_id,
            DiagnosticDocument.id == document_id,
        )
        return self._db.scalar(stmt)

    def create(self, **kwargs: object) -> DiagnosticDocument:
        doc = DiagnosticDocument(**kwargs)
        self._db.add(doc)
        self._db.commit()
        self._db.refresh(doc)
        return doc
