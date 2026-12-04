from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.clinic import Clinic, User


class ClinicRepository:
    """Data-access layer for multi-tenant Clinics and tenant-scoped Users."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_clinic_by_id(self, clinic_id: int) -> Clinic | None:
        return self._db.get(Clinic, clinic_id)

    def get_clinic_by_slug(self, slug: str) -> Clinic | None:
        stmt = select(Clinic).where(Clinic.slug == slug)
        return self._db.scalar(stmt)

    def list_all_clinics(self) -> list[Clinic]:
        stmt = select(Clinic).order_by(Clinic.created_at.desc(), Clinic.id.asc())
        return list(self._db.scalars(stmt).all())

    def create_clinic(
        self, *, name: str, slug: str, contact_email: str
    ) -> Clinic:
        clinic = Clinic(name=name, slug=slug, contact_email=contact_email)
        self._db.add(clinic)
        self._db.flush()
        return clinic

    def set_clinic_active(self, clinic: Clinic, is_active: bool) -> Clinic:
        clinic.is_active = is_active
        self._db.commit()
        self._db.refresh(clinic)
        return clinic

    def get_user_by_id(self, clinic_id: int, user_id: int) -> User | None:
        stmt = select(User).where(
            User.clinic_id == clinic_id, User.id == user_id
        )
        return self._db.scalar(stmt)

    def get_user_by_id_platform(self, user_id: int) -> User | None:
        """Platform-level lookup strictly for SUPER_ADMIN user governance."""
        return self._db.get(User, user_id)

    def get_user_by_email(self, clinic_id: int, email: str) -> User | None:
        stmt = select(User).where(
            User.clinic_id == clinic_id, User.email == email.lower()
        )
        return self._db.scalar(stmt)

    def list_users(
        self, clinic_id: int, *, role: str | None = None
    ) -> list[User]:
        stmt = select(User).where(User.clinic_id == clinic_id)
        if role is not None:
            stmt = stmt.where(User.role == role)
        stmt = stmt.order_by(User.full_name.asc())
        return list(self._db.scalars(stmt).all())

    def create_user(
        self,
        *,
        clinic_id: int,
        email: str,
        full_name: str,
        hashed_password: str,
        role: str,
        role_id: int | None = None,
        specialty: str | None = None,
    ) -> User:
        user = User(
            clinic_id=clinic_id,
            role_id=role_id,
            email=email.lower(),
            full_name=full_name,
            hashed_password=hashed_password,
            role=role,
            specialty=specialty,
        )
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user

    def set_user_active(self, user: User, is_active: bool) -> User:
        user.is_active = is_active
        if not is_active:
            user.token_version += 1
        self._db.commit()
        self._db.refresh(user)
        return user

    def update_user_role(
        self,
        user: User,
        *,
        role: str,
        role_id: int | None,
        specialty: str | None = None,
    ) -> User:
        user.role = role
        user.role_id = role_id
        if specialty is not None:
            user.specialty = specialty
        user.token_version += 1
        self._db.commit()
        self._db.refresh(user)
        return user

    def update_user_password(self, user: User, hashed_password: str) -> User:
        user.hashed_password = hashed_password
        user.token_version += 1
        self._db.commit()
        self._db.refresh(user)
        return user

    def revoke_user_tokens(self, user: User) -> User:
        user.token_version += 1
        self._db.commit()
        self._db.refresh(user)
        return user
