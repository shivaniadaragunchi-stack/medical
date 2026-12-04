from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SlotType = Literal["regular", "on_call"]
PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]


class SpecialistAvailabilityCreate(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6)
    start_time: time
    end_time: time
    timezone: str = Field(default="UTC", max_length=64)
    slot_type: SlotType = "regular"
    is_available: bool = True

    @model_validator(mode="after")
    def _validate_times(self) -> "SpecialistAvailabilityCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class SpecialistAvailabilityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    specialist_id: int
    day_of_week: int
    start_time: time
    end_time: time
    timezone: str
    slot_type: str
    is_available: bool


class SpecialistLeaveCreate(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(..., min_length=3, max_length=240)

    @model_validator(mode="after")
    def _validate_dates(self) -> "SpecialistLeaveCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class SpecialistLeaveRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    specialist_id: int
    start_date: date
    end_date: date
    reason: str
    status: str
    created_at: datetime


class SpecialistCreate(BaseModel):
    user_id: int
    specialty_name: str = Field(..., min_length=2, max_length=80)
    license_number: str | None = Field(default=None, max_length=64)
    qualifications: str | None = Field(default=None, max_length=240)
    years_experience: int = Field(default=0, ge=0, le=80)
    affiliations: list[str] = Field(default_factory=list, max_length=20)
    service_capabilities: list[str] = Field(default_factory=list, max_length=30)
    working_hours_summary: str | None = Field(default=None, max_length=160)
    max_daily_cases: int = Field(default=20, ge=1, le=200)
    max_active_cases: int = Field(default=10, ge=1, le=100)
    is_accepting_cases: bool = True
    is_active: bool = True


class SpecialistUpdate(BaseModel):
    specialty_name: str | None = Field(default=None, min_length=2, max_length=80)
    license_number: str | None = Field(default=None, max_length=64)
    qualifications: str | None = Field(default=None, max_length=240)
    years_experience: int | None = Field(default=None, ge=0, le=80)
    affiliations: list[str] | None = Field(default=None, max_length=20)
    service_capabilities: list[str] | None = Field(default=None, max_length=30)
    working_hours_summary: str | None = Field(default=None, max_length=160)
    max_daily_cases: int | None = Field(default=None, ge=1, le=200)
    max_active_cases: int | None = Field(default=None, ge=1, le=100)
    is_accepting_cases: bool | None = None
    is_active: bool | None = None


class SpecialistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    user_id: int
    user_full_name: str
    user_email: str
    specialty_id: int
    specialty_name: str
    specialty_code: str
    license_number: str | None
    qualifications: str | None
    years_experience: int
    affiliations: list[str]
    service_capabilities: list[str]
    working_hours_summary: str | None
    max_daily_cases: int
    max_active_cases: int
    active_workload: int
    is_accepting_cases: bool
    is_active: bool
    on_leave_today: bool
    availabilities: list[SpecialistAvailabilityRead] = Field(default_factory=list)
    leaves: list[SpecialistLeaveRead] = Field(default_factory=list)


class ClinicRoutingPolicyUpdate(BaseModel):
    auto_assign_enabled: bool
    allow_cross_clinic_routing: bool = False
    default_max_active_cases: int = Field(default=10, ge=1, le=100)


class ClinicRoutingPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    clinic_id: int
    auto_assign_enabled: bool
    allow_cross_clinic_routing: bool
    default_max_active_cases: int
    updated_at: datetime


class RoutingCandidateRead(BaseModel):
    specialist_id: int
    user_id: int
    clinic_id: int
    full_name: str
    specialty_name: str
    qualifications: str | None
    years_experience: int
    active_workload: int
    max_active_cases: int
    score: float
    explanation: str
    is_cross_clinic: bool = False


class ExcludedCandidateRead(BaseModel):
    specialist_id: int
    full_name: str
    specialty_name: str
    reasons: list[str]


class RoutingRecommendationResponse(BaseModel):
    patient_case_id: int
    case_number: str
    case_priority: str
    recommended_specialty: str
    auto_assign_enabled: bool
    requires_human_confirmation: bool
    emergency_instructions: str | None = None
    monitoring_warning: str | None = None
    eligible_candidates: list[RoutingCandidateRead]
    excluded_candidates: list[ExcludedCandidateRead]


class ManualAssignRequest(BaseModel):
    specialist_id: int
    notes: str | None = Field(default=None, max_length=1000)


class AssignmentActionReasonRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class ReassignCaseRequest(BaseModel):
    new_specialist_id: int
    reason: str = Field(..., min_length=5, max_length=1000)


class EscalateAssignmentRequest(BaseModel):
    new_priority: PriorityLevel = "CRITICAL"
    target_specialist_id: int | None = None
    reason: str = Field(..., min_length=5, max_length=1000)


class CaseAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_case_id: int
    case_number: str | None = None
    patient_id: int | None = None
    chief_complaint: str | None = None
    assessment_id: int | None
    specialist_id: int
    specialist_name: str | None = None
    specialty_name: str | None = None
    assigned_by_id: int | None
    assignment_mode: str
    case_priority: str
    status: str
    is_active: bool
    routing_explanation: str | None
    notes: str | None
    rejection_reason: str | None
    unassigned_reason: str | None
    escalated_reason: str | None
    emergency_instructions: str | None = None
    monitoring_warning: str | None = None
    assigned_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class RouteCaseResponse(BaseModel):
    assignment_created: bool
    requires_human_confirmation: bool
    assignment: CaseAssignmentRead | None = None
    recommendations: RoutingRecommendationResponse


class PatientCaseSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    case_number: str
    chief_complaint: str
    status: str
    created_at: datetime
