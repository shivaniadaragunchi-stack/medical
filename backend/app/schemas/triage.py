from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AcuityLevel = Literal["emergency", "urgent", "semi_urgent", "routine"]
TriageStatus = Literal["open", "routed", "in_review", "resolved"]


class VitalsInput(BaseModel):
    heart_rate: int | None = Field(default=None, ge=20, le=260)
    bp_systolic: int | None = Field(default=None, ge=40, le=280)
    bp_diastolic: int | None = Field(default=None, ge=20, le=180)
    temperature_c: float | None = Field(default=None, ge=30.0, le=45.0)
    spo2: int | None = Field(default=None, ge=40, le=100)


class TriageCaseCreate(BaseModel):
    patient_id: int
    chief_complaint: str = Field(..., min_length=3, max_length=240)
    symptoms: list[str] = Field(default_factory=list, max_length=20)
    vitals: VitalsInput = Field(default_factory=VitalsInput)
    pain_score: int = Field(default=0, ge=0, le=10)
    duration_hours: int = Field(default=1, ge=0, le=8760)
    assigned_specialist_id: int | None = None


class TriageCaseUpdate(BaseModel):
    status: TriageStatus | None = None
    assigned_specialist_id: int | None = None


class TriageCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    created_by_id: int | None
    assigned_specialist_id: int | None
    chief_complaint: str
    symptoms: list[str]
    vitals: dict[str, float | int | None]
    pain_score: int
    duration_hours: int
    acuity_level: str
    priority_score: int
    recommended_specialty: str
    red_flags: list[str]
    routing_rationale: str
    decision_support_disclaimer: str
    status: str
    created_at: datetime
    updated_at: datetime
