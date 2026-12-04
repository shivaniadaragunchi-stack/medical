from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.governance import AuditLog, CrossClinicShare, Notification


class AuditLogRepository:
    """Tenant-scoped audit logging repository (stores only non-PHI metadata)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def record(
        self,
        *,
        clinic_id: int,
        actor_user_id: int | None,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: int | None = None,
        source_clinic_id: int | None = None,
        target_clinic_id: int | None = None,
        status: str = "success",
        metadata_json: dict[str, object] | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            clinic_id=clinic_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            source_clinic_id=source_clinic_id,
            target_clinic_id=target_clinic_id,
            status=status,
            metadata_json=metadata_json or {},
        )
        self._db.add(entry)
        self._db.commit()
        self._db.refresh(entry)
        return entry

    def list_by_clinic(
        self, clinic_id: int, *, limit: int = 100
    ) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.clinic_id == clinic_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all())


class NotificationRepository:
    """Tenant-scoped notification repository."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        clinic_id: int,
        recipient_user_id: int,
        notification_type: str,
        title: str,
        body: str,
        resource_type: str | None = None,
        resource_id: int | None = None,
    ) -> Notification:
        notif = Notification(
            clinic_id=clinic_id,
            recipient_user_id=recipient_user_id,
            notification_type=notification_type,
            title=title,
            body=body,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        self._db.add(notif)
        self._db.commit()
        self._db.refresh(notif)
        return notif

    def list_for_user(
        self, clinic_id: int, user_id: int
    ) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(
                Notification.clinic_id == clinic_id,
                Notification.recipient_user_id == user_id,
            )
            .order_by(Notification.created_at.desc())
        )
        return list(self._db.scalars(stmt).all())


class CrossClinicShareRepository:
    """Repository for explicit, consent-backed cross-clinic share grants."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, **kwargs: object) -> CrossClinicShare:
        share = CrossClinicShare(**kwargs)
        self._db.add(share)
        self._db.commit()
        self._db.refresh(share)
        return share

    def get_by_id(self, share_id: int) -> CrossClinicShare | None:
        return self._db.get(CrossClinicShare, share_id)

    def list_for_clinic(self, clinic_id: int) -> list[CrossClinicShare]:
        stmt = (
            select(CrossClinicShare)
            .where(
                or_(
                    CrossClinicShare.source_clinic_id == clinic_id,
                    CrossClinicShare.target_clinic_id == clinic_id,
                )
            )
            .order_by(CrossClinicShare.created_at.desc(), CrossClinicShare.id.desc())
        )
        return list(self._db.scalars(stmt).all())

    def get_active_share(
        self,
        *,
        source_clinic_id: int,
        target_clinic_id: int,
        patient_id: int,
        required_scope: str | None = None,
    ) -> CrossClinicShare | None:
        now = datetime.now(timezone.utc)
        stmt = select(CrossClinicShare).where(
            CrossClinicShare.source_clinic_id == source_clinic_id,
            CrossClinicShare.target_clinic_id == target_clinic_id,
            CrossClinicShare.patient_id == patient_id,
            CrossClinicShare.status == "approved",
            CrossClinicShare.revoked_at.is_(None),
        )
        shares = list(self._db.scalars(stmt).all())
        for share in shares:
            if share.expires_at is not None:
                exp = share.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= now:
                    continue
            if required_scope is not None:
                if share.scope != "full_consult" and share.scope != required_scope:
                    continue
            return share
        return None

    def update(
        self, share: CrossClinicShare, updates: dict[str, object]
    ) -> CrossClinicShare:
        for field, value in updates.items():
            setattr(share, field, value)
        self._db.commit()
        self._db.refresh(share)
        return share
