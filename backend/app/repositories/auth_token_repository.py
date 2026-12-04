from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.auth_tokens import PasswordResetToken, RefreshToken


class RefreshTokenRepository:
    """Data-access layer for rotating, revocable refresh tokens."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        clinic_id: int,
        user_id: int,
        token_hash: str,
        family_id: str,
        expires_at: datetime,
    ) -> RefreshToken:
        row = RefreshToken(
            clinic_id=clinic_id,
            user_id=user_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)
        return row

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self._db.scalar(stmt)

    def revoke_token(
        self, token: RefreshToken, *, replaced_by_id: int | None = None
    ) -> RefreshToken:
        token.revoked_at = datetime.now(timezone.utc)
        if replaced_by_id is not None:
            token.replaced_by_id = replaced_by_id
        self._db.commit()
        self._db.refresh(token)
        return token

    def revoke_family(self, family_id: str) -> None:
        now = datetime.now(timezone.utc)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        self._db.execute(stmt)
        self._db.commit()

    def revoke_all_for_user(self, clinic_id: int, user_id: int) -> None:
        now = datetime.now(timezone.utc)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.clinic_id == clinic_id,
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        self._db.execute(stmt)
        self._db.commit()


class PasswordResetRepository:
    """Data-access layer for expiring one-time password reset tokens."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def invalidate_for_user(self, clinic_id: int, user_id: int) -> None:
        now = datetime.now(timezone.utc)
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.clinic_id == clinic_id,
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        self._db.execute(stmt)
        self._db.commit()

    def create(
        self,
        *,
        clinic_id: int,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
    ) -> PasswordResetToken:
        row = PasswordResetToken(
            clinic_id=clinic_id,
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)
        return row

    def get_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        stmt = select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash
        )
        return self._db.scalar(stmt)

    def mark_used(self, token: PasswordResetToken) -> PasswordResetToken:
        token.used_at = datetime.now(timezone.utc)
        self._db.commit()
        self._db.refresh(token)
        return token
