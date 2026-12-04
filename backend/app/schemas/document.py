from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

DocumentCategory = Literal["lab_report", "imaging", "ecg", "referral", "other"]


class DiagnosticDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    triage_case_id: int | None
    uploaded_by_id: int | None
    filename: str
    content_type: str
    size_bytes: int
    category: str
    sha256_checksum: str
    scan_status: str
    scanner_name: str
    notes: str | None
    created_at: datetime
    uploaded_by_name: str | None = None
