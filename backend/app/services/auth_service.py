import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.security import (
    UserRole,
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.models.clinic import Clinic, User
from app.repositories.auth_token_repository import (
    PasswordResetRepository,
    RefreshTokenRepository,
)
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import SpecialistRepository
from app.repositories.governance_repository import AuditLogRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.rbac_repository import RbacRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    ClinicCreateUserRequest,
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
    UserRoleUpdateRequest,
)


class AuthService:
    """Handles clinic onboarding, auth lifecycle, token rotation, RBAC, and account status."""

    def __init__(
        self,
        repository: ClinicRepository,
        rbac_repo: RbacRepository | None = None,
        specialist_repo: SpecialistRepository | None = None,
        audit_repo: AuditLogRepository | None = None,
        refresh_repo: RefreshTokenRepository | None = None,
        reset_repo: PasswordResetRepository | None = None,
        patient_repo: PatientRepository | None = None,
    ) -> None:
        self._repo = repository
        db = repository._db
        self._rbac = rbac_repo or RbacRepository(db)
        self._specialist_repo = specialist_repo or SpecialistRepository(db)
        self._audit = audit_repo or AuditLogRepository(db)
        self._refresh_repo = refresh_repo or RefreshTokenRepository(db)
        self._reset_repo = reset_repo or PasswordResetRepository(db)
        self._patient_repo = patient_repo or PatientRepository(db)

    def register_clinic(self, payload: ClinicRegisterRequest) -> TokenResponse:
        existing = self._repo.get_clinic_by_slug(payload.clinic_slug)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Clinic slug is already registered",
            )

        clinic = self._repo.create_clinic(
            name=payload.clinic_name,
            slug=payload.clinic_slug,
            contact_email=payload.contact_email,
        )
        roles = self._rbac.provision_clinic_roles(clinic.id)
        admin_role = roles[UserRole.CLINIC_ADMIN.value]

        admin = self._repo.create_user(
            clinic_id=clinic.id,
            email=payload.admin_email,
            full_name=payload.admin_full_name,
            hashed_password=hash_password(payload.admin_password),
            role=UserRole.CLINIC_ADMIN.value,
            role_id=admin_role.id,
            specialty="Administration",
        )
        self._audit.record(
            clinic_id=clinic.id,
            actor_user_id=admin.id,
            actor_role=admin.role,
            action="clinic_registered",
            resource_type="clinic",
            resource_id=clinic.id,
            metadata_json={"clinic_slug": clinic.slug},
        )
        return self._issue_session(admin, clinic)

    def register_patient_user(
        self, payload: PatientSelfRegisterRequest
    ) -> TokenResponse:
        """Clinic-specific patient portal self-registration."""
        clinic = self._repo.get_clinic_by_slug(payload.clinic_slug.strip().lower())
        if clinic is None or not clinic.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Clinic tenant not found or inactive",
            )
        existing = self._repo.get_user_by_email(clinic.id, payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists in this clinic",
            )

        roles = self._rbac.provision_clinic_roles(clinic.id)
        patient_role = roles[UserRole.PATIENT.value]
        user = self._repo.create_user(
            clinic_id=clinic.id,
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=UserRole.PATIENT.value,
            role_id=patient_role.id,
        )
        self._patient_repo.create(
            clinic_id=clinic.id,
            mrn=f"PT-{clinic.id}-{user.id:04d}",
            full_name=payload.full_name,
            date_of_birth=payload.date_of_birth,
            sex=payload.sex,
            phone=payload.phone,
            email=payload.email,
            consent_given=True,
            portal_user_id=user.id,
            created_by_id=user.id,
        )
        self._audit.record(
            clinic_id=clinic.id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="patient_user_registered",
            resource_type="user",
            resource_id=user.id,
        )
        return self._issue_session(user, clinic)

    def login(self, payload: LoginRequest) -> TokenResponse:
        clinic = self._repo.get_clinic_by_slug(payload.clinic_slug.strip().lower())
        if clinic is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid clinic or credentials",
            )
        if not clinic.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Clinic tenant is suspended",
            )

        user = self._repo.get_user_by_email(clinic.id, payload.email)
        if user is None or not verify_password(payload.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid clinic or credentials",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is suspended or inactive",
            )

        self._audit.record(
            clinic_id=clinic.id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="user_login",
            resource_type="user",
            resource_id=user.id,
        )
        return self._issue_session(user, clinic)

    def refresh_session(self, payload: RefreshTokenRequest) -> TokenResponse:
        token_hash = hash_opaque_token(payload.refresh_token)
        stored = self._refresh_repo.get_by_hash(token_hash)
        if stored is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            )

        if stored.revoked_at is not None:
            # Refresh token replay detected: revoke the whole token family
            self._refresh_repo.revoke_family(stored.family_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked",
            )

        now = datetime.now(timezone.utc)
        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            self._refresh_repo.revoke_token(stored)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired",
            )

        clinic = self._repo.get_clinic_by_id(stored.clinic_id)
        user = self._repo.get_user_by_id(stored.clinic_id, stored.user_id)
        if (
            clinic is None
            or not clinic.is_active
            or user is None
            or not user.is_active
        ):
            self._refresh_repo.revoke_family(stored.family_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account or clinic is inactive",
            )

        raw_new_refresh = generate_opaque_token()
        new_expires = now + timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
        new_row = self._refresh_repo.create(
            clinic_id=clinic.id,
            user_id=user.id,
            token_hash=hash_opaque_token(raw_new_refresh),
            family_id=stored.family_id,
            expires_at=new_expires,
        )
        self._refresh_repo.revoke_token(stored, replaced_by_id=new_row.id)
        return self._build_token_response(
            user, clinic, raw_refresh_token=raw_new_refresh
        )

    def logout(self, current_user: User, payload: LogoutRequest) -> None:
        if payload.all_sessions:
            self._refresh_repo.revoke_all_for_user(
                current_user.clinic_id, current_user.id
            )
            self._repo.revoke_user_tokens(current_user)
        else:
            if payload.refresh_token:
                stored = self._refresh_repo.get_by_hash(
                    hash_opaque_token(payload.refresh_token)
                )
                if (
                    stored is not None
                    and stored.user_id == current_user.id
                    and stored.clinic_id == current_user.clinic_id
                ):
                    self._refresh_repo.revoke_token(stored)
            self._repo.revoke_user_tokens(current_user)

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="user_logout",
            resource_type="user",
            resource_id=current_user.id,
        )

    def change_password(
        self, current_user: User, payload: ChangePasswordRequest
    ) -> TokenResponse:
        if not verify_password(
            payload.current_password, current_user.hashed_password
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )
        if payload.current_password == payload.new_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password must be different from current password",
            )

        updated_user = self._repo.update_user_password(
            current_user, hash_password(payload.new_password)
        )
        self._refresh_repo.revoke_all_for_user(
            updated_user.clinic_id, updated_user.id
        )
        clinic = self._repo.get_clinic_by_id(updated_user.clinic_id)
        assert clinic is not None

        self._audit.record(
            clinic_id=updated_user.clinic_id,
            actor_user_id=updated_user.id,
            actor_role=updated_user.role,
            action="password_changed",
            resource_type="user",
            resource_id=updated_user.id,
        )
        return self._issue_session(updated_user, clinic)

    def forgot_password(
        self, payload: ForgotPasswordRequest
    ) -> ForgotPasswordResponse:
        clinic = self._repo.get_clinic_by_slug(payload.clinic_slug.strip().lower())
        dev_token: str | None = None

        if clinic is not None and clinic.is_active:
            user = self._repo.get_user_by_email(clinic.id, payload.email)
            if user is not None and user.is_active:
                self._reset_repo.invalidate_for_user(clinic.id, user.id)
                raw_token = generate_opaque_token()
                expires_at = datetime.now(timezone.utc) + timedelta(
                    minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
                )
                self._reset_repo.create(
                    clinic_id=clinic.id,
                    user_id=user.id,
                    token_hash=hash_opaque_token(raw_token),
                    expires_at=expires_at,
                )
                self._audit.record(
                    clinic_id=clinic.id,
                    actor_user_id=user.id,
                    actor_role=user.role,
                    action="password_reset_requested",
                    resource_type="user",
                    resource_id=user.id,
                )
                if (
                    settings.APP_ENV.lower() == "development"
                    and settings.EXPOSE_DEV_RESET_TOKEN
                ):
                    dev_token = raw_token

        return ForgotPasswordResponse(
            message="If an active matching clinic account exists, a password reset link/token has been issued.",
            dev_reset_token=dev_token,
        )

    def reset_password(self, payload: ResetPasswordRequest) -> None:
        token_row = self._reset_repo.get_by_hash(hash_opaque_token(payload.token))
        if token_row is None or token_row.used_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or already used password reset token",
            )
        now = datetime.now(timezone.utc)
        expires_at = token_row.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset token has expired",
            )

        user = self._repo.get_user_by_id(token_row.clinic_id, token_row.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account is inactive or unavailable",
            )

        self._repo.update_user_password(user, hash_password(payload.new_password))
        self._reset_repo.mark_used(token_row)
        self._refresh_repo.revoke_all_for_user(user.clinic_id, user.id)
        self._audit.record(
            clinic_id=user.clinic_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="password_reset_completed",
            resource_type="user",
            resource_id=user.id,
        )

    def create_clinic_user(
        self,
        clinic_id: int,
        payload: ClinicCreateUserRequest,
        *,
        allow_super_admin: bool = False,
        actor: User | None = None,
    ) -> UserOut:
        if payload.role == UserRole.SUPER_ADMIN and not allow_super_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only SUPER_ADMIN can assign the SUPER_ADMIN role",
            )
        existing = self._repo.get_user_by_email(clinic_id, payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists in this clinic",
            )

        roles = self._rbac.provision_clinic_roles(clinic_id)
        role_obj = roles.get(payload.role.value)

        user = self._repo.create_user(
            clinic_id=clinic_id,
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=payload.role.value,
            role_id=role_obj.id if role_obj is not None else None,
            specialty=payload.specialty,
        )

        if payload.role in {UserRole.SPECIALIST, UserRole.DOCTOR}:
            spec_name = payload.specialty or "General Practice"
            spec_code = spec_name.lower().replace(" ", "_")
            specialty_row = self._specialist_repo.get_or_create_specialty(
                clinic_id, code=spec_code, name=spec_name
            )
            if (
                self._specialist_repo.get_specialist_by_user(clinic_id, user.id)
                is None
            ):
                self._specialist_repo.create_specialist(
                    clinic_id=clinic_id,
                    user_id=user.id,
                    specialty_id=specialty_row.id,
                )

        self._audit.record(
            clinic_id=clinic_id,
            actor_user_id=actor.id if actor else user.id,
            actor_role=actor.role if actor else user.role,
            action="user_provisioned",
            resource_type="user",
            resource_id=user.id,
            metadata_json={"assigned_role": user.role},
        )
        return UserOut.model_validate(user)

    def set_user_status(
        self,
        *,
        clinic_id: int,
        target_user_id: int,
        is_active: bool,
        actor: User,
    ) -> UserOut:
        if target_user_id == actor.id and not is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot suspend your own active session account",
            )
        user = self._repo.get_user_by_id(clinic_id, target_user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in this clinic",
            )
        if (
            user.role == UserRole.SUPER_ADMIN.value
            and actor.role != UserRole.SUPER_ADMIN.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only SUPER_ADMIN can suspend or activate SUPER_ADMIN accounts",
            )
        updated = self._repo.set_user_active(user, is_active)
        if not is_active:
            self._refresh_repo.revoke_all_for_user(clinic_id, user.id)
        self._audit.record(
            clinic_id=clinic_id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            action="user_activated" if is_active else "user_suspended",
            resource_type="user",
            resource_id=updated.id,
        )
        return UserOut.model_validate(updated)

    def assign_user_role(
        self,
        *,
        clinic_id: int,
        target_user_id: int,
        payload: UserRoleUpdateRequest,
        actor: User,
    ) -> UserOut:
        if (
            payload.role == UserRole.SUPER_ADMIN
            and actor.role != UserRole.SUPER_ADMIN.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only SUPER_ADMIN can assign SUPER_ADMIN role",
            )
        user = self._repo.get_user_by_id(clinic_id, target_user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in this clinic",
            )
        roles = self._rbac.provision_clinic_roles(clinic_id)
        role_obj = roles.get(payload.role.value)
        updated = self._repo.update_user_role(
            user,
            role=payload.role.value,
            role_id=role_obj.id if role_obj is not None else None,
            specialty=payload.specialty,
        )
        self._refresh_repo.revoke_all_for_user(clinic_id, user.id)

        if payload.role in {UserRole.SPECIALIST, UserRole.DOCTOR}:
            spec_name = payload.specialty or user.specialty or "General Practice"
            spec_code = spec_name.lower().replace(" ", "_")
            specialty_row = self._specialist_repo.get_or_create_specialty(
                clinic_id, code=spec_code, name=spec_name
            )
            if (
                self._specialist_repo.get_specialist_by_user(clinic_id, user.id)
                is None
            ):
                self._specialist_repo.create_specialist(
                    clinic_id=clinic_id,
                    user_id=user.id,
                    specialty_id=specialty_row.id,
                )

        self._audit.record(
            clinic_id=clinic_id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            action="user_role_assigned",
            resource_type="user",
            resource_id=updated.id,
            metadata_json={"new_role": updated.role},
        )
        return UserOut.model_validate(updated)

    def list_clinic_users(
        self, clinic_id: int, *, role: str | None = None
    ) -> list[UserOut]:
        return [
            UserOut.model_validate(u)
            for u in self._repo.list_users(clinic_id, role=role)
        ]

    def list_all_clinics(self) -> list[ClinicOut]:
        return [ClinicOut.model_validate(c) for c in self._repo.list_all_clinics()]

    def set_clinic_status(
        self, clinic_id: int, is_active: bool, actor: User
    ) -> ClinicOut:
        clinic = self._repo.get_clinic_by_id(clinic_id)
        if clinic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Clinic not found",
            )
        if clinic.id == actor.clinic_id and not is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot suspend the clinic housing your active SUPER_ADMIN session",
            )
        updated = self._repo.set_clinic_active(clinic, is_active)
        self._audit.record(
            clinic_id=clinic.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            action="clinic_activated" if is_active else "clinic_suspended",
            resource_type="clinic",
            resource_id=clinic.id,
        )
        return ClinicOut.model_validate(updated)

    def _issue_session(self, user: User, clinic: Clinic) -> TokenResponse:
        raw_refresh = generate_opaque_token()
        refresh_expires = datetime.now(timezone.utc) + timedelta(
            minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES
        )
        self._refresh_repo.create(
            clinic_id=clinic.id,
            user_id=user.id,
            token_hash=hash_opaque_token(raw_refresh),
            family_id=uuid.uuid4().hex,
            expires_at=refresh_expires,
        )
        return self._build_token_response(
            user, clinic, raw_refresh_token=raw_refresh
        )

    def _build_token_response(
        self, user: User, clinic: Clinic, *, raw_refresh_token: str
    ) -> TokenResponse:
        expires_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=expires_minutes
        )
        token = create_access_token(
            subject=str(user.id),
            clinic_id=clinic.id,
            role=user.role,
            token_version=user.token_version,
            extra_claims={"clinic_slug": clinic.slug},
        )
        perms = sorted(
            self._rbac.get_permissions_for_role(
                clinic.id, user.role_id, user.role
            )
        )
        return TokenResponse(
            access_token=token,
            refresh_token=raw_refresh_token,
            expires_in=expires_minutes * 60,
            expires_at=expires_at,
            user=UserOut.model_validate(user),
            clinic=ClinicOut.model_validate(clinic),
            permissions=perms,
        )
