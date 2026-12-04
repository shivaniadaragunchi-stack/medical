from typing import Generic, Protocol, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session


class TenantModel(Protocol):
    id: object
    clinic_id: object


ModelT = TypeVar("ModelT", bound=TenantModel)


class TenantScopedRepository(Generic[ModelT]):
    """Base repository enforcing strict clinic_id isolation on every query."""

    model: type[ModelT]

    def __init__(self, db: Session, model: type[ModelT]) -> None:
        self._db = db
        self.model = model

    def scoped_select(self, clinic_id: int) -> Select[tuple[ModelT]]:
        """Build a SELECT statement pre-filtered to a single clinic tenant."""
        return select(self.model).where(self.model.clinic_id == clinic_id)  # type: ignore[arg-type]

    def get_for_tenant(self, clinic_id: int, record_id: int) -> ModelT | None:
        """Fetch a record only if it belongs to clinic_id."""
        stmt = self.scoped_select(clinic_id).where(self.model.id == record_id)  # type: ignore[arg-type]
        return self._db.scalar(stmt)

    def list_for_tenant(self, clinic_id: int) -> list[ModelT]:
        """List all records belonging strictly to clinic_id."""
        return list(self._db.scalars(self.scoped_select(clinic_id)).all())

    def delete_for_tenant(self, clinic_id: int, record_id: int) -> bool:
        """Delete a record only if it belongs to clinic_id."""
        obj = self.get_for_tenant(clinic_id, record_id)
        if obj is None:
            return False
        self._db.delete(obj)
        self._db.commit()
        return True
