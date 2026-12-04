from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DiagnosticDocument(Base):
    """Tenant-isolated metadata for diagnostic files (labs, imaging, ECG)."""

    __tablename__ = "diagnostic_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triage_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("triage_cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    patient_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("patient_cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="other")
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    scan_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="clean", server_default="clean"
    )
    scanner_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="local_signature_scanner",
        server_default="local_signature_scanner",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
