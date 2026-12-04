from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MedicalSpecialty(Base):
    """Clinic-scoped medical specialty catalog used for triage routing."""

    __tablename__ = "medical_specialties"
    __table_args__ = (
        UniqueConstraint("clinic_id", "code", name="uq_medical_specialties_clinic_code"),
        UniqueConstraint("clinic_id", "name", name="uq_medical_specialties_clinic_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(String(240), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    specialists: Mapped[list["Specialist"]] = relationship(
        back_populates="specialty"
    )


class Specialist(Base):
    """Normalized specialist profile linked to a clinic User and MedicalSpecialty."""

    __tablename__ = "specialists"
    __table_args__ = (
        UniqueConstraint("clinic_id", "user_id", name="uq_specialists_clinic_user"),
        Index("ix_specialists_clinic_specialty", "clinic_id", "specialty_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    specialty_id: Mapped[int] = mapped_column(
        ForeignKey("medical_specialties.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    license_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    qualifications: Mapped[str | None] = mapped_column(String(240), nullable=True)
    years_experience: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    affiliations: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    service_capabilities: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    working_hours_summary: Mapped[str | None] = mapped_column(
        String(160), nullable=True
    )
    max_daily_cases: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default="20"
    )
    max_active_cases: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    is_accepting_cases: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    specialty: Mapped[MedicalSpecialty] = relationship(back_populates="specialists")
    availabilities: Mapped[list["SpecialistAvailability"]] = relationship(
        back_populates="specialist", cascade="all, delete-orphan"
    )
    leaves: Mapped[list["SpecialistLeave"]] = relationship(
        back_populates="specialist", cascade="all, delete-orphan"
    )


class SpecialistAvailability(Base):
    """Weekly availability windows for clinic specialists."""

    __tablename__ = "specialist_availability"
    __table_args__ = (
        CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_specialist_availability_dow",
        ),
        Index(
            "ix_specialist_availability_clinic_spec",
            "clinic_id",
            "specialist_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    specialist_id: Mapped[int] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="UTC", server_default="UTC"
    )
    slot_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="regular", server_default="regular"
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    specialist: Mapped[Specialist] = relationship(back_populates="availabilities")


class SpecialistLeave(Base):
    """Scheduled or active leave periods excluding a specialist from case routing."""

    __tablename__ = "specialist_leaves"
    __table_args__ = (
        CheckConstraint(
            "end_date >= start_date", name="ck_specialist_leaves_dates"
        ),
        Index(
            "ix_specialist_leaves_clinic_spec_dates",
            "clinic_id",
            "specialist_id",
            "start_date",
            "end_date",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    specialist_id: Mapped[int] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="scheduled", server_default="scheduled"
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    specialist: Mapped[Specialist] = relationship(back_populates="leaves")


class ClinicRoutingPolicy(Base):
    """Clinic-level policy governing automatic vs human-confirmed case routing."""

    __tablename__ = "clinic_routing_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    auto_assign_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    allow_cross_clinic_routing: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    default_max_active_cases: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
