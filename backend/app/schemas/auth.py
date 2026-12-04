from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import UserRole, normalize_role


class ClinicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    contact_email: str
    is_active: bool
    created_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    email: str
    full_name: str
    role: str
    specialty: str | None
    is_active: bool
    created_at: datetime


class ClinicRegisterRequest(BaseModel):
    clinic_name: str = Field(..., min_length=2, max_length=160)
    clinic_slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    contact_email: str = Field(..., min_length=5, max_length=255)
    admin_full_name: str = Field(..., min_length=2, max_length=160)
    admin_email: str = Field(..., min_length=5, max_length=255)
    admin_password: str = Field(..., min_length=8, max_length=128)


class PatientSelfRegisterRequest(BaseModel):
    clinic_slug: str = Field(..., min_length=2, max_length=80)
    full_name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    date_of_birth: date
    sex: str = Field(default="unspecified", max_length=24)
    phone: str | None = Field(default=None, max_length=40)


class LoginRequest(BaseModel):
    clinic_slug: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=512)
    all_sessions: bool = False


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    clinic_slug: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=255)


class ForgotPasswordResponse(BaseModel):
    message: str
    dev_reset_token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=512)
    new_password: str = Field(..., min_length=8, max_length=128)


class ClinicCreateUserRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole
    specialty: str | None = Field(default=None, max_length=80)

    @field_validator("role", mode="before")
    @classmethod
    def _normalize_role(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_role(value)
        return value


class UserStatusUpdateRequest(BaseModel):
    is_active: bool


class UserRoleUpdateRequest(BaseModel):
    role: UserRole
    specialty: str | None = Field(default=None, max_length=80)

    @field_validator("role", mode="before")
    @classmethod
    def _normalize_role(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_role(value)
        return value


class ClinicStatusUpdateRequest(BaseModel):
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    expires_at: datetime
    user: UserOut
    clinic: ClinicOut
    permissions: list[str] = Field(default_factory=list)
