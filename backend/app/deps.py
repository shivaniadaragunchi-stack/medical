from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import UserRole, decode_access_token
from app.db.session import get_db
from app.models.clinic import User
from app.repositories.auth_token_repository import (
    PasswordResetRepository,
    RefreshTokenRepository,
)
from app.repositories.cds_repository import CdsRepository
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import (
    ClinicalCaseRepository,
    MedicalHistoryRepository,
    PatientConsentRepository,
    SpecialistRepository,
)
from app.repositories.consultation_repository import ConsultationRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.governance_repository import (
    AuditLogRepository,
    CrossClinicShareRepository,
    NotificationRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.repositories.rbac_repository import RbacRepository
from app.repositories.routing_repository import RoutingRepository
from app.repositories.triage_repository import TriageRepository
from app.repositories.vital_repository import VitalSignRepository
from app.services.auth_service import AuthService
from app.services.cds_service import CdsService
from app.services.consultation_service import ConsultationService
from app.services.document_service import DocumentService
from app.services.health_service import HealthService
from app.services.malware_scanner import DefaultMalwareScanner, MalwareScanner
from app.services.patient_service import PatientService
from app.services.routing_service import RoutingService
from app.services.share_service import CrossClinicShareService
from app.services.specialist_service import SpecialistService
from app.services.storage import StorageService
from app.services.triage_service import TriageService
from app.services.vital_service import VitalSignService

_bearer_scheme = HTTPBearer(auto_error=False)


def get_clinic_repository(db: Session = Depends(get_db)) -> ClinicRepository:
    return ClinicRepository(db)


def get_rbac_repository(db: Session = Depends(get_db)) -> RbacRepository:
    return RbacRepository(db)


def get_patient_repository(db: Session = Depends(get_db)) -> PatientRepository:
    return PatientRepository(db)


def get_consent_repository(
    db: Session = Depends(get_db),
) -> PatientConsentRepository:
    return PatientConsentRepository(db)


def get_history_repository(
    db: Session = Depends(get_db),
) -> MedicalHistoryRepository:
    return MedicalHistoryRepository(db)


def get_specialist_repository(
    db: Session = Depends(get_db),
) -> SpecialistRepository:
    return SpecialistRepository(db)


def get_case_repository(
    db: Session = Depends(get_db),
) -> ClinicalCaseRepository:
    return ClinicalCaseRepository(db)


def get_triage_repository(db: Session = Depends(get_db)) -> TriageRepository:
    return TriageRepository(db)


def get_document_repository(
    db: Session = Depends(get_db),
) -> DocumentRepository:
    return DocumentRepository(db)


def get_consultation_repository(
    db: Session = Depends(get_db),
) -> ConsultationRepository:
    return ConsultationRepository(db)


def get_share_repository(
    db: Session = Depends(get_db),
) -> CrossClinicShareRepository:
    return CrossClinicShareRepository(db)


def get_audit_repository(db: Session = Depends(get_db)) -> AuditLogRepository:
    return AuditLogRepository(db)


def get_notification_repository(
    db: Session = Depends(get_db),
) -> NotificationRepository:
    return NotificationRepository(db)


def get_storage_service() -> StorageService:
    return StorageService()


def get_malware_scanner() -> MalwareScanner:
    return DefaultMalwareScanner()


def get_vital_repository(db: Session = Depends(get_db)) -> VitalSignRepository:
    return VitalSignRepository(db)


def get_cds_repository(db: Session = Depends(get_db)) -> CdsRepository:
    return CdsRepository(db)


def get_cds_service(
    cds_repo: CdsRepository = Depends(get_cds_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    case_repo: ClinicalCaseRepository = Depends(get_case_repository),
    vital_repo: VitalSignRepository = Depends(get_vital_repository),
    history_repo: MedicalHistoryRepository = Depends(get_history_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    notif_repo: NotificationRepository = Depends(get_notification_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> CdsService:
    return CdsService(
        cds_repo,
        patient_repo,
        case_repo,
        vital_repo,
        history_repo,
        clinic_repo,
        notif_repo,
        audit_repo,
    )


def get_routing_repository(db: Session = Depends(get_db)) -> RoutingRepository:
    return RoutingRepository(db)


def get_specialist_service(
    routing_repo: RoutingRepository = Depends(get_routing_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> SpecialistService:
    return SpecialistService(routing_repo, clinic_repo, audit_repo)


def get_routing_service(
    routing_repo: RoutingRepository = Depends(get_routing_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    consent_repo: PatientConsentRepository = Depends(get_consent_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    notif_repo: NotificationRepository = Depends(get_notification_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> RoutingService:
    return RoutingService(
        routing_repo,
        patient_repo,
        consent_repo,
        clinic_repo,
        notif_repo,
        audit_repo,
    )


def get_vital_service(
    vital_repo: VitalSignRepository = Depends(get_vital_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    case_repo: ClinicalCaseRepository = Depends(get_case_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> VitalSignService:
    return VitalSignService(vital_repo, patient_repo, case_repo, audit_repo)


def get_refresh_token_repository(
    db: Session = Depends(get_db),
) -> RefreshTokenRepository:
    return RefreshTokenRepository(db)


def get_password_reset_repository(
    db: Session = Depends(get_db),
) -> PasswordResetRepository:
    return PasswordResetRepository(db)


def get_auth_service(
    repo: ClinicRepository = Depends(get_clinic_repository),
    rbac_repo: RbacRepository = Depends(get_rbac_repository),
    specialist_repo: SpecialistRepository = Depends(get_specialist_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
    refresh_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
    reset_repo: PasswordResetRepository = Depends(get_password_reset_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
) -> AuthService:
    return AuthService(
        repo,
        rbac_repo,
        specialist_repo,
        audit_repo,
        refresh_repo,
        reset_repo,
        patient_repo,
    )


def get_patient_service(
    repo: PatientRepository = Depends(get_patient_repository),
    consent_repo: PatientConsentRepository = Depends(get_consent_repository),
    history_repo: MedicalHistoryRepository = Depends(get_history_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
) -> PatientService:
    return PatientService(
        repo, consent_repo, history_repo, audit_repo, clinic_repo
    )


def get_triage_service(
    triage_repo: TriageRepository = Depends(get_triage_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    case_repo: ClinicalCaseRepository = Depends(get_case_repository),
    specialist_repo: SpecialistRepository = Depends(get_specialist_repository),
    notif_repo: NotificationRepository = Depends(get_notification_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> TriageService:
    return TriageService(
        triage_repo,
        patient_repo,
        clinic_repo,
        case_repo,
        specialist_repo,
        notif_repo,
        audit_repo,
    )


def get_document_service(
    doc_repo: DocumentRepository = Depends(get_document_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    triage_repo: TriageRepository = Depends(get_triage_repository),
    storage: StorageService = Depends(get_storage_service),
    consent_repo: PatientConsentRepository = Depends(get_consent_repository),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    scanner: MalwareScanner = Depends(get_malware_scanner),
) -> DocumentService:
    return DocumentService(
        doc_repo,
        patient_repo,
        triage_repo,
        storage,
        consent_repo,
        audit_repo,
        clinic_repo,
        scanner,
    )


def get_consultation_service(
    consult_repo: ConsultationRepository = Depends(get_consultation_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    triage_repo: TriageRepository = Depends(get_triage_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
) -> ConsultationService:
    return ConsultationService(
        consult_repo, patient_repo, triage_repo, clinic_repo
    )


def get_share_service(
    share_repo: CrossClinicShareRepository = Depends(get_share_repository),
    patient_repo: PatientRepository = Depends(get_patient_repository),
    consent_repo: PatientConsentRepository = Depends(get_consent_repository),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
    triage_repo: TriageRepository = Depends(get_triage_repository),
    doc_repo: DocumentRepository = Depends(get_document_repository),
    storage: StorageService = Depends(get_storage_service),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> CrossClinicShareService:
    return CrossClinicShareService(
        share_repo,
        patient_repo,
        consent_repo,
        clinic_repo,
        triage_repo,
        doc_repo,
        storage,
        audit_repo,
    )


def get_health_service(db: Session = Depends(get_db)) -> HealthService:
    return HealthService(db)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    x_clinic_slug: str | None = Header(default=None, alias="X-Clinic-Slug"),
    clinic_repo: ClinicRepository = Depends(get_clinic_repository),
) -> User:
    """Authenticate Bearer JWT and enforce strict tenant & token ownership checks."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    sub = payload.get("sub")
    clinic_id = payload.get("clinic_id")
    token_role = payload.get("role")
    token_version = payload.get("token_version", 1)

    if not isinstance(sub, str) or not isinstance(clinic_id, int):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing required tenant or user claims",
        )

    try:
        user_id = int(sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier in token",
        ) from exc

    clinic = clinic_repo.get_clinic_by_id(clinic_id)
    if clinic is None or not clinic.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clinic tenant is inactive or unknown",
        )

    if x_clinic_slug is not None and x_clinic_slug != clinic.slug:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant request rejected",
        )

    user = clinic_repo.get_user_by_id(clinic_id, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive in this clinic",
        )

    # Token ownership & revocation checks
    if user.clinic_id != clinic_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token tenant mismatch",
        )
    if token_role is not None and token_role != user.role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token role claim no longer matches user role",
        )
    if token_version != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Build a FastAPI dependency enforcing role-based access control."""
    allowed = {role.value for role in allowed_roles}

    def _guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this operation",
            )
        return current_user

    return _guard


def require_permission(permission_code: str) -> Callable[..., User]:
    """Build a FastAPI dependency enforcing normalized RBAC permissions."""

    def _guard(
        current_user: User = Depends(get_current_user),
        rbac_repo: RbacRepository = Depends(get_rbac_repository),
    ) -> User:
        perms = rbac_repo.get_permissions_for_role(
            current_user.clinic_id, current_user.role_id, current_user.role
        )
        if permission_code not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return current_user

    return _guard
