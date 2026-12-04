from datetime import date

from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.clinic import User
from app.models.specialist import ClinicRoutingPolicy, Specialist
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.governance_repository import AuditLogRepository
from app.repositories.routing_repository import RoutingRepository
from app.schemas.routing import (
    ClinicRoutingPolicyUpdate,
    SpecialistAvailabilityCreate,
    SpecialistAvailabilityRead,
    SpecialistCreate,
    SpecialistLeaveCreate,
    SpecialistLeaveRead,
    SpecialistRead,
    SpecialistUpdate,
)


class SpecialistService:
    """Tenant-isolated service for specialist profiles, schedules, leaves, and routing policy."""

    def __init__(
        self,
        routing_repo: RoutingRepository,
        clinic_repo: ClinicRepository,
        audit_repo: AuditLogRepository,
    ) -> None:
        self._repo = routing_repo
        self._clinic_repo = clinic_repo
        self._audit = audit_repo

    def _to_read(self, specialist: Specialist) -> SpecialistRead:
        user = self._clinic_repo.get_user_by_id(
            specialist.clinic_id, specialist.user_id
        )
        workload = self._repo.count_active_workload(
            specialist.clinic_id, specialist.id
        )
        on_leave = self._repo.is_on_leave(specialist, date.today())
        return SpecialistRead(
            id=specialist.id,
            clinic_id=specialist.clinic_id,
            user_id=specialist.user_id,
            user_full_name=user.full_name if user else f"User #{specialist.user_id}",
            user_email=user.email if user else "",
            specialty_id=specialist.specialty_id,
            specialty_name=specialist.specialty.name,
            specialty_code=specialist.specialty.code,
            license_number=specialist.license_number,
            qualifications=specialist.qualifications,
            years_experience=specialist.years_experience,
            affiliations=specialist.affiliations,
            service_capabilities=specialist.service_capabilities,
            working_hours_summary=specialist.working_hours_summary,
            max_daily_cases=specialist.max_daily_cases,
            max_active_cases=specialist.max_active_cases,
            active_workload=workload,
            is_accepting_cases=specialist.is_accepting_cases,
            is_active=specialist.is_active,
            on_leave_today=on_leave,
            availabilities=[
                SpecialistAvailabilityRead.model_validate(a)
                for a in specialist.availabilities
            ],
            leaves=[
                SpecialistLeaveRead.model_validate(lv)
                for lv in specialist.leaves
            ],
        )

    def list_specialists(
        self,
        current_user: User,
        *,
        q: str | None = None,
        specialty_code: str | None = None,
        is_active: bool | None = None,
        is_accepting_cases: bool | None = None,
        available_only: bool = False,
    ) -> list[SpecialistRead]:
        rows = self._repo.list_specialists(current_user.clinic_id)
        results: list[SpecialistRead] = []
        q_lower = q.strip().lower() if q else None

        for row in rows:
            item = self._to_read(row)
            if is_active is not None and item.is_active != is_active:
                continue
            if (
                is_accepting_cases is not None
                and item.is_accepting_cases != is_accepting_cases
            ):
                continue
            if specialty_code and item.specialty_code != specialty_code.lower():
                continue
            if available_only and (
                not item.is_active
                or not item.is_accepting_cases
                or item.on_leave_today
                or item.active_workload >= item.max_active_cases
            ):
                continue
            if q_lower:
                haystack = " ".join(
                    [
                        item.user_full_name,
                        item.specialty_name,
                        item.qualifications or "",
                        *item.service_capabilities,
                        *item.affiliations,
                    ]
                ).lower()
                if q_lower not in haystack:
                    continue
            results.append(item)
        return results

    def get_specialist(
        self, current_user: User, specialist_id: int
    ) -> SpecialistRead:
        row = self._repo.get_specialist_by_id(
            current_user.clinic_id, specialist_id
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specialist profile not found in this clinic",
            )
        return self._to_read(row)

    def get_my_specialist_profile(self, current_user: User) -> SpecialistRead:
        row = self._repo.get_specialist_by_user(
            current_user.clinic_id, current_user.id
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No specialist profile linked to your user account",
            )
        return self._to_read(row)

    def create_specialist(
        self, current_user: User, payload: SpecialistCreate
    ) -> SpecialistRead:
        if current_user.role != UserRole.CLINIC_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only CLINIC_ADMIN can create specialist profiles",
            )
        target_user = self._clinic_repo.get_user_by_id(
            current_user.clinic_id, payload.user_id
        )
        if target_user is None or target_user.role not in {
            UserRole.SPECIALIST.value,
            UserRole.DOCTOR.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target user must be an active SPECIALIST or DOCTOR in this clinic",
            )
        existing = self._repo.get_specialist_by_user(
            current_user.clinic_id, target_user.id
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Specialist profile already exists for this user",
            )

        spec_code = payload.specialty_name.strip().lower().replace(" ", "_")
        specialty = self._repo.get_or_create_specialty(
            current_user.clinic_id,
            code=spec_code,
            name=payload.specialty_name.strip(),
        )
        created = self._repo.create_specialist(
            clinic_id=current_user.clinic_id,
            user_id=target_user.id,
            specialty_id=specialty.id,
            license_number=payload.license_number,
            qualifications=payload.qualifications,
            years_experience=payload.years_experience,
            affiliations=payload.affiliations,
            service_capabilities=payload.service_capabilities,
            working_hours_summary=payload.working_hours_summary,
            max_daily_cases=payload.max_daily_cases,
            max_active_cases=payload.max_active_cases,
            is_accepting_cases=payload.is_accepting_cases,
            is_active=payload.is_active,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="specialist_created",
            resource_type="specialist",
            resource_id=created.id,
        )
        return self._to_read(created)

    def update_specialist(
        self,
        current_user: User,
        specialist_id: int,
        payload: SpecialistUpdate,
    ) -> SpecialistRead:
        spec = self._repo.get_specialist_by_id(
            current_user.clinic_id, specialist_id
        )
        if spec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specialist profile not found in this clinic",
            )

        is_admin = current_user.role == UserRole.CLINIC_ADMIN.value
        is_self = spec.user_id == current_user.id
        if not is_admin and not is_self:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to modify this specialist profile",
            )

        updates = payload.model_dump(exclude_unset=True)
        if not is_admin and (
            "is_active" in updates
            or "max_active_cases" in updates
            or "max_daily_cases" in updates
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only CLINIC_ADMIN may change specialist active status or workload limits",
            )

        if "specialty_name" in updates and updates["specialty_name"]:
            name = str(updates.pop("specialty_name")).strip()
            code = name.lower().replace(" ", "_")
            specialty = self._repo.get_or_create_specialty(
                current_user.clinic_id, code=code, name=name
            )
            updates["specialty_id"] = specialty.id

        updated = self._repo.update_specialist(spec, updates)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="specialist_updated",
            resource_type="specialist",
            resource_id=updated.id,
        )
        return self._to_read(updated)

    def add_availability(
        self,
        current_user: User,
        specialist_id: int,
        payload: SpecialistAvailabilityCreate,
    ) -> SpecialistAvailabilityRead:
        spec = self._ensure_can_manage_schedule(current_user, specialist_id)
        slot = self._repo.add_availability(
            clinic_id=current_user.clinic_id,
            specialist_id=spec.id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            timezone=payload.timezone,
            slot_type=payload.slot_type,
            is_available=payload.is_available,
        )
        return SpecialistAvailabilityRead.model_validate(slot)

    def delete_availability(
        self, current_user: User, specialist_id: int, slot_id: int
    ) -> None:
        self._ensure_can_manage_schedule(current_user, specialist_id)
        deleted = self._repo.delete_availability(
            current_user.clinic_id, specialist_id, slot_id
        )
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Availability window not found",
            )

    def add_leave(
        self,
        current_user: User,
        specialist_id: int,
        payload: SpecialistLeaveCreate,
    ) -> SpecialistLeaveRead:
        spec = self._ensure_can_manage_schedule(current_user, specialist_id)
        leave = self._repo.add_leave(
            clinic_id=current_user.clinic_id,
            specialist_id=spec.id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            reason=payload.reason,
            status="scheduled",
            created_by_id=current_user.id,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="specialist_leave_scheduled",
            resource_type="specialist_leave",
            resource_id=leave.id,
        )
        return SpecialistLeaveRead.model_validate(leave)

    def cancel_leave(
        self, current_user: User, specialist_id: int, leave_id: int
    ) -> SpecialistLeaveRead:
        self._ensure_can_manage_schedule(current_user, specialist_id)
        leave = self._repo.get_leave(
            current_user.clinic_id, specialist_id, leave_id
        )
        if leave is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Leave record not found",
            )
        cancelled = self._repo.cancel_leave(leave)
        return SpecialistLeaveRead.model_validate(cancelled)

    def get_routing_policy(self, current_user: User) -> ClinicRoutingPolicy:
        return self._repo.get_or_create_policy(current_user.clinic_id)

    def update_routing_policy(
        self, current_user: User, payload: ClinicRoutingPolicyUpdate
    ) -> ClinicRoutingPolicy:
        if current_user.role != UserRole.CLINIC_ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only CLINIC_ADMIN may modify clinic routing policies",
            )
        policy = self._repo.get_or_create_policy(current_user.clinic_id)
        updated = self._repo.update_policy(
            policy,
            {
                "auto_assign_enabled": payload.auto_assign_enabled,
                "allow_cross_clinic_routing": payload.allow_cross_clinic_routing,
                "default_max_active_cases": payload.default_max_active_cases,
                "updated_by_id": current_user.id,
            },
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="routing_policy_updated",
            resource_type="clinic_routing_policy",
            resource_id=updated.id,
            metadata_json={
                "auto_assign_enabled": updated.auto_assign_enabled,
                "allow_cross_clinic_routing": updated.allow_cross_clinic_routing,
            },
        )
        return updated

    def _ensure_can_manage_schedule(
        self, current_user: User, specialist_id: int
    ) -> Specialist:
        spec = self._repo.get_specialist_by_id(
            current_user.clinic_id, specialist_id
        )
        if spec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specialist profile not found in this clinic",
            )
        if (
            current_user.role != UserRole.CLINIC_ADMIN.value
            and spec.user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to manage this specialist schedule",
            )
        return spec
