from fastapi import APIRouter, Depends, Query, status

from app.deps import get_specialist_service, require_permission
from app.models.clinic import User
from app.schemas.routing import (
    ClinicRoutingPolicyRead,
    ClinicRoutingPolicyUpdate,
    SpecialistAvailabilityCreate,
    SpecialistAvailabilityRead,
    SpecialistCreate,
    SpecialistLeaveCreate,
    SpecialistLeaveRead,
    SpecialistRead,
    SpecialistUpdate,
)
from app.services.specialist_service import SpecialistService

router = APIRouter(prefix="/specialists", tags=["specialists"])


@router.get("", response_model=list[SpecialistRead])
def list_specialists(
    q: str | None = Query(default=None),
    specialty_code: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    is_accepting_cases: bool | None = Query(default=None),
    available_only: bool = Query(default=False),
    current_user: User = Depends(require_permission("users:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> list[SpecialistRead]:
    """List and search clinic specialists with live workload & availability status."""
    return service.list_specialists(
        current_user,
        q=q,
        specialty_code=specialty_code,
        is_active=is_active,
        is_accepting_cases=is_accepting_cases,
        available_only=available_only,
    )


@router.get("/me", response_model=SpecialistRead)
def get_my_specialist_profile(
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistRead:
    """Return the authenticated specialist's profile, schedule, and active workload."""
    return service.get_my_specialist_profile(current_user)


@router.get("/policy/routing", response_model=ClinicRoutingPolicyRead)
def get_clinic_routing_policy(
    current_user: User = Depends(require_permission("users:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> ClinicRoutingPolicyRead:
    """Retrieve the active clinic routing policy (auto-assign vs human confirmation)."""
    return ClinicRoutingPolicyRead.model_validate(
        service.get_routing_policy(current_user)
    )


@router.put("/policy/routing", response_model=ClinicRoutingPolicyRead)
def update_clinic_routing_policy(
    payload: ClinicRoutingPolicyUpdate,
    current_user: User = Depends(require_permission("users:manage")),
    service: SpecialistService = Depends(get_specialist_service),
) -> ClinicRoutingPolicyRead:
    """Update clinic routing policy (CLINIC_ADMIN only)."""
    return ClinicRoutingPolicyRead.model_validate(
        service.update_routing_policy(current_user, payload)
    )


@router.post("", response_model=SpecialistRead, status_code=status.HTTP_201_CREATED)
def create_specialist(
    payload: SpecialistCreate,
    current_user: User = Depends(require_permission("users:manage")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistRead:
    """Create a specialist profile for a clinic SPECIALIST or DOCTOR user."""
    return service.create_specialist(current_user, payload)


@router.get("/{specialist_id}", response_model=SpecialistRead)
def get_specialist(
    specialist_id: int,
    current_user: User = Depends(require_permission("users:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistRead:
    """Get detailed specialist profile, schedule, leaves, and workload."""
    return service.get_specialist(current_user, specialist_id)


@router.patch("/{specialist_id}", response_model=SpecialistRead)
def update_specialist(
    specialist_id: int,
    payload: SpecialistUpdate,
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistRead:
    """Update specialist profile (CLINIC_ADMIN or self for permitted profile fields)."""
    return service.update_specialist(current_user, specialist_id, payload)


@router.post(
    "/{specialist_id}/availability",
    response_model=SpecialistAvailabilityRead,
    status_code=status.HTTP_201_CREATED,
)
def add_specialist_availability(
    specialist_id: int,
    payload: SpecialistAvailabilityCreate,
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistAvailabilityRead:
    """Add a weekly availability schedule window."""
    return service.add_availability(current_user, specialist_id, payload)


@router.delete(
    "/{specialist_id}/availability/{slot_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_specialist_availability(
    specialist_id: int,
    slot_id: int,
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> None:
    """Remove an availability schedule window."""
    service.delete_availability(current_user, specialist_id, slot_id)


@router.post(
    "/{specialist_id}/leaves",
    response_model=SpecialistLeaveRead,
    status_code=status.HTTP_201_CREATED,
)
def schedule_specialist_leave(
    specialist_id: int,
    payload: SpecialistLeaveCreate,
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistLeaveRead:
    """Schedule a leave period excluding the specialist from routing during those dates."""
    return service.add_leave(current_user, specialist_id, payload)


@router.post(
    "/{specialist_id}/leaves/{leave_id}/cancel",
    response_model=SpecialistLeaveRead,
)
def cancel_specialist_leave(
    specialist_id: int,
    leave_id: int,
    current_user: User = Depends(require_permission("triage:read")),
    service: SpecialistService = Depends(get_specialist_service),
) -> SpecialistLeaveRead:
    """Cancel a scheduled specialist leave period."""
    return service.cancel_leave(current_user, specialist_id, leave_id)
