from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ConsentType = Literal[
    "treatment", "telemedicine", "cross_clinic_share", "diagnostic_storage"
]
HistoryCategory = Literal[
    "allergy", "chronic_condition", "medication", "surgical", "family"
]
ShareScope = Literal["read_case", "read_documents", "full_consult"]


class PatientConsentCreate(BaseModel):
    consent_type: ConsentType
    granted: bool = True
    granted_to_clinic_id: int | None = None
    scope: str = Field(default="clinic_care", max_length=64)
    expires_at: datetime | None = None


class PatientConsentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    consent_type: str
    granted: bool
    granted_to_clinic_id: int | None
    scope: str
    granted_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None


class MedicalHistoryCreate(BaseModel):
    category: HistoryCategory
    summary: str = Field(..., min_length=2, max_length=200)
    details: str | None = Field(default=None, max_length=2000)


class MedicalHistoryUpdate(BaseModel):
    summary: str | None = Field(default=None, min_length=2, max_length=200)
    details: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class MedicalHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    category: str
    summary: str
    details: str | None
    is_active: bool
    recorded_at: datetime


class CrossClinicShareCreate(BaseModel):
    source_clinic_id: int
    patient_id: int
    patient_case_id: int | None = None
    scope: ShareScope = "read_case"
    reason: str = Field(..., min_length=3, max_length=240)
    expires_at: datetime | None = None


class CrossClinicShareDecision(BaseModel):
    approve: bool
    consent_id: int | None = None
    expires_at: datetime | None = None


class CrossClinicShareRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_clinic_id: int
    target_clinic_id: int
    patient_id: int
    patient_case_id: int | None
    consent_id: int | None
    scope: str
    status: str
    reason: str
    requested_by_id: int | None
    approved_by_id: int | None
    expires_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    actor_user_id: int | None
    actor_role: str
    action: str
    resource_type: str
    resource_id: int | None
    source_clinic_id: int | None
    target_clinic_id: int | None
    status: str
    metadata_json: dict[str, object]
    created_at: datetime


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    recipient_user_id: int
    channel: str
    notification_type: str
    title: str
    body: str
    resource_type: str | None
    resource_id: int | None
    is_read: bool
    created_at: datetime
