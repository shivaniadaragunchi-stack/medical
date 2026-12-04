from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.core.security import UserRole
from app.models.case import CaseAssignment, PatientCase
from app.models.clinic import User
from app.models.specialist import Specialist
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import PatientConsentRepository
from app.repositories.governance_repository import (
    AuditLogRepository,
    NotificationRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.repositories.routing_repository import RoutingRepository
from app.schemas.routing import (
    AssignmentActionReasonRequest,
    CaseAssignmentRead,
    EscalateAssignmentRequest,
    ExcludedCandidateRead,
    ManualAssignRequest,
    PatientCaseSummaryRead,
    ReassignCaseRequest,
    RouteCaseResponse,
    RoutingCandidateRead,
    RoutingRecommendationResponse,
)
from app.services.cds_service import EMERGENCY_INSTRUCTIONS

CRITICAL_MONITORING_WARNING = (
    "Assignment to a specialist queue does NOT constitute real-time emergency monitoring. "
    "For life-threatening indicators, initiate immediate emergency escalation."
)

PRIORITY_ORDER: dict[str, int] = {
    "CRITICAL": 4,
    "HIGH": 3,
    "MEDIUM": 2,
    "LOW": 1,
}


class RoutingService:
    """Intelligent case-routing engine with concurrency-safe capacity & consent checks."""

    def __init__(
        self,
        routing_repo: RoutingRepository,
        patient_repo: PatientRepository,
        consent_repo: PatientConsentRepository,
        clinic_repo: ClinicRepository,
        notif_repo: NotificationRepository,
        audit_repo: AuditLogRepository,
    ) -> None:
        self._repo = routing_repo
        self._patient_repo = patient_repo
        self._consent_repo = consent_repo
        self._clinic_repo = clinic_repo
        self._notif_repo = notif_repo
        self._audit = audit_repo

    def list_cases(self, current_user: User) -> list[PatientCaseSummaryRead]:
        cases = self._repo.list_patient_cases(current_user.clinic_id)
        return [PatientCaseSummaryRead.model_validate(c) for c in cases]

    def _ensure_patient_consent(self, clinic_id: int, patient_id: int) -> None:
        patient = self._patient_repo.get_by_id(clinic_id, patient_id)
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        consents = self._consent_repo.list_for_patient(clinic_id, patient.id)
        has_active = any(
            c.granted
            and c.revoked_at is None
            and c.consent_type in {"telemedicine", "treatment", "diagnostic_storage"}
            for c in consents
        )
        if not patient.consent_given and not has_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Active patient care consent is required before specialist case routing",
            )

    def _to_assignment_read(self, row: CaseAssignment) -> CaseAssignmentRead:
        pcase = self._repo.get_patient_case(row.clinic_id, row.patient_case_id)
        spec = self._repo.get_specialist_by_id(row.clinic_id, row.specialist_id)
        spec_user = (
            self._clinic_repo.get_user_by_id(row.clinic_id, spec.user_id)
            if spec is not None
            else None
        )
        is_crit = row.case_priority == "CRITICAL"
        return CaseAssignmentRead(
            id=row.id,
            clinic_id=row.clinic_id,
            patient_case_id=row.patient_case_id,
            case_number=pcase.case_number if pcase else None,
            patient_id=pcase.patient_id if pcase else None,
            chief_complaint=pcase.chief_complaint if pcase else None,
            assessment_id=row.assessment_id,
            specialist_id=row.specialist_id,
            specialist_name=spec_user.full_name if spec_user else None,
            specialty_name=spec.specialty.name if spec else None,
            assigned_by_id=row.assigned_by_id,
            assignment_mode=row.assignment_mode,
            case_priority=row.case_priority,
            status=row.status,
            is_active=row.is_active,
            routing_explanation=row.routing_explanation,
            notes=row.notes,
            rejection_reason=row.rejection_reason,
            unassigned_reason=row.unassigned_reason,
            escalated_reason=row.escalated_reason,
            emergency_instructions=EMERGENCY_INSTRUCTIONS if is_crit else None,
            monitoring_warning=CRITICAL_MONITORING_WARNING if is_crit else None,
            assigned_at=row.assigned_at,
            updated_at=row.updated_at,
            completed_at=row.completed_at,
        )

    def recommend_specialists(
        self, current_user: User, patient_case_id: int
    ) -> RoutingRecommendationResponse:
        pcase = self._repo.get_patient_case(
            current_user.clinic_id, patient_case_id
        )
        if pcase is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient case not found in this clinic",
            )
        self._ensure_patient_consent(current_user.clinic_id, pcase.patient_id)

        policy = self._repo.get_or_create_policy(current_user.clinic_id)
        assessment = self._repo.get_latest_assessment_for_case(
            current_user.clinic_id, pcase.id
        )
        case_priority = (
            assessment.final_priority if assessment is not None else "MEDIUM"
        )
        recommended_specialty = (
            assessment.recommended_specialty
            if assessment is not None
            else "General Practice"
        )

        complaint_blob = " ".join(
            [pcase.chief_complaint, *pcase.symptoms]
        ).lower()
        today = date.today()
        eligible: list[RoutingCandidateRead] = []
        excluded: list[ExcludedCandidateRead] = []

        for spec in self._repo.list_specialists(current_user.clinic_id):
            user = self._clinic_repo.get_user_by_id(
                current_user.clinic_id, spec.user_id
            )
            full_name = user.full_name if user else f"Specialist #{spec.id}"
            workload = self._repo.count_active_workload(
                current_user.clinic_id, spec.id
            )
            reasons_excluded: list[str] = []

            if user is None or not user.is_active:
                reasons_excluded.append("User account is suspended or inactive")
            if not spec.is_active:
                reasons_excluded.append("Specialist profile is inactive")
            if not spec.is_accepting_cases:
                reasons_excluded.append("Specialist is not accepting new cases")
            if self._repo.is_on_leave(spec, today):
                reasons_excluded.append("Specialist is on an active leave period")
            if spec.availabilities and not any(
                a.is_available for a in spec.availabilities
            ):
                reasons_excluded.append(
                    "No active availability windows configured"
                )
            if workload >= spec.max_active_cases:
                reasons_excluded.append(
                    f"At active workload limit ({workload}/{spec.max_active_cases})"
                )

            if reasons_excluded:
                excluded.append(
                    ExcludedCandidateRead(
                        specialist_id=spec.id,
                        full_name=full_name,
                        specialty_name=spec.specialty.name,
                        reasons=reasons_excluded,
                    )
                )
                continue

            score = 0.0
            explanation_parts: list[str] = []
            if spec.specialty.name.lower() == recommended_specialty.lower():
                score += 50.0
                explanation_parts.append(
                    f"Exact specialty match ({spec.specialty.name})"
                )
            elif spec.specialty.name.lower() == "general practice":
                score += 20.0
                explanation_parts.append("General Practice fallback coverage")

            cap_hits = [
                cap
                for cap in spec.service_capabilities
                if cap.lower() in complaint_blob
            ]
            if cap_hits:
                score += 15.0
                explanation_parts.append(
                    f"Capability match: {', '.join(cap_hits)}"
                )

            capacity_ratio = max(
                0.0, 1.0 - (workload / max(1, spec.max_active_cases))
            )
            score += round(25.0 * capacity_ratio, 1)
            explanation_parts.append(
                f"Capacity {workload}/{spec.max_active_cases} active cases"
            )

            exp_bonus = float(min(10, spec.years_experience))
            score += exp_bonus
            if spec.years_experience > 0:
                explanation_parts.append(
                    f"{spec.years_experience} yrs experience"
                )

            if case_priority in {"CRITICAL", "HIGH"}:
                explanation_parts.append(f"Priority-aware ({case_priority})")

            eligible.append(
                RoutingCandidateRead(
                    specialist_id=spec.id,
                    user_id=spec.user_id,
                    clinic_id=spec.clinic_id,
                    full_name=full_name,
                    specialty_name=spec.specialty.name,
                    qualifications=spec.qualifications,
                    years_experience=spec.years_experience,
                    active_workload=workload,
                    max_active_cases=spec.max_active_cases,
                    score=round(score, 1),
                    explanation="; ".join(explanation_parts),
                    is_cross_clinic=False,
                )
            )

        eligible.sort(key=lambda c: (-c.score, c.active_workload, c.specialist_id))
        is_crit = case_priority == "CRITICAL"

        return RoutingRecommendationResponse(
            patient_case_id=pcase.id,
            case_number=pcase.case_number,
            case_priority=case_priority,
            recommended_specialty=recommended_specialty,
            auto_assign_enabled=policy.auto_assign_enabled,
            requires_human_confirmation=not policy.auto_assign_enabled,
            emergency_instructions=EMERGENCY_INSTRUCTIONS if is_crit else None,
            monitoring_warning=CRITICAL_MONITORING_WARNING if is_crit else None,
            eligible_candidates=eligible,
            excluded_candidates=excluded,
        )

    def route_case(
        self, current_user: User, patient_case_id: int
    ) -> RouteCaseResponse:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized clinic staff can trigger case routing",
            )

        recommendations = self.recommend_specialists(
            current_user, patient_case_id
        )
        if not recommendations.auto_assign_enabled:
            return RouteCaseResponse(
                assignment_created=False,
                requires_human_confirmation=True,
                assignment=None,
                recommendations=recommendations,
            )

        if not recommendations.eligible_candidates:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No eligible clinic specialists available within capacity/leave constraints",
            )

        top = recommendations.eligible_candidates[0]
        assignment = self._create_active_assignment(
            current_user=current_user,
            patient_case_id=patient_case_id,
            specialist_id=top.specialist_id,
            assignment_mode="auto_policy",
            routing_explanation=top.explanation,
            notes="Auto-assigned per clinic routing policy",
        )
        return RouteCaseResponse(
            assignment_created=True,
            requires_human_confirmation=False,
            assignment=assignment,
            recommendations=recommendations,
        )

    def assign_manual(
        self,
        current_user: User,
        patient_case_id: int,
        payload: ManualAssignRequest,
    ) -> CaseAssignmentRead:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to manually assign cases",
            )
        return self._create_active_assignment(
            current_user=current_user,
            patient_case_id=patient_case_id,
            specialist_id=payload.specialist_id,
            assignment_mode="manual",
            routing_explanation="Manually confirmed by authorized clinician/admin",
            notes=payload.notes,
        )

    def _create_active_assignment(
        self,
        *,
        current_user: User,
        patient_case_id: int,
        specialist_id: int,
        assignment_mode: str,
        routing_explanation: str,
        notes: str | None,
    ) -> CaseAssignmentRead:
        pcase = self._repo.get_patient_case(
            current_user.clinic_id, patient_case_id
        )
        if pcase is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient case not found in this clinic",
            )
        self._ensure_patient_consent(current_user.clinic_id, pcase.patient_id)

        existing_active = self._repo.get_active_assignment_for_case(
            current_user.clinic_id, pcase.id
        )
        if existing_active is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active specialist assignment already exists for this case; use reassign or unassign",
            )

        spec = self._repo.get_specialist_for_update(
            current_user.clinic_id, specialist_id
        )
        if spec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specialist not found in this clinic",
            )
        spec_user = self._clinic_repo.get_user_by_id(
            current_user.clinic_id, spec.user_id
        )
        if (
            spec_user is None
            or not spec_user.is_active
            or not spec.is_active
            or not spec.is_accepting_cases
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specialist is inactive or not accepting cases",
            )
        if self._repo.is_on_leave(spec, date.today()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specialist is currently on an active leave period",
            )

        workload = self._repo.count_active_workload(
            current_user.clinic_id, spec.id
        )
        if workload >= spec.max_active_cases:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Specialist workload limit reached ({workload}/{spec.max_active_cases})",
            )

        assessment = self._repo.get_latest_assessment_for_case(
            current_user.clinic_id, pcase.id
        )
        case_priority = (
            assessment.final_priority if assessment is not None else "MEDIUM"
        )

        try:
            row = self._repo.create_assignment(
                clinic_id=current_user.clinic_id,
                patient_case_id=pcase.id,
                assessment_id=assessment.id if assessment else None,
                specialist_id=spec.id,
                assigned_by_id=current_user.id,
                assignment_mode=assignment_mode,
                case_priority=case_priority,
                status="assigned",
                is_active=True,
                routing_explanation=routing_explanation,
                notes=notes,
            )
        except IntegrityError as exc:
            self._repo._db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate active case assignment prevented",
            ) from exc

        pcase.status = "assigned"
        self._repo._db.commit()

        notif_body = f"Case {pcase.case_number} ({case_priority}) assigned to you."
        if case_priority == "CRITICAL":
            notif_body += f" {CRITICAL_MONITORING_WARNING}"
        self._notif_repo.create(
            clinic_id=current_user.clinic_id,
            recipient_user_id=spec.user_id,
            notification_type="case_assigned",
            title=f"Case Assigned ({case_priority})",
            body=notif_body,
            resource_type="case_assignment",
            resource_id=row.id,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_assigned",
            resource_type="case_assignment",
            resource_id=row.id,
            metadata_json={
                "specialist_id": spec.id,
                "assignment_mode": assignment_mode,
                "case_priority": case_priority,
            },
        )
        return self._to_assignment_read(row)

    def list_assignments(
        self,
        current_user: User,
        *,
        specialist_id: int | None = None,
        my_cases: bool = False,
        status_filter: str | None = None,
        active_only: bool = False,
    ) -> list[CaseAssignmentRead]:
        eff_spec_id = specialist_id
        if my_cases:
            my_spec = self._repo.get_specialist_by_user(
                current_user.clinic_id, current_user.id
            )
            if my_spec is None:
                return []
            eff_spec_id = my_spec.id

        rows = self._repo.list_assignments(
            current_user.clinic_id,
            specialist_id=eff_spec_id,
            status=status_filter,
            active_only=active_only,
        )
        items = [self._to_assignment_read(r) for r in rows]
        items.sort(
            key=lambda a: (
                0 if a.is_active else 1,
                -PRIORITY_ORDER.get(a.case_priority, 1),
                -a.id,
            )
        )
        return items

    def accept_assignment(
        self, current_user: User, assignment_id: int
    ) -> CaseAssignmentRead:
        row, spec = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        if (
            spec.user_id != current_user.id
            and current_user.role != UserRole.CLINIC_ADMIN.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned specialist may accept this assignment",
            )
        row.status = "accepted"
        self._repo._db.commit()
        self._repo._db.refresh(row)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_assignment_accepted",
            resource_type="case_assignment",
            resource_id=row.id,
        )
        return self._to_assignment_read(row)

    def reject_assignment(
        self,
        current_user: User,
        assignment_id: int,
        payload: AssignmentActionReasonRequest,
    ) -> CaseAssignmentRead:
        row, spec = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        if (
            spec.user_id != current_user.id
            and current_user.role != UserRole.CLINIC_ADMIN.value
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned specialist may reject this assignment",
            )
        row.status = "rejected"
        row.is_active = False
        row.rejection_reason = payload.reason
        self._repo._db.commit()
        self._repo._db.refresh(row)

        if row.assigned_by_id:
            self._notif_repo.create(
                clinic_id=current_user.clinic_id,
                recipient_user_id=row.assigned_by_id,
                notification_type="case_assignment_rejected",
                title="Case Assignment Rejected",
                body=f"Assignment #{row.id} was rejected: {payload.reason}",
                resource_type="case_assignment",
                resource_id=row.id,
            )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_assignment_rejected",
            resource_type="case_assignment",
            resource_id=row.id,
        )
        return self._to_assignment_read(row)

    def unassign_assignment(
        self,
        current_user: User,
        assignment_id: int,
        payload: AssignmentActionReasonRequest,
    ) -> CaseAssignmentRead:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to unassign cases",
            )
        row, _ = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        row.status = "unassigned"
        row.is_active = False
        row.unassigned_reason = payload.reason
        self._repo._db.commit()
        self._repo._db.refresh(row)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_unassigned",
            resource_type="case_assignment",
            resource_id=row.id,
        )
        return self._to_assignment_read(row)

    def reassign_assignment(
        self,
        current_user: User,
        assignment_id: int,
        payload: ReassignCaseRequest,
    ) -> CaseAssignmentRead:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to reassign cases",
            )
        row, _ = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        if row.specialist_id == payload.new_specialist_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New specialist must be different from current specialist",
            )
        row.status = "reassigned"
        row.is_active = False
        row.unassigned_reason = payload.reason
        self._repo._db.flush()

        created = self._create_active_assignment(
            current_user=current_user,
            patient_case_id=row.patient_case_id,
            specialist_id=payload.new_specialist_id,
            assignment_mode="reassigned",
            routing_explanation=f"Reassigned from specialist #{row.specialist_id}: {payload.reason}",
            notes=payload.reason,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_reassigned",
            resource_type="case_assignment",
            resource_id=created.id,
            metadata_json={"previous_assignment_id": row.id},
        )
        return created

    def escalate_assignment(
        self,
        current_user: User,
        assignment_id: int,
        payload: EscalateAssignmentRequest,
    ) -> CaseAssignmentRead:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
            UserRole.TRIAGE_NURSE.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to escalate assignments",
            )
        row, spec = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        if (
            payload.target_specialist_id is not None
            and payload.target_specialist_id != row.specialist_id
        ):
            row.status = "escalated"
            row.is_active = False
            row.escalated_reason = payload.reason
            self._repo._db.flush()
            new_row = self._create_active_assignment(
                current_user=current_user,
                patient_case_id=row.patient_case_id,
                specialist_id=payload.target_specialist_id,
                assignment_mode="escalated",
                routing_explanation=f"Escalated ({payload.new_priority}): {payload.reason}",
                notes=payload.reason,
            )
            created_db = self._repo.get_assignment_by_id(
                current_user.clinic_id, new_row.id
            )
            assert created_db is not None
            created_db.case_priority = payload.new_priority
            created_db.escalated_reason = payload.reason
            self._repo._db.commit()
            row = created_db
        else:
            row.case_priority = payload.new_priority
            row.escalated_reason = payload.reason
            self._repo._db.commit()
            self._repo._db.refresh(row)

        for admin in self._clinic_repo.list_users(
            current_user.clinic_id, role=UserRole.CLINIC_ADMIN.value
        ):
            self._notif_repo.create(
                clinic_id=current_user.clinic_id,
                recipient_user_id=admin.id,
                notification_type="case_assignment_escalated",
                title=f"Escalated Case Assignment ({payload.new_priority})",
                body=f"Assignment #{row.id} escalated: {payload.reason}. {CRITICAL_MONITORING_WARNING}",
                resource_type="case_assignment",
                resource_id=row.id,
            )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_assignment_escalated",
            resource_type="case_assignment",
            resource_id=row.id,
            metadata_json={"new_priority": payload.new_priority},
        )
        return self._to_assignment_read(row)

    def complete_assignment(
        self, current_user: User, assignment_id: int
    ) -> CaseAssignmentRead:
        row, spec = self._get_active_assignment_and_spec(
            current_user.clinic_id, assignment_id
        )
        if (
            spec.user_id != current_user.id
            and current_user.role
            not in {UserRole.CLINIC_ADMIN.value, UserRole.DOCTOR.value}
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to complete this assignment",
            )
        row.status = "completed"
        row.is_active = False
        row.completed_at = datetime.now(timezone.utc)
        self._repo._db.commit()
        self._repo._db.refresh(row)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="case_assignment_completed",
            resource_type="case_assignment",
            resource_id=row.id,
        )
        return self._to_assignment_read(row)

    def _get_active_assignment_and_spec(
        self, clinic_id: int, assignment_id: int
    ) -> tuple[CaseAssignment, Specialist]:
        row = self._repo.get_assignment_by_id(clinic_id, assignment_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Case assignment not found in this clinic",
            )
        if not row.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Case assignment is no longer active",
            )
        spec = self._repo.get_specialist_by_id(clinic_id, row.specialist_id)
        if spec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned specialist not found",
            )
        return row, spec
