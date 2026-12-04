from fastapi import APIRouter, Depends, Query

from app.deps import (
    get_audit_repository,
    get_current_user,
    get_notification_repository,
    require_permission,
)
from app.models.clinic import User
from app.repositories.governance_repository import (
    AuditLogRepository,
    NotificationRepository,
)
from app.schemas.governance import AuditLogRead, NotificationRead

router = APIRouter(tags=["governance"])


@router.get("/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_permission("audit:read")),
    audit_repo: AuditLogRepository = Depends(get_audit_repository),
) -> list[AuditLogRead]:
    """List PHI-free security and cross-clinic access audit logs for this clinic."""
    return [
        AuditLogRead.model_validate(log)
        for log in audit_repo.list_by_clinic(current_user.clinic_id, limit=limit)
    ]


@router.get("/notifications", response_model=list[NotificationRead])
def list_notifications(
    current_user: User = Depends(get_current_user),
    notif_repo: NotificationRepository = Depends(get_notification_repository),
) -> list[NotificationRead]:
    """List tenant-scoped notifications for the authenticated user."""
    return [
        NotificationRead.model_validate(n)
        for n in notif_repo.list_for_user(current_user.clinic_id, current_user.id)
    ]
