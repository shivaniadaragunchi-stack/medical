from fastapi import APIRouter, Depends, Query, status

from app.deps import get_cds_service, require_permission
from app.models.clinic import User
from app.schemas.cds import (
    CdsEvaluateRequest,
    TriageAssessmentRead,
    TriageReviewRequest,
    TriageRuleCreate,
    TriageRuleRead,
    TriageRuleRollbackRequest,
)
from app.services.cds_service import CdsService

router = APIRouter(prefix="/cds", tags=["clinical-decision-support"])


@router.get("/rules", response_model=list[TriageRuleRead])
def list_clinical_rules(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permission("triage:read")),
    service: CdsService = Depends(get_cds_service),
) -> list[TriageRuleRead]:
    """List clinic-scoped CDS triage rules and their governance lifecycle states."""
    return [
        TriageRuleRead.model_validate(r)
        for r in service.list_rules(current_user, status_filter=status_filter)
    ]


@router.post(
    "/rules",
    response_model=TriageRuleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_clinical_rule_draft(
    payload: TriageRuleCreate,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Create a new versioned draft clinical triage rule."""
    return TriageRuleRead.model_validate(
        service.create_rule_draft(current_user, payload)
    )


@router.post("/rules/{rule_id}/submit-review", response_model=TriageRuleRead)
def submit_rule_for_review(
    rule_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Move a draft clinical rule into medical_review status."""
    return TriageRuleRead.model_validate(
        service.submit_rule_for_review(current_user, rule_id)
    )


@router.post("/rules/{rule_id}/approve", response_model=TriageRuleRead)
def approve_clinical_rule(
    rule_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Approve a clinical rule (qualified DOCTOR or SPECIALIST only)."""
    return TriageRuleRead.model_validate(
        service.approve_rule(current_user, rule_id)
    )


@router.post("/rules/{rule_id}/activate", response_model=TriageRuleRead)
def activate_clinical_rule(
    rule_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Activate an approved clinical rule version (qualified DOCTOR or SPECIALIST only)."""
    return TriageRuleRead.model_validate(
        service.activate_rule(current_user, rule_id)
    )


@router.post("/rules/{rule_id}/retire", response_model=TriageRuleRead)
def retire_clinical_rule(
    rule_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Retire an active clinical rule."""
    return TriageRuleRead.model_validate(
        service.retire_rule(current_user, rule_id)
    )


@router.post("/rules/{rule_id}/rollback", response_model=TriageRuleRead)
def rollback_clinical_rule(
    rule_id: int,
    payload: TriageRuleRollbackRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageRuleRead:
    """Roll back a clinical rule version and reactivate its prior approved parent if valid."""
    return TriageRuleRead.model_validate(
        service.rollback_rule(current_user, rule_id, payload)
    )


@router.get("/assessments", response_model=list[TriageAssessmentRead])
def list_cds_assessments(
    priority: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    patient_id: int | None = Query(default=None),
    current_user: User = Depends(require_permission("triage:read")),
    service: CdsService = Depends(get_cds_service),
) -> list[TriageAssessmentRead]:
    """List immutable timestamped CDS triage assessments and clinician decisions."""
    return [
        TriageAssessmentRead.model_validate(a)
        for a in service.list_assessments(
            current_user,
            priority=priority,
            review_status=review_status,
            patient_id=patient_id,
        )
    ]


@router.post(
    "/evaluate",
    response_model=TriageAssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def evaluate_cds_triage(
    payload: CdsEvaluateRequest,
    current_user: User = Depends(require_permission("triage:write")),
    service: CdsService = Depends(get_cds_service),
) -> TriageAssessmentRead:
    """Evaluate symptoms, vitals, medical history, and observations using governed CDS rules."""
    return TriageAssessmentRead.model_validate(
        service.evaluate_triage(current_user, payload)
    )


@router.post(
    "/assessments/{assessment_id}/review",
    response_model=TriageAssessmentRead,
)
def review_cds_assessment(
    assessment_id: int,
    payload: TriageReviewRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: CdsService = Depends(get_cds_service),
) -> TriageAssessmentRead:
    """Confirm, override, or escalate a CDS triage priority with mandatory reason and audit trail."""
    return TriageAssessmentRead.model_validate(
        service.review_assessment(current_user, assessment_id, payload)
    )
