from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TriageCase(Base):
    """Clinical decision-support triage intake and specialist routing record."""

    __tablename__ = "triage_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_specialist_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chief_complaint: Mapped[str] = mapped_column(String(240), nullable=False)
    symptoms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    vitals: Mapped[dict[str, float | int | None]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    pain_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    acuity_level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    recommended_specialty: Mapped[str] = mapped_column(String(80), nullable=False)
    red_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    routing_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    decision_support_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", server_default="open", index=True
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
