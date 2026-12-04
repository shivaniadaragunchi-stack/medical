from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import DEFAULT_ROLE_PERMISSIONS, PERMISSION_CATALOG
from app.models.clinic import Permission, Role, RolePermission


class RbacRepository:
    """Manages normalized permissions, clinic-scoped roles, and role_permissions."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def ensure_permission_catalog(self) -> dict[str, Permission]:
        """Ensure all baseline RBAC permissions exist in the database."""
        existing = {
            p.code: p for p in self._db.scalars(select(Permission)).all()
        }
        created = False
        for code, resource, action, description in PERMISSION_CATALOG:
            if code not in existing:
                perm = Permission(
                    code=code,
                    resource=resource,
                    action=action,
                    description=description,
                )
                self._db.add(perm)
                existing[code] = perm
                created = True
        if created:
            self._db.flush()
        return existing

    def provision_clinic_roles(self, clinic_id: int) -> dict[str, Role]:
        """Provision clinic-scoped RBAC roles and permissions for a clinic tenant."""
        perms = self.ensure_permission_catalog()
        existing_roles = {
            r.name: r
            for r in self._db.scalars(
                select(Role).where(Role.clinic_id == clinic_id)
            ).all()
        }

        for role_name, perm_codes in DEFAULT_ROLE_PERMISSIONS.items():
            role = existing_roles.get(role_name)
            if role is None:
                role = Role(
                    clinic_id=clinic_id,
                    name=role_name,
                    description=f"Default {role_name.replace('_', ' ')} role",
                    is_system=True,
                )
                self._db.add(role)
                self._db.flush()
                existing_roles[role_name] = role

            current_perm_ids = set(
                self._db.scalars(
                    select(RolePermission.permission_id).where(
                        RolePermission.clinic_id == clinic_id,
                        RolePermission.role_id == role.id,
                    )
                ).all()
            )
            for code in perm_codes:
                perm = perms[code]
                if perm.id not in current_perm_ids:
                    self._db.add(
                        RolePermission(
                            clinic_id=clinic_id,
                            role_id=role.id,
                            permission_id=perm.id,
                        )
                    )

        self._db.flush()
        return existing_roles

    def get_role_by_name(self, clinic_id: int, name: str) -> Role | None:
        stmt = select(Role).where(Role.clinic_id == clinic_id, Role.name == name)
        return self._db.scalar(stmt)

    def get_permissions_for_role(
        self, clinic_id: int, role_id: int | None, role_name: str
    ) -> set[str]:
        if role_id is not None:
            stmt = (
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(
                    RolePermission.clinic_id == clinic_id,
                    RolePermission.role_id == role_id,
                )
            )
            codes = set(self._db.scalars(stmt).all())
            if codes:
                return codes
        return set(DEFAULT_ROLE_PERMISSIONS.get(role_name, []))
