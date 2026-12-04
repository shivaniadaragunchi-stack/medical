from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.repositories.base import TenantScopedRepository


class PatientRepository(TenantScopedRepository[Patient]):
    """Tenant-isolated data access for Patient records."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Patient)

    def list_by_clinic(
        self, clinic_id: int, *, portal_user_id: int | None = None
    ) -> list[Patient]:
        stmt = self.scoped_select(clinic_id)
        if portal_user_id is not None:
            stmt = stmt.where(Patient.portal_user_id == portal_user_id)
        stmt = stmt.order_by(Patient.created_at.desc(), Patient.id.desc())
        return list(self._db.scalars(stmt).all())

    def search_paginated(
        self,
        clinic_id: int,
        *,
        q: str | None = None,
        sex: str | None = None,
        blood_group: str | None = None,
        consent_given: bool | None = None,
        portal_user_id: int | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> tuple[list[Patient], int]:
        stmt = self.scoped_select(clinic_id)
        if portal_user_id is not None:
            stmt = stmt.where(Patient.portal_user_id == portal_user_id)
        if q:
            pattern = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Patient.full_name.ilike(pattern),
                    Patient.mrn.ilike(pattern),
                    Patient.phone.ilike(pattern),
                    Patient.email.ilike(pattern),
                )
            )
        if sex:
            stmt = stmt.where(Patient.sex == sex)
        if blood_group:
            stmt = stmt.where(Patient.blood_group == blood_group)
        if consent_given is not None:
            stmt = stmt.where(Patient.consent_given.is_(consent_given))

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self._db.scalar(count_stmt) or 0)

        offset = (page - 1) * page_size
        paged_stmt = (
            stmt.order_by(Patient.created_at.desc(), Patient.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(self._db.scalars(paged_stmt).all())
        return items, total

    def get_by_id(self, clinic_id: int, patient_id: int) -> Patient | None:
        return self.get_for_tenant(clinic_id, patient_id)

    def get_by_portal_user(
        self, clinic_id: int, portal_user_id: int
    ) -> Patient | None:
        stmt = self.scoped_select(clinic_id).where(
            Patient.portal_user_id == portal_user_id
        )
        return self._db.scalar(stmt)

    def get_by_mrn(self, clinic_id: int, mrn: str) -> Patient | None:
        stmt = self.scoped_select(clinic_id).where(Patient.mrn == mrn)
        return self._db.scalar(stmt)

    def generate_unique_mrn(self, clinic_id: int, clinic_slug: str) -> str:
        prefix = "".join(
            ch for ch in clinic_slug.upper() if ch.isalnum()
        )[:4] or f"C{clinic_id}"
        count = int(
            self._db.scalar(
                select(func.count())
                .select_from(Patient)
                .where(Patient.clinic_id == clinic_id)
            )
            or 0
        )
        seq = 1001 + count
        while True:
            candidate = f"{prefix}-{seq}"
            if self.get_by_mrn(clinic_id, candidate) is None:
                return candidate
            seq += 1

    def create(
        self,
        *,
        clinic_id: int,
        mrn: str,
        full_name: str,
        date_of_birth: date,
        sex: str,
        phone: str | None = None,
        email: str | None = None,
        address: str | None = None,
        emergency_contact_name: str | None = None,
        emergency_contact_phone: str | None = None,
        emergency_contact_relation: str | None = None,
        blood_group: str | None = None,
        allergies: list[str] | None = None,
        existing_conditions: list[str] | None = None,
        current_medications: list[str] | None = None,
        consent_given: bool = True,
        portal_user_id: int | None = None,
        created_by_id: int | None = None,
    ) -> Patient:
        patient = Patient(
            clinic_id=clinic_id,
            mrn=mrn,
            full_name=full_name,
            date_of_birth=date_of_birth,
            sex=sex,
            phone=phone,
            email=email,
            address=address,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_phone=emergency_contact_phone,
            emergency_contact_relation=emergency_contact_relation,
            blood_group=blood_group,
            allergies=allergies or [],
            existing_conditions=existing_conditions or [],
            current_medications=current_medications or [],
            consent_given=consent_given,
            portal_user_id=portal_user_id,
            created_by_id=created_by_id,
        )
        self._db.add(patient)
        self._db.commit()
        self._db.refresh(patient)
        return patient

    def update(self, patient: Patient, updates: dict[str, object]) -> Patient:
        for field, value in updates.items():
            setattr(patient, field, value)
        self._db.commit()
        self._db.refresh(patient)
        return patient
