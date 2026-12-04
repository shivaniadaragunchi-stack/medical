from fastapi import APIRouter, Depends, status

from app.deps import (
    get_auth_service,
    get_clinic_repository,
    get_current_user,
    get_rbac_repository,
)
from app.models.clinic import User
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.rbac_repository import RbacRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    ClinicOut,
    ClinicRegisterRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    PatientSelfRegisterRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register-clinic",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_clinic(
    payload: ClinicRegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Onboard a new clinic tenant with an initial clinic administrator."""
    return auth_service.register_clinic(payload)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_patient_user(
    payload: PatientSelfRegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Clinic-specific patient portal self-registration."""
    return auth_service.register_patient_user(payload)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate a user within their specific clinic tenant."""
    return auth_service.login(payload)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    payload: RefreshTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Rotate a valid refresh token and return a new access + refresh token pair."""
    return auth_service.refresh_session(payload)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest | None = None,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    """Revoke current session tokens and increment token_version."""
    auth_service.logout(current_user, payload or LogoutRequest())


@router.post("/change-password", response_model=TokenResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Change the authenticated user's password and rotate active sessions."""
    return auth_service.change_password(current_user, payload)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> ForgotPasswordResponse:
    """Initiate a time-limited password reset workflow for a clinic account."""
    return auth_service.forgot_password(payload)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    payload: ResetPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    """Complete a password reset using a valid one-time reset token."""
    auth_service.reset_password(payload)


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    rbac_repo: RbacRepository = Depends(get_rbac_repository),
) -> dict[str, object]:
    """Return the authenticated user, active clinic tenant, and RBAC permissions."""
    clinic = clinic_repo.get_clinic_by_id(current_user.clinic_id)
    perms = sorted(
        rbac_repo.get_permissions_for_role(
            current_user.clinic_id, current_user.role_id, current_user.role
        )
    )
    return {
        "user": UserOut.model_validate(current_user),
        "clinic": ClinicOut.model_validate(clinic),
        "permissions": perms,
    }
