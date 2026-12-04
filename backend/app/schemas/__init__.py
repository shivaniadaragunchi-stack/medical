from app.schemas.auth import (
    ClinicCreateUserRequest,
    ClinicOut,
    ClinicRegisterRequest,
    LoginRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.consultation import (
    ConsultationCreate,
    ConsultationMessageCreate,
    ConsultationMessageRead,
    ConsultationRead,
    ConsultationStatusUpdate,
)
from app.schemas.document import DiagnosticDocumentRead
from app.schemas.health import HealthResponse, ServiceHealth
from app.schemas.patient import PatientCreate, PatientRead, PatientUpdate
from app.schemas.triage import TriageCaseCreate, TriageCaseRead, TriageCaseUpdate, VitalsInput

__all__ = [
    "ClinicCreateUserRequest",
    "ClinicOut",
    "ClinicRegisterRequest",
    "LoginRequest",
    "TokenResponse",
    "UserOut",
    "ConsultationCreate",
    "ConsultationMessageCreate",
    "ConsultationMessageRead",
    "ConsultationRead",
    "ConsultationStatusUpdate",
    "DiagnosticDocumentRead",
    "HealthResponse",
    "ServiceHealth",
    "PatientCreate",
    "PatientRead",
    "PatientUpdate",
    "TriageCaseCreate",
    "TriageCaseRead",
    "TriageCaseUpdate",
    "VitalsInput",
]
