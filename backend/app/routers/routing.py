from fastapi import APIRouter, Depends, Query, status

from app.deps import get_routing_service, require_permission
from app.models.clinic import User
from app.schemas.routing import (
    AssignmentActionReasonRequest,
    CaseAssignmentRead,
    EscalateAssignmentRequest,
    ManualAssignRequest,
    PatientCaseSummaryRead,
    ReassignCaseRequest,
    RouteCaseResponse,
    RoutingRecommendationResponse,
)
from app.services.routing_service import RoutingService

router = APIRouter(prefix="/routing", tags=["case-routing"])


@router.get("/cases", response_model=list[PatientCaseSummaryRead])
def list_routable_cases(
    current_user: User = Depends(require_permission("triage:read")),
    service: RoutingService = Depends(get_routing_service),
) -> list[PatientCaseSummaryRead]:
    """List clinic patient cases available for specialist routing."""
    return service.list_cases(current_user)


@router.get(
    "/cases/{patient_case_id}/recommendations",
    response_model=RoutingRecommendationResponse,
)
def get_routing_recommendations(
    patient_case_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> RoutingRecommendationResponse:
    """Compute eligible and excluded specialists with clear explanations."""
    return service.recommend_specialists(current_user, patient_case_id)


@router.post(
    "/cases/{patient_case_id}/route",
    response_model=RouteCaseResponse,
)
def route_case_by_policy(
    patient_case_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> RouteCaseResponse:
    """Auto-assign if clinic policy allows, otherwise require human confirmation."""
    return service.route_case(current_user, patient_case_id)


@router.post(
    "/cases/{patient_case_id}/assign",
    response_model=CaseAssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
def assign_case_manually(
    patient_case_id: int,
    payload: ManualAssignRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Manually assign a case to an eligible clinic specialist."""
    return service.assign_manual(current_user, patient_case_id, payload)


@router.get("/assignments", response_model=list[CaseAssignmentRead])
def list_case_assignments(
    specialist_id: int | None = Query(default=None),
    my_cases: bool = Query(default=False),
    status_filter: str | None = Query(default=None, alias="status"),
    active_only: bool = Query(default=False),
    current_user: User = Depends(require_permission("triage:read")),
    service: RoutingService = Depends(get_routing_service),
) -> list[CaseAssignmentRead]:
    """List active and historical case assignments sorted by priority."""
    return service.list_assignments(
        current_user,
        specialist_id=specialist_id,
        my_cases=my_cases,
        status_filter=status_filter,
        active_only=active_only,
    )


@router.post(
    "/assignments/{assignment_id}/accept",
    response_model=CaseAssignmentRead,
)
def accept_case_assignment(
    assignment_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Specialist accepts an active case assignment."""
    return service.accept_assignment(current_user, assignment_id)


@router.post(
    "/assignments/{assignment_id}/reject",
    response_model=CaseAssignmentRead,
)
def reject_case_assignment(
    assignment_id: int,
    payload: AssignmentActionReasonRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Specialist rejects an assignment with mandatory reason."""
    return service.reject_assignment(current_user, assignment_id, payload)


@router.post(
    "/assignments/{assignment_id}/reassign",
    response_model=CaseAssignmentRead,
)
def reassign_case_assignment(
    assignment_id: int,
    payload: ReassignCaseRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Reassign an active case to a different eligible specialist."""
    return service.reassign_assignment(current_user, assignment_id, payload)


@router.post(
    "/assignments/{assignment_id}/escalate",
    response_model=CaseAssignmentRead,
)
def escalate_case_assignment(
    assignment_id: int,
    payload: EscalateAssignmentRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Escalate an active case assignment priority and/or target specialist."""
    return service.escalate_assignment(current_user, assignment_id, payload)


@router.post(
    "/assignments/{assignment_id}/unassign",
    response_model=CaseAssignmentRead,
)
def unassign_case_assignment(
    assignment_id: int,
    payload: AssignmentActionReasonRequest,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Unassign an active case assignment with mandatory reason."""
    return service.unassign_assignment(current_user, assignment_id, payload)


@router.post(
    "/assignments/{assignment_id}/complete",
    response_model=CaseAssignmentRead,
)
def complete_case_assignment(
    assignment_id: int,
    current_user: User = Depends(require_permission("triage:assign")),
    service: RoutingService = Depends(get_routing_service),
) -> CaseAssignmentRead:
    """Mark an active case assignment completed and release specialist capacity."""
    return service.complete_assignment(current_user, assignment_id)
