from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.triage import VitalsInput

PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
RuleStatus = Literal[
    "draft", "medical_review", "approved", "active", "retired", "rolled_back"
]
ReviewAction = Literal["confirm", "override", "escalate"]

_RECOGNIZED_CONDITION_KEYS: frozenset[str] = frozenset(
    {
        "match_mode",
        "spo2_lt",
        "bp_systolic_gte",
        "bp_systolic_lt",
        "heart_rate_gte",
        "heart_rate_lte",
        "temperature_c_gte",
        "respiratory_rate_gte",
        "blood_glucose_mg_dl_gte",
        "blood_glucose_mg_dl_lt",
        "pain_score_gte",
        "any_symptom_keywords",
        "any_history_keywords",
    }
)


class TriageRuleCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(..., min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    clinical_source: str = Field(
        default="Clinic Clinical Governance Committee",
        min_length=3,
        max_length=200,
    )
    is_unvalidated: bool = False
    condition_json: dict[str, object]
    priority_delta: int = Field(default=20, ge=0, le=100)
    target_acuity: PriorityLevel
    recommended_specialty: str = Field(
        default="General Practice", min_length=2, max_length=80
    )
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_condition_json(self) -> "TriageRuleCreate":
        keys = set(self.condition_json.keys())
        unknown = keys - _RECOGNIZED_CONDITION_KEYS
        if unknown:
            raise ValueError(
                f"Unrecognized rule condition keys: {', '.join(sorted(unknown))}"
            )
        criteria_keys = keys - {"match_mode"}
        if not criteria_keys:
            raise ValueError(
                "condition_json must include at least one clinical evaluation criterion"
            )
        return self


class TriageRuleRollbackRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class TriageRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    code: str
    version: int
    parent_rule_id: int | None
    name: str
    description: str | None
    clinical_source: str
    is_unvalidated: bool
    status: str
    condition_json: dict[str, object]
    priority_delta: int
    target_acuity: str
    recommended_specialty: str
    is_active: bool
    created_by_id: int | None
    reviewed_by_id: int | None
    approved_by_id: int | None
    approved_at: datetime | None
    activated_at: datetime | None
    expires_at: datetime | None
    retired_at: datetime | None
    rollback_reason: str | None
    created_at: datetime


class CdsEvaluateRequest(BaseModel):
    patient_id: int
    patient_case_id: int | None = None
    vital_sign_id: int | None = None
    chief_complaint: str = Field(..., min_length=3, max_length=240)
    symptoms: list[str] = Field(default_factory=list, max_length=30)
    vitals: VitalsInput | None = None
    respiratory_rate: int | None = Field(default=None, ge=4, le=70)
    blood_glucose_mg_dl: float | None = Field(default=None, ge=20.0, le=1000.0)
    clinician_observations: str | None = Field(default=None, max_length=2000)
    pain_score: int = Field(default=0, ge=0, le=10)
    duration_hours: int = Field(default=1, ge=0, le=8760)


class TriageDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    assessment_id: int
    reviewer_id: int
    reviewer_role: str
    action: str
    previous_priority: str
    new_priority: str
    reason: str
    acknowledged_critical_alert: bool
    created_at: datetime


class TriageReviewRequest(BaseModel):
    action: ReviewAction
    new_priority: PriorityLevel | None = None
    reason: str = Field(..., min_length=5, max_length=1000)
    acknowledge_critical_alert: bool = False


class TriageAssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    patient_case_id: int
    assessed_by_id: int | None
    matched_rule_ids: list[int]
    triggered_rules_detail: list[dict[str, object]]
    suggested_priority: str
    final_priority: str
    review_status: str
    requires_manual_triage: bool
    has_critical_alert: bool
    missing_data_flags: list[str]
    data_reliability_warnings: list[str]
    clinician_observations: str | None
    emergency_instructions: str | None
    acuity_level: str
    priority_score: int
    recommended_specialty: str
    red_flags: list[str]
    routing_rationale: str
    decision_support_disclaimer: str
    created_at: datetime
    decisions: list[TriageDecisionRead] = Field(default_factory=list)
