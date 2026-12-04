from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ConsultationStatus = Literal["pending_specialist", "awaiting_patient", "completed"]


class ConsultationCreate(BaseModel):
    patient_id: int
    triage_case_id: int | None = None
    specialist_id: int | None = None
    subject: str = Field(..., min_length=3, max_length=200)
    initial_message: str = Field(..., min_length=1, max_length=4000)


class ConsultationMessageCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    is_internal_note: bool = False


class ConsultationStatusUpdate(BaseModel):
    status: ConsultationStatus


class ConsultationMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    consultation_id: int
    sender_id: int | None
    sender_role: str
    body: str
    is_internal_note: bool
    created_at: datetime


class ConsultationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    triage_case_id: int | None
    specialist_id: int | None
    subject: str
    status: str
    created_at: datetime
    updated_at: datetime
    messages: list[ConsultationMessageRead] = Field(default_factory=list)
