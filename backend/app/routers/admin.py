from fastapi import APIRouter, Depends, status

from app.core.security import UserRole
from app.deps import get_auth_service, require_roles
from app.models.clinic import User
from app.schemas.auth import (
    ClinicCreateUserRequest,
    ClinicOut,
    ClinicStatusUpdateRequest,
    UserOut,
    UserRoleUpdateRequest,
    UserStatusUpdateRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/admin", tags=["platform-admin"])


@router.get("/clinics", response_model=list[ClinicOut])
def list_all_clinics(
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> list[ClinicOut]:
    """List all registered clinic tenants (SUPER_ADMIN only)."""
    return auth_service.list_all_clinics()


@router.patch("/clinics/{clinic_id}/status", response_model=ClinicOut)
def update_clinic_status(
    clinic_id: int,
    payload: ClinicStatusUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> ClinicOut:
    """Activate or suspend an entire clinic tenant (SUPER_ADMIN only)."""
    return auth_service.set_clinic_status(
        clinic_id, payload.is_active, actor=current_user
    )


@router.get("/clinics/{clinic_id}/users", response_model=list[UserOut])
def list_tenant_users(
    clinic_id: int,
    _current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> list[UserOut]:
    """List user accounts for a specific clinic (SUPER_ADMIN governance only)."""
    return auth_service.list_clinic_users(clinic_id)


@router.post(
    "/clinics/{clinic_id}/users",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
)
def provision_tenant_user(
    clinic_id: int,
    payload: ClinicCreateUserRequest,
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Provision a user (including CLINIC_ADMIN) inside any clinic (SUPER_ADMIN only)."""
    return auth_service.create_clinic_user(
        clinic_id,
        payload,
        allow_super_admin=True,
        actor=current_user,
    )


@router.patch(
    "/clinics/{clinic_id}/users/{user_id}/status",
    response_model=UserOut,
)
def set_tenant_user_status(
    clinic_id: int,
    user_id: int,
    payload: UserStatusUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Activate or suspend a user in any clinic (SUPER_ADMIN only)."""
    return auth_service.set_user_status(
        clinic_id=clinic_id,
        target_user_id=user_id,
        is_active=payload.is_active,
        actor=current_user,
    )


@router.patch(
    "/clinics/{clinic_id}/users/{user_id}/role",
    response_model=UserOut,
)
def set_tenant_user_role(
    clinic_id: int,
    user_id: int,
    payload: UserRoleUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserOut:
    """Assign role to a user in any clinic (SUPER_ADMIN only)."""
    return auth_service.assign_user_role(
        clinic_id=clinic_id,
        target_user_id=user_id,
        payload=payload,
        actor=current_user,
    )
