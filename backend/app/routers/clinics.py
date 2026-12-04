from fastapi import APIRouter, Depends, Query, status

from app.core.security import UserRole
from app.deps import get_auth_service, require_permission, require_roles
from app.models.clinic import User
from app.schemas.auth import (
    ClinicCreateUserRequest,
    UserOut,
    UserRoleUpdateRequest,
    UserStatusUpdateRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/clinics", tags=["clinics"])


@router.get("/users", response_model=list[UserOut])
def list_clinic_users(
    role: str | None = Query(default=None),
    current_user: User = Depends(require_permission("users:read")),
    auth_service: AuthService = Depends(get_auth_service),
) -> list[UserOut]:
    """List users belonging strictly to the caller's clinic tenant."""
    return auth_service.list_clinic_users(current_user.clinic_id, role=role)


@router.post(
    "/users", response_model=UserOut, status_code=status.HTTP_201_CREATED
)
def create_clinic_user(
    payload: ClinicCreateUserRequest,
    current_user: User = Depends(
        require_roles(UserRole.CLINIC_ADMIN, UserRole.SUPER_ADMIN)
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Create a staff or patient portal account within the admin's clinic."""
    return auth_service.create_clinic_user(
        current_user.clinic_id,
        payload,
        allow_super_admin=(current_user.role == UserRole.SUPER_ADMIN.value),
        actor=current_user,
    )


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_clinic_user_status(
    user_id: int,
    payload: UserStatusUpdateRequest,
    current_user: User = Depends(
        require_roles(UserRole.CLINIC_ADMIN, UserRole.SUPER_ADMIN)
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Activate or suspend a user account within the caller's clinic."""
    return auth_service.set_user_status(
        clinic_id=current_user.clinic_id,
        target_user_id=user_id,
        is_active=payload.is_active,
        actor=current_user,
    )


@router.patch("/users/{user_id}/role", response_model=UserOut)
def assign_clinic_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    current_user: User = Depends(
        require_roles(UserRole.CLINIC_ADMIN, UserRole.SUPER_ADMIN)
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Assign a new role (and optional specialty) to a user in the caller's clinic."""
    return auth_service.assign_user_role(
        clinic_id=current_user.clinic_id,
        target_user_id=user_id,
        payload=payload,
        actor=current_user,
    )
