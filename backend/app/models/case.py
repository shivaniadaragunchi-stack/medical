from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PatientCase(Base):
    """Normalized clinical intake case scoped strictly to a clinic tenant."""

    __tablename__ = "patient_cases"
    __table_args__ = (
        UniqueConstraint("clinic_id", "case_number", name="uq_patient_cases_clinic_num"),
        CheckConstraint("pain_score >= 0 AND pain_score <= 10", name="ck_patient_cases_pain"),
        Index("ix_patient_cases_clinic_status", "clinic_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triage_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("triage_cases.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    case_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    chief_complaint: Mapped[str] = mapped_column(String(240), nullable=False)
    symptoms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    pain_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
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

    vital_signs: Mapped[list["VitalSign"]] = relationship(
        back_populates="patient_case", cascade="all, delete-orphan"
    )
    assessments: Mapped[list["TriageAssessment"]] = relationship(
        back_populates="patient_case", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["CaseAssignment"]] = relationship(
        back_populates="patient_case", cascade="all, delete-orphan"
    )
    clinical_notes: Mapped[list["ClinicalNote"]] = relationship(
        back_populates="patient_case", cascade="all, delete-orphan"
    )


class VitalSign(Base):
    """Normalized vital-sign observations linked to a patient and case."""

    __tablename__ = "vital_signs"
    __table_args__ = (
        Index("ix_vital_signs_clinic_case", "clinic_id", "patient_case_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("patient_cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recorded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="clinician_measured",
        server_default="clinician_measured",
    )
    heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bp_systolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bp_diastolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    respiratory_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blood_glucose_mg_dl: Mapped[float | None] = mapped_column(Float, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    bmi: Mapped[float | None] = mapped_column(Float, nullable=True)
    abnormal_flags: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    warning_disclaimer: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    patient_case: Mapped[PatientCase | None] = relationship(
        back_populates="vital_signs"
    )


class TriageRule(Base):
    """Clinically governed, versioned decision-support triage rule scoped to a clinic."""

    __tablename__ = "triage_rules"
    __table_args__ = (
        UniqueConstraint(
            "clinic_id", "code", "version", name="uq_triage_rules_clinic_code_ver"
        ),
        Index("ix_triage_rules_clinic_status", "clinic_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    parent_rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("triage_rules.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinical_source: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        default="Clinic Clinical Governance Committee",
        server_default="Clinic Clinical Governance Committee",
    )
    is_unvalidated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default="draft", index=True
    )
    condition_json: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    priority_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    target_acuity: Mapped[str] = mapped_column(String(32), nullable=False)
    recommended_specialty: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    retired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rollback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TriageAssessment(Base):
    """Immutable, timestamped non-diagnostic clinical decision-support triage assessment."""

    __tablename__ = "triage_assessments"
    __table_args__ = (
        CheckConstraint(
            "priority_score >= 0 AND priority_score <= 100",
            name="ck_triage_assessments_score",
        ),
        Index(
            "ix_triage_assessments_clinic_acuity",
            "clinic_id",
            "acuity_level",
            "priority_score",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_case_id: Mapped[int] = mapped_column(
        ForeignKey("patient_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    matched_rule_ids: Mapped[list[int]] = mapped_column(
        JSON, nullable=False, default=list
    )
    triggered_rules_detail: Mapped[list[dict[str, object]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    suggested_priority: Mapped[str] = mapped_column(
        String(24), nullable=False, default="MEDIUM", server_default="MEDIUM", index=True
    )
    final_priority: Mapped[str] = mapped_column(
        String(24), nullable=False, default="MEDIUM", server_default="MEDIUM", index=True
    )
    review_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_review",
        server_default="pending_review",
        index=True,
    )
    requires_manual_triage: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    has_critical_alert: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    missing_data_flags: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    data_reliability_warnings: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    clinician_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    emergency_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    acuity_level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    recommended_specialty: Mapped[str] = mapped_column(String(80), nullable=False)
    red_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    routing_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    decision_support_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    patient_case: Mapped[PatientCase] = relationship(back_populates="assessments")
    decisions: Mapped[list["TriageDecision"]] = relationship(
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="TriageDecision.created_at.desc()",
    )


class TriageDecision(Base):
    """Immutable clinician review/confirm/override/escalation decision history."""

    __tablename__ = "triage_decisions"
    __table_args__ = (
        Index("ix_triage_decisions_clinic_assess", "clinic_id", "assessment_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("triage_assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    previous_priority: Mapped[str] = mapped_column(String(24), nullable=False)
    new_priority: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    acknowledged_critical_alert: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    assessment: Mapped[TriageAssessment] = relationship(back_populates="decisions")


class CaseAssignment(Base):
    """Specialist routing & workload assignment tracking for patient cases."""

    __tablename__ = "case_assignments"
    __table_args__ = (
        Index("ix_case_assignments_clinic_spec", "clinic_id", "specialist_id"),
        Index(
            "uq_case_assignments_one_active_per_case",
            "clinic_id",
            "patient_case_id",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active = true"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_case_id: Mapped[int] = mapped_column(
        ForeignKey("patient_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("triage_assessments.id", ondelete="SET NULL"), nullable=True
    )
    specialist_id: Mapped[int] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assignment_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="manual", server_default="manual"
    )
    case_priority: Mapped[str] = mapped_column(
        String(24), nullable=False, default="MEDIUM", server_default="MEDIUM"
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="assigned", server_default="assigned"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true", index=True
    )
    routing_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    unassigned_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalated_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    patient_case: Mapped[PatientCase] = relationship(back_populates="assignments")


class ClinicalNote(Base):
    """Tenant-isolated clinician and triage intake notes (non-diagnostic workflow)."""

    __tablename__ = "clinical_notes"
    __table_args__ = (
        Index("ix_clinical_notes_clinic_case", "clinic_id", "patient_case_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_case_id: Mapped[int] = mapped_column(
        ForeignKey("patient_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="triage_intake", server_default="triage_intake"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(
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

    patient_case: Mapped[PatientCase] = relationship(back_populates="clinical_notes")
