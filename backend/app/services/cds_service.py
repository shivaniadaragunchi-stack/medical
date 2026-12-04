import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.security import UserRole
from app.models.case import PatientCase, TriageAssessment, TriageRule
from app.models.clinic import User
from app.repositories.cds_repository import CdsRepository
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import (
    ClinicalCaseRepository,
    MedicalHistoryRepository,
)
from app.repositories.governance_repository import (
    AuditLogRepository,
    NotificationRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.repositories.vital_repository import VitalSignRepository
from app.schemas.cds import (
    CdsEvaluateRequest,
    TriageReviewRequest,
    TriageRuleCreate,
    TriageRuleRollbackRequest,
)
from app.services.vital_service import (
    VITAL_WARNING_DISCLAIMER,
    evaluate_vital_threshold_warnings,
)

CDS_DISCLAIMER = (
    "Clinical Decision Support only — suggests review priority and specialist routing "
    "based on clinic-configured rules. Does NOT diagnose diseases, autonomously prescribe "
    "treatment, or provide real-time emergency monitoring. Licensed clinician review is required."
)

EMERGENCY_INSTRUCTIONS = (
    "POTENTIALLY DANGEROUS CLINICAL INDICATORS DETECTED: Do not rely on asynchronous "
    "platform review or wait for queued responses. Seek immediate in-person emergency "
    "medical evaluation or contact local emergency services immediately."
)

PRIORITY_RANK: dict[str, int] = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

PRIORITY_TO_ACUITY: dict[str, str] = {
    "CRITICAL": "emergency",
    "HIGH": "urgent",
    "MEDIUM": "semi_urgent",
    "LOW": "routine",
}

PRIORITY_BASE_SCORE: dict[str, int] = {
    "CRITICAL": 90,
    "HIGH": 65,
    "MEDIUM": 40,
    "LOW": 15,
}

QUALIFIED_MEDICAL_APPROVERS: frozenset[str] = frozenset(
    {UserRole.DOCTOR.value, UserRole.SPECIALIST.value}
)


def _evaluate_rule_conditions(
    rule: TriageRule,
    *,
    vitals_dict: dict[str, float | int | None],
    pain_score: int,
    symptom_text: str,
    history_text: str,
) -> tuple[bool, list[str]]:
    cond = rule.condition_json or {}
    match_mode = str(cond.get("match_mode", "all")).lower()
    checks: list[tuple[bool, str]] = []

    if "spo2_lt" in cond and cond["spo2_lt"] is not None:
        val = vitals_dict.get("spo2")
        thresh = float(cond["spo2_lt"])  # type: ignore[arg-type]
        matched = val is not None and float(val) < thresh
        checks.append((matched, f"SpO2 ({val}%) < {thresh:g}%"))

    if "bp_systolic_gte" in cond and cond["bp_systolic_gte"] is not None:
        val = vitals_dict.get("bp_systolic")
        thresh = float(cond["bp_systolic_gte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) >= thresh
        checks.append((matched, f"Systolic BP ({val} mmHg) >= {thresh:g} mmHg"))

    if "bp_systolic_lt" in cond and cond["bp_systolic_lt"] is not None:
        val = vitals_dict.get("bp_systolic")
        thresh = float(cond["bp_systolic_lt"])  # type: ignore[arg-type]
        matched = val is not None and float(val) < thresh
        checks.append((matched, f"Systolic BP ({val} mmHg) < {thresh:g} mmHg"))

    if "heart_rate_gte" in cond and cond["heart_rate_gte"] is not None:
        val = vitals_dict.get("heart_rate")
        thresh = float(cond["heart_rate_gte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) >= thresh
        checks.append((matched, f"Heart rate ({val} bpm) >= {thresh:g} bpm"))

    if "heart_rate_lte" in cond and cond["heart_rate_lte"] is not None:
        val = vitals_dict.get("heart_rate")
        thresh = float(cond["heart_rate_lte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) <= thresh
        checks.append((matched, f"Heart rate ({val} bpm) <= {thresh:g} bpm"))

    if "temperature_c_gte" in cond and cond["temperature_c_gte"] is not None:
        val = vitals_dict.get("temperature_c")
        thresh = float(cond["temperature_c_gte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) >= thresh
        checks.append((matched, f"Temperature ({val} C) >= {thresh:g} C"))

    if "respiratory_rate_gte" in cond and cond["respiratory_rate_gte"] is not None:
        val = vitals_dict.get("respiratory_rate")
        thresh = float(cond["respiratory_rate_gte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) >= thresh
        checks.append((matched, f"Respiratory rate ({val}/min) >= {thresh:g}/min"))

    if (
        "blood_glucose_mg_dl_gte" in cond
        and cond["blood_glucose_mg_dl_gte"] is not None
    ):
        val = vitals_dict.get("blood_glucose_mg_dl")
        thresh = float(cond["blood_glucose_mg_dl_gte"])  # type: ignore[arg-type]
        matched = val is not None and float(val) >= thresh
        checks.append((matched, f"Blood glucose ({val} mg/dL) >= {thresh:g} mg/dL"))

    if (
        "blood_glucose_mg_dl_lt" in cond
        and cond["blood_glucose_mg_dl_lt"] is not None
    ):
        val = vitals_dict.get("blood_glucose_mg_dl")
        thresh = float(cond["blood_glucose_mg_dl_lt"])  # type: ignore[arg-type]
        matched = val is not None and float(val) < thresh
        checks.append((matched, f"Blood glucose ({val} mg/dL) < {thresh:g} mg/dL"))

    if "pain_score_gte" in cond and cond["pain_score_gte"] is not None:
        thresh_int = int(cond["pain_score_gte"])  # type: ignore[arg-type]
        matched = pain_score >= thresh_int
        checks.append((matched, f"Pain score ({pain_score}/10) >= {thresh_int}/10"))

    if "any_symptom_keywords" in cond and cond["any_symptom_keywords"]:
        kws = [str(k).lower() for k in cond["any_symptom_keywords"]]  # type: ignore[union-attr]
        hits = [k for k in kws if k in symptom_text]
        checks.append(
            (len(hits) > 0, f"Matched symptom/observation terms: {', '.join(hits)}")
        )

    if "any_history_keywords" in cond and cond["any_history_keywords"]:
        kws = [str(k).lower() for k in cond["any_history_keywords"]]  # type: ignore[union-attr]
        hits = [k for k in kws if k in history_text]
        checks.append(
            (len(hits) > 0, f"Matched medical history terms: {', '.join(hits)}")
        )

    if not checks:
        return False, []

    if match_mode == "any":
        matched_reasons = [reason for ok, reason in checks if ok]
        return len(matched_reasons) > 0, matched_reasons

    all_ok = all(ok for ok, _ in checks)
    return all_ok, [reason for ok, reason in checks if ok]


class CdsService:
    """Clinically governed CDS rule management, triage evaluation, and review workflow."""

    def __init__(
        self,
        cds_repo: CdsRepository,
        patient_repo: PatientRepository,
        case_repo: ClinicalCaseRepository,
        vital_repo: VitalSignRepository,
        history_repo: MedicalHistoryRepository,
        clinic_repo: ClinicRepository,
        notif_repo: NotificationRepository,
        audit_repo: AuditLogRepository,
    ) -> None:
        self._cds = cds_repo
        self._patient_repo = patient_repo
        self._case_repo = case_repo
        self._vital_repo = vital_repo
        self._history_repo = history_repo
        self._clinic_repo = clinic_repo
        self._notif_repo = notif_repo
        self._audit = audit_repo

    # ------------------------------------------------------------------
    # Rule Governance Lifecycle
    # ------------------------------------------------------------------
    def list_rules(
        self, current_user: User, *, status_filter: str | None = None
    ) -> list[TriageRule]:
        return self._cds.list_rules(
            current_user.clinic_id, status=status_filter
        )

    def create_rule_draft(
        self, current_user: User, payload: TriageRuleCreate
    ) -> TriageRule:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to author clinical rules",
            )

        latest = self._cds.get_latest_rule_version(
            current_user.clinic_id, payload.code
        )
        next_version = (latest.version + 1) if latest is not None else 1
        source_label = payload.clinical_source.strip()
        if payload.is_unvalidated and "UNVALIDATED" not in source_label.upper():
            source_label = f"UNVALIDATED DEMO RULE — {source_label}"

        rule = self._cds.create_rule(
            clinic_id=current_user.clinic_id,
            code=payload.code,
            version=next_version,
            parent_rule_id=latest.id if latest is not None else None,
            name=payload.name,
            description=payload.description,
            clinical_source=source_label,
            is_unvalidated=payload.is_unvalidated,
            status="draft",
            condition_json=payload.condition_json,
            priority_delta=payload.priority_delta,
            target_acuity=payload.target_acuity,
            recommended_specialty=payload.recommended_specialty,
            is_active=False,
            created_by_id=current_user.id,
            expires_at=payload.expires_at,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_draft_created",
            resource_type="triage_rule",
            resource_id=rule.id,
            metadata_json={"code": rule.code, "version": rule.version},
        )
        return rule

    def submit_rule_for_review(
        self, current_user: User, rule_id: int
    ) -> TriageRule:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to submit rule for medical review",
            )
        rule = self._get_rule_or_404(current_user.clinic_id, rule_id)
        if rule.status != "draft":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only draft rules can be submitted for medical review",
            )
        updated = self._cds.update_rule(
            rule,
            {"status": "medical_review", "reviewed_by_id": current_user.id},
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_submitted_review",
            resource_type="triage_rule",
            resource_id=updated.id,
        )
        return updated

    def approve_rule(self, current_user: User, rule_id: int) -> TriageRule:
        if current_user.role not in QUALIFIED_MEDICAL_APPROVERS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only qualified medical professionals (DOCTOR or SPECIALIST) can approve clinical rules",
            )
        rule = self._get_rule_or_404(current_user.clinic_id, rule_id)
        if rule.status not in {"draft", "medical_review"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Rule must be in draft or medical_review state to approve",
            )
        updated = self._cds.update_rule(
            rule,
            {
                "status": "approved",
                "approved_by_id": current_user.id,
                "approved_at": datetime.now(timezone.utc),
            },
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_approved",
            resource_type="triage_rule",
            resource_id=updated.id,
            metadata_json={"code": updated.code, "version": updated.version},
        )
        return updated

    def activate_rule(self, current_user: User, rule_id: int) -> TriageRule:
        if current_user.role not in QUALIFIED_MEDICAL_APPROVERS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only qualified medical professionals (DOCTOR or SPECIALIST) can activate clinical rules",
            )
        rule = self._get_rule_or_404(current_user.clinic_id, rule_id)
        if rule.status not in {"approved", "retired"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Rule must be approved by a qualified medical professional before activation",
            )
        if rule.is_unvalidated and settings.APP_ENV.lower() != "development":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="UNVALIDATED demonstration rules cannot be activated as production clinical guidance",
            )
        now = datetime.now(timezone.utc)
        if rule.expires_at is not None:
            exp = rule.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= now:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Expired clinical rules cannot be activated",
                )

        self._cds.retire_active_versions(
            current_user.clinic_id, rule.code, exclude_id=rule.id
        )
        updated = self._cds.update_rule(
            rule,
            {
                "status": "active",
                "is_active": True,
                "activated_at": now,
                "retired_at": None,
            },
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_activated",
            resource_type="triage_rule",
            resource_id=updated.id,
            metadata_json={"code": updated.code, "version": updated.version},
        )
        return updated

    def retire_rule(self, current_user: User, rule_id: int) -> TriageRule:
        if current_user.role not in {
            UserRole.CLINIC_ADMIN.value,
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to retire clinical rules",
            )
        rule = self._get_rule_or_404(current_user.clinic_id, rule_id)
        updated = self._cds.update_rule(
            rule,
            {
                "status": "retired",
                "is_active": False,
                "retired_at": datetime.now(timezone.utc),
            },
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_retired",
            resource_type="triage_rule",
            resource_id=updated.id,
        )
        return updated

    def rollback_rule(
        self,
        current_user: User,
        rule_id: int,
        payload: TriageRuleRollbackRequest,
    ) -> TriageRule:
        if current_user.role not in QUALIFIED_MEDICAL_APPROVERS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only qualified medical professionals (DOCTOR or SPECIALIST) can roll back clinical rules",
            )
        rule = self._get_rule_or_404(current_user.clinic_id, rule_id)
        now = datetime.now(timezone.utc)
        rolled_back = self._cds.update_rule(
            rule,
            {
                "status": "rolled_back",
                "is_active": False,
                "retired_at": now,
                "rollback_reason": payload.reason,
            },
        )

        if rule.parent_rule_id is not None:
            parent = self._cds.get_rule_by_id(
                current_user.clinic_id, rule.parent_rule_id
            )
            if parent is not None and parent.approved_by_id is not None:
                is_expired = False
                if parent.expires_at is not None:
                    exp = parent.expires_at
                    if exp.tzinfo is None:
                        exp = exp.replace(tzinfo=timezone.utc)
                    is_expired = exp <= now
                if not is_expired:
                    self._cds.update_rule(
                        parent,
                        {
                            "status": "active",
                            "is_active": True,
                            "activated_at": now,
                            "retired_at": None,
                        },
                    )

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_rule_rolled_back",
            resource_type="triage_rule",
            resource_id=rolled_back.id,
            metadata_json={"code": rolled_back.code, "version": rolled_back.version},
        )
        return rolled_back

    # ------------------------------------------------------------------
    # Governed Triage Evaluation & Historical Assessments
    # ------------------------------------------------------------------
    def list_assessments(
        self,
        current_user: User,
        *,
        priority: str | None = None,
        review_status: str | None = None,
        patient_id: int | None = None,
    ) -> list[TriageAssessment]:
        if current_user.role == UserRole.PATIENT.value:
            patients = self._patient_repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
            allowed_ids = [p.id for p in patients]
            if patient_id is not None and patient_id not in allowed_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients may only view their own triage assessments",
                )
            return self._cds.list_assessments(
                current_user.clinic_id,
                priority=priority,
                review_status=review_status,
                patient_id=patient_id,
                patient_ids=allowed_ids,
            )

        return self._cds.list_assessments(
            current_user.clinic_id,
            priority=priority,
            review_status=review_status,
            patient_id=patient_id,
        )

    def evaluate_triage(
        self, current_user: User, payload: CdsEvaluateRequest
    ) -> TriageAssessment:
        patient = self._patient_repo.get_by_id(
            current_user.clinic_id, payload.patient_id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        if (
            current_user.role == UserRole.PATIENT.value
            and patient.portal_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients may only submit triage assessments for themselves",
            )

        # Resolve or create PatientCase
        patient_case: PatientCase | None = None
        if payload.patient_case_id is not None:
            patient_case = self._cds._db.get(PatientCase, payload.patient_case_id)
            if (
                patient_case is None
                or patient_case.clinic_id != current_user.clinic_id
                or patient_case.patient_id != patient.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Patient case does not belong to this patient and clinic",
                )
        else:
            patient_case = self._case_repo.create_patient_case(
                clinic_id=current_user.clinic_id,
                patient_id=patient.id,
                created_by_id=current_user.id,
                case_number=f"CDS-{current_user.clinic_id}-{uuid.uuid4().hex[:8].upper()}",
                chief_complaint=payload.chief_complaint,
                symptoms=payload.symptoms,
                pain_score=payload.pain_score,
                duration_hours=payload.duration_hours,
                status="triaged",
            )

        # Resolve vital signs (inline submission, linked vital_sign_id, or latest patient vital)
        vitals_dict: dict[str, float | int | None] = {}
        vital_source = "none"
        vital_measured_at: datetime | None = None

        if payload.vitals is not None:
            vitals_dict = payload.vitals.model_dump()
            vitals_dict["respiratory_rate"] = payload.respiratory_rate
            vitals_dict["blood_glucose_mg_dl"] = payload.blood_glucose_mg_dl
            vital_source = (
                "patient_reported"
                if current_user.role == UserRole.PATIENT.value
                else "clinician_measured"
            )
            vital_measured_at = datetime.now(timezone.utc)
            if any(v is not None for v in vitals_dict.values()):
                flags = evaluate_vital_threshold_warnings(
                    temperature_c=vitals_dict.get("temperature_c"),  # type: ignore[arg-type]
                    heart_rate=vitals_dict.get("heart_rate"),  # type: ignore[arg-type]
                    bp_systolic=vitals_dict.get("bp_systolic"),  # type: ignore[arg-type]
                    bp_diastolic=vitals_dict.get("bp_diastolic"),  # type: ignore[arg-type]
                    respiratory_rate=payload.respiratory_rate,
                    spo2=vitals_dict.get("spo2"),  # type: ignore[arg-type]
                    blood_glucose_mg_dl=payload.blood_glucose_mg_dl,
                )
                self._vital_repo.create(
                    clinic_id=current_user.clinic_id,
                    patient_id=patient.id,
                    patient_case_id=patient_case.id,
                    recorded_by_id=current_user.id,
                    source=vital_source,
                    heart_rate=vitals_dict.get("heart_rate"),
                    bp_systolic=vitals_dict.get("bp_systolic"),
                    bp_diastolic=vitals_dict.get("bp_diastolic"),
                    temperature_c=vitals_dict.get("temperature_c"),
                    spo2=vitals_dict.get("spo2"),
                    respiratory_rate=payload.respiratory_rate,
                    blood_glucose_mg_dl=payload.blood_glucose_mg_dl,
                    abnormal_flags=flags,
                    warning_disclaimer=(
                        VITAL_WARNING_DISCLAIMER if flags else None
                    ),
                    measured_at=vital_measured_at,
                )
        else:
            existing_vital = None
            if payload.vital_sign_id is not None:
                v_row = self._vital_repo.get_for_tenant(
                    current_user.clinic_id, payload.vital_sign_id
                )
                if v_row is None or v_row.patient_id != patient.id:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Vital sign record does not belong to this patient and clinic",
                    )
                existing_vital = v_row
            else:
                recent = self._vital_repo.list_readings(
                    current_user.clinic_id,
                    patient_id=patient.id,
                    ascending=False,
                    limit=1,
                )
                if recent:
                    existing_vital = recent[0]

            if existing_vital is not None:
                vitals_dict = {
                    "heart_rate": existing_vital.heart_rate,
                    "bp_systolic": existing_vital.bp_systolic,
                    "bp_diastolic": existing_vital.bp_diastolic,
                    "temperature_c": existing_vital.temperature_c,
                    "spo2": existing_vital.spo2,
                    "respiratory_rate": existing_vital.respiratory_rate,
                    "blood_glucose_mg_dl": existing_vital.blood_glucose_mg_dl,
                }
                vital_source = existing_vital.source
                vital_measured_at = existing_vital.measured_at

        # Check missing or unreliable clinical data
        missing_flags: list[str] = []
        reliability_warnings: list[str] = []
        for field, label in (
            ("spo2", "Missing oxygen saturation (SpO2)"),
            ("bp_systolic", "Missing systolic blood pressure"),
            ("bp_diastolic", "Missing diastolic blood pressure"),
            ("heart_rate", "Missing heart rate"),
            ("temperature_c", "Missing body temperature"),
            ("respiratory_rate", "Missing respiratory rate"),
        ):
            if vitals_dict.get(field) is None:
                missing_flags.append(label)

        if (vitals_dict.get("bp_systolic") is None) != (
            vitals_dict.get("bp_diastolic") is None
        ):
            reliability_warnings.append(
                "Incomplete blood pressure pair (only systolic or diastolic provided)"
            )

        if vital_source == "none":
            reliability_warnings.append(
                "No vital signs available; clinical reliability is limited"
            )
        elif vital_source == "patient_reported":
            reliability_warnings.append(
                "Vital signs are patient-reported and not yet clinician-verified"
            )

        if vital_measured_at is not None:
            m_at = vital_measured_at
            if m_at.tzinfo is None:
                m_at = m_at.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - m_at > timedelta(hours=24):
                reliability_warnings.append(
                    "Most recent vital signs are older than 24 hours (stale)"
                )

        # Build symptom & medical history search context
        histories = self._history_repo.list_for_patient(
            current_user.clinic_id, patient.id
        )
        history_terms = [
            *patient.allergies,
            *patient.existing_conditions,
            *patient.current_medications,
            *[f"{h.category} {h.summary} {h.details or ''}" for h in histories if h.is_active],
        ]
        history_text = " ".join(history_terms).lower()
        symptom_text = " ".join(
            [
                payload.chief_complaint,
                *payload.symptoms,
                payload.clinician_observations or "",
            ]
        ).lower()

        if not history_terms:
            missing_flags.append("No structured medical history/allergies recorded")

        # Load governed active rules (never use unvalidated rules in production)
        allow_unvalidated = settings.APP_ENV.lower() == "development"
        active_rules = self._cds.get_active_rules(
            current_user.clinic_id, allow_unvalidated=allow_unvalidated
        )

        requires_manual_triage = False
        triggered_details: list[dict[str, object]] = []
        matched_rule_ids: list[int] = []
        red_flags: list[str] = []

        if not active_rules:
            requires_manual_triage = True
            suggested_priority = "MEDIUM"
            priority_score = 45
            recommended_specialty = "General Practice"
            rationale = (
                "No active clinic-approved clinical rules are available. "
                "Mandatory licensed clinician manual triage is required."
            )
        else:
            highest_priority = "LOW"
            total_delta = 10
            recommended_specialty = "General Practice"

            for rule in active_rules:
                matched, matched_criteria = _evaluate_rule_conditions(
                    rule,
                    vitals_dict=vitals_dict,
                    pain_score=payload.pain_score,
                    symptom_text=symptom_text,
                    history_text=history_text,
                )
                if not matched:
                    continue

                matched_rule_ids.append(rule.id)
                target_prio = rule.target_acuity.upper()
                if PRIORITY_RANK.get(target_prio, 1) > PRIORITY_RANK.get(
                    highest_priority, 1
                ):
                    highest_priority = target_prio
                    recommended_specialty = rule.recommended_specialty

                total_delta += rule.priority_delta
                detail = {
                    "rule_id": rule.id,
                    "rule_code": rule.code,
                    "version": rule.version,
                    "rule_name": rule.name,
                    "clinical_source": rule.clinical_source,
                    "is_unvalidated": rule.is_unvalidated,
                    "target_priority": target_prio,
                    "recommended_specialty": rule.recommended_specialty,
                    "matched_criteria": matched_criteria,
                }
                triggered_details.append(detail)
                if target_prio in {"CRITICAL", "HIGH"}:
                    label_prefix = "[UNVALIDATED DEMO] " if rule.is_unvalidated else ""
                    red_flags.append(
                        f"{label_prefix}{rule.name}: {'; '.join(matched_criteria)}"
                    )

            if len(missing_flags) >= 4:
                requires_manual_triage = True
                if highest_priority == "LOW":
                    highest_priority = "MEDIUM"

            suggested_priority = highest_priority
            priority_score = min(
                100,
                max(PRIORITY_BASE_SCORE[suggested_priority], total_delta),
            )
            if triggered_details:
                rule_summaries = [
                    f"{d['rule_code']} v{d['version']} ({d['clinical_source']})"
                    for d in triggered_details
                ]
                rationale = (
                    f"Suggested {suggested_priority} review priority (score {priority_score}/100) "
                    f"from {len(triggered_details)} triggered rule(s): {', '.join(rule_summaries)}."
                )
            else:
                rationale = (
                    f"No escalation rules triggered; suggested {suggested_priority} review priority "
                    f"(score {priority_score}/100)."
                )
            if requires_manual_triage:
                rationale += " Missing baseline vital signs require manual clinician verification."

        has_critical_alert = suggested_priority == "CRITICAL"
        emergency_instr = (
            EMERGENCY_INSTRUCTIONS
            if suggested_priority in {"CRITICAL", "HIGH"}
            else None
        )

        assessment = self._cds.create_assessment(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            patient_case_id=patient_case.id,
            assessed_by_id=current_user.id,
            matched_rule_ids=matched_rule_ids,
            triggered_rules_detail=triggered_details,
            suggested_priority=suggested_priority,
            final_priority=suggested_priority,
            review_status="pending_review",
            requires_manual_triage=requires_manual_triage,
            has_critical_alert=has_critical_alert,
            missing_data_flags=missing_flags,
            data_reliability_warnings=reliability_warnings,
            clinician_observations=payload.clinician_observations,
            emergency_instructions=emergency_instr,
            acuity_level=PRIORITY_TO_ACUITY[suggested_priority],
            priority_score=priority_score,
            recommended_specialty=recommended_specialty,
            red_flags=red_flags,
            routing_rationale=rationale,
            decision_support_disclaimer=CDS_DISCLAIMER,
        )

        # Escalation notifications for CRITICAL or HIGH priority assessments
        if suggested_priority in {"CRITICAL", "HIGH"}:
            self._dispatch_escalation_notifications(
                clinic_id=current_user.clinic_id,
                assessment=assessment,
                patient_case=patient_case,
            )

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="cds_assessment_created",
            resource_type="triage_assessment",
            resource_id=assessment.id,
            metadata_json={
                "suggested_priority": suggested_priority,
                "requires_manual_triage": requires_manual_triage,
                "triggered_rule_count": len(triggered_details),
            },
        )
        return assessment

    def review_assessment(
        self,
        current_user: User,
        assessment_id: int,
        payload: TriageReviewRequest,
    ) -> TriageAssessment:
        assessment = self._cds.get_assessment_by_id(
            current_user.clinic_id, assessment_id
        )
        if assessment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Triage assessment not found in this clinic",
            )

        if current_user.role not in {
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
            UserRole.CLINIC_ADMIN.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized clinical staff can review or modify triage priorities",
            )

        current_prio = assessment.final_priority

        if payload.action == "confirm":
            target_prio = current_prio
            new_review_status = "confirmed"
        elif payload.action == "escalate":
            target_prio = payload.new_priority or (
                "CRITICAL" if current_prio == "HIGH" else "HIGH"
            )
            if PRIORITY_RANK[target_prio] <= PRIORITY_RANK[current_prio]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Escalation must move priority to a strictly higher level",
                )
            new_review_status = "escalated"
        else:  # override
            if payload.new_priority is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="new_priority is required when overriding suggested priority",
                )
            target_prio = payload.new_priority
            new_review_status = "overridden"

        # Critical Alert Protection: prevent silent/ordinary-user downgrades
        is_downgrading_critical = (
            (current_prio == "CRITICAL" or assessment.has_critical_alert)
            and PRIORITY_RANK[target_prio] < PRIORITY_RANK["CRITICAL"]
        )
        if is_downgrading_critical:
            if current_user.role not in QUALIFIED_MEDICAL_APPROVERS:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only a qualified DOCTOR or SPECIALIST may downgrade a CRITICAL alert",
                )
            if not payload.acknowledge_critical_alert:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Downgrading a CRITICAL priority requires explicit acknowledge_critical_alert=true",
                )
            if len(payload.reason.strip()) < 15:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Downgrading a CRITICAL alert requires a detailed clinical justification (min 15 chars)",
                )

        updated = self._cds.add_decision(
            assessment=assessment,
            clinic_id=current_user.clinic_id,
            reviewer_id=current_user.id,
            reviewer_role=current_user.role,
            action=payload.action,
            previous_priority=current_prio,
            new_priority=target_prio,
            reason=payload.reason.strip(),
            acknowledged_critical_alert=payload.acknowledge_critical_alert,
            new_review_status=new_review_status,
        )

        if payload.action == "escalate" or target_prio in {"CRITICAL", "HIGH"}:
            pcase = self._cds._db.get(PatientCase, updated.patient_case_id)
            if pcase is not None:
                self._dispatch_escalation_notifications(
                    clinic_id=current_user.clinic_id,
                    assessment=updated,
                    patient_case=pcase,
                )

        if is_downgrading_critical:
            for admin in self._clinic_repo.list_users(
                current_user.clinic_id, role=UserRole.CLINIC_ADMIN.value
            ):
                self._notif_repo.create(
                    clinic_id=current_user.clinic_id,
                    recipient_user_id=admin.id,
                    notification_type="critical_alert_downgraded",
                    title="CRITICAL Triage Alert Downgraded",
                    body=f"Assessment #{updated.id} downgraded from {current_prio} to {target_prio} by {current_user.full_name}.",
                    resource_type="triage_assessment",
                    resource_id=updated.id,
                )

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action=(
                "critical_priority_downgraded"
                if is_downgrading_critical
                else f"cds_assessment_{payload.action}"
            ),
            resource_type="triage_assessment",
            resource_id=updated.id,
            metadata_json={
                "previous_priority": current_prio,
                "new_priority": target_prio,
                "acknowledged_critical_alert": payload.acknowledge_critical_alert,
            },
        )
        return updated

    def _get_rule_or_404(self, clinic_id: int, rule_id: int) -> TriageRule:
        rule = self._cds.get_rule_by_id(clinic_id, rule_id)
        if rule is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Clinical rule not found in this clinic",
            )
        return rule

    def _dispatch_escalation_notifications(
        self,
        *,
        clinic_id: int,
        assessment: TriageAssessment,
        patient_case: PatientCase,
    ) -> None:
        recipients: list[User] = []
        for role_name in (
            UserRole.DOCTOR.value,
            UserRole.SPECIALIST.value,
            UserRole.CLINIC_ADMIN.value,
        ):
            recipients.extend(
                self._clinic_repo.list_users(clinic_id, role=role_name)
            )
        seen_ids: set[int] = set()
        for recipient in recipients:
            if recipient.id in seen_ids or not recipient.is_active:
                continue
            seen_ids.add(recipient.id)
            self._notif_repo.create(
                clinic_id=clinic_id,
                recipient_user_id=recipient.id,
                notification_type="cds_escalation_alert",
                title=f"{assessment.final_priority} Priority Triage Escalation",
                body=f"Case {patient_case.case_number} requires {assessment.final_priority} clinician review ({assessment.recommended_specialty}).",
                resource_type="triage_assessment",
                resource_id=assessment.id,
            )
