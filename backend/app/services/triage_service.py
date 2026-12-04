import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.clinic import User
from app.models.triage import TriageCase
from app.repositories.clinic_repository import ClinicRepository
from app.repositories.clinical_repository import (
    ClinicalCaseRepository,
    SpecialistRepository,
)
from app.repositories.governance_repository import (
    AuditLogRepository,
    NotificationRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.repositories.triage_repository import TriageRepository
from app.schemas.triage import TriageCaseCreate, TriageCaseUpdate, VitalsInput

DECISION_SUPPORT_DISCLAIMER = (
    "Clinical decision support for triage prioritization and specialist routing only. "
    "Not a medical diagnosis; licensed clinician evaluation is required."
)


@dataclass(frozen=True)
class TriageAssessmentResult:
    acuity_level: str
    priority_score: int
    recommended_specialty: str
    red_flags: list[str]
    routing_rationale: str


def evaluate_triage_decision_support(
    *,
    chief_complaint: str,
    symptoms: list[str],
    vitals: VitalsInput,
    pain_score: int,
) -> TriageAssessmentResult:
    """
    Deterministic clinical decision-support triage & specialist routing engine.

    Evaluates vital-sign thresholds, pain severity, and symptom keywords to
    prioritize intake queues and route to an appropriate specialist. Never produces
    a clinical diagnosis.
    """
    score = 15
    red_flags: list[str] = []
    rationale_parts: list[str] = []

    text_blob = " ".join([chief_complaint, *symptoms]).lower()

    if vitals.spo2 is not None:
        if vitals.spo2 < 90:
            score += 45
            red_flags.append(f"Hypoxemia alert (SpO2 {vitals.spo2}%)")
        elif vitals.spo2 < 94:
            score += 20
            red_flags.append(f"Borderline oxygen saturation (SpO2 {vitals.spo2}%)")

    if vitals.bp_systolic is not None:
        if vitals.bp_systolic >= 180 or vitals.bp_systolic < 90:
            score += 35
            red_flags.append(f"Critical systolic BP ({vitals.bp_systolic} mmHg)")
        elif vitals.bp_systolic >= 150:
            score += 15
            rationale_parts.append("elevated systolic blood pressure")

    if vitals.heart_rate is not None:
        if vitals.heart_rate >= 130 or vitals.heart_rate <= 45:
            score += 30
            red_flags.append(f"Marked heart rate abnormality ({vitals.heart_rate} bpm)")
        elif vitals.heart_rate >= 105:
            score += 12
            rationale_parts.append("mild tachycardia")

    if vitals.temperature_c is not None:
        if vitals.temperature_c >= 39.5 or vitals.temperature_c < 35.0:
            score += 25
            red_flags.append(
                f"Significant temperature abnormality ({vitals.temperature_c} C)"
            )
        elif vitals.temperature_c >= 38.0:
            score += 10
            rationale_parts.append("fever present")

    if pain_score >= 8:
        score += 20
        red_flags.append(f"Severe pain reported ({pain_score}/10)")
    elif pain_score >= 5:
        score += 10

    cardiac_terms = ("chest pain", "chest tightness", "palpitation", "angina", "ecg")
    pulm_terms = ("shortness of breath", "dyspnea", "wheezing", "cough", "asthma")
    neuro_terms = (
        "slurred speech",
        "weakness",
        "numbness",
        "seizure",
        "migraine",
        "dizziness",
        "vision",
    )
    ortho_terms = ("fracture", "joint", "knee", "back pain", "sprain", "swelling")
    derm_terms = ("rash", "lesion", "hives", "skin", "itching")

    recommended_specialty = "General Practice"
    if any(term in text_blob for term in cardiac_terms):
        recommended_specialty = "Cardiology"
        score += 20
        if "chest pain" in text_blob:
            red_flags.append("Chest discomfort flag requires prompt clinician review")
    elif any(term in text_blob for term in pulm_terms):
        recommended_specialty = "Pulmonology"
        score += 15
        if "shortness of breath" in text_blob:
            red_flags.append("Respiratory distress symptom reported")
    elif any(term in text_blob for term in neuro_terms):
        recommended_specialty = "Neurology"
        score += 18
        if "slurred speech" in text_blob or "weakness" in text_blob:
            red_flags.append("Acute neurological red-flag symptom reported")
    elif any(term in text_blob for term in ortho_terms):
        recommended_specialty = "Orthopedics"
        score += 8
    elif any(term in text_blob for term in derm_terms):
        recommended_specialty = "Dermatology"
        score += 5

    bounded_score = min(100, score)

    if bounded_score >= 75 or len(red_flags) >= 2:
        acuity_level = "emergency"
        if recommended_specialty == "General Practice" and bounded_score >= 85:
            recommended_specialty = "Emergency Medicine"
    elif bounded_score >= 50 or len(red_flags) == 1:
        acuity_level = "urgent"
    elif bounded_score >= 30:
        acuity_level = "semi_urgent"
    else:
        acuity_level = "routine"

    if not rationale_parts and not red_flags:
        rationale = (
            f"Routine intake scored {bounded_score}/100; routed to "
            f"{recommended_specialty} queue for asynchronous/scheduled clinician review."
        )
    else:
        factors = [*red_flags, *rationale_parts]
        rationale = (
            f"Priority score {bounded_score}/100 ({acuity_level.replace('_', ' ')}) "
            f"based on: {'; '.join(factors)}. Recommended routing: {recommended_specialty}."
        )

    return TriageAssessmentResult(
        acuity_level=acuity_level,
        priority_score=bounded_score,
        recommended_specialty=recommended_specialty,
        red_flags=red_flags,
        routing_rationale=rationale,
    )


class TriageService:
    """Tenant-isolated service for decision-support triage, normalized cases, and routing."""

    def __init__(
        self,
        triage_repo: TriageRepository,
        patient_repo: PatientRepository,
        clinic_repo: ClinicRepository,
        case_repo: ClinicalCaseRepository | None = None,
        specialist_repo: SpecialistRepository | None = None,
        notif_repo: NotificationRepository | None = None,
        audit_repo: AuditLogRepository | None = None,
    ) -> None:
        self._triage_repo = triage_repo
        self._patient_repo = patient_repo
        self._clinic_repo = clinic_repo
        db = triage_repo._db
        self._case_repo = case_repo or ClinicalCaseRepository(db)
        self._specialist_repo = specialist_repo or SpecialistRepository(db)
        self._notif_repo = notif_repo or NotificationRepository(db)
        self._audit = audit_repo or AuditLogRepository(db)

    def list_cases(self, current_user: User) -> list[TriageCase]:
        if current_user.role == UserRole.PATIENT.value:
            patients = self._patient_repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
            return self._triage_repo.list_by_clinic(
                current_user.clinic_id, patient_ids=[p.id for p in patients]
            )
        return self._triage_repo.list_by_clinic(current_user.clinic_id)

    def get_case(self, current_user: User, case_id: int) -> TriageCase:
        case = self._triage_repo.get_by_id(current_user.clinic_id, case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Triage case not found in this clinic",
            )
        if current_user.role == UserRole.PATIENT.value:
            patient = self._patient_repo.get_by_id(
                current_user.clinic_id, case.patient_id
            )
            if patient is None or patient.portal_user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to another patient's triage case",
                )
        return case

    def create_case(
        self, current_user: User, payload: TriageCaseCreate
    ) -> TriageCase:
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
                detail="Patients may only submit triage for their own record",
            )

        assessment = evaluate_triage_decision_support(
            chief_complaint=payload.chief_complaint,
            symptoms=payload.symptoms,
            vitals=payload.vitals,
            pain_score=payload.pain_score,
        )

        specialist_user_id = payload.assigned_specialist_id
        if specialist_user_id is not None:
            specialist_user = self._clinic_repo.get_user_by_id(
                current_user.clinic_id, specialist_user_id
            )
            if (
                specialist_user is None
                or specialist_user.role != UserRole.SPECIALIST.value
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned specialist not found in this clinic",
                )
        else:
            specialists = self._clinic_repo.list_users(
                current_user.clinic_id, role=UserRole.SPECIALIST.value
            )
            for candidate in specialists:
                if (
                    candidate.specialty
                    and candidate.specialty.lower()
                    == assessment.recommended_specialty.lower()
                ):
                    specialist_user_id = candidate.id
                    break

        initial_status = "routed" if specialist_user_id is not None else "open"

        triage_case = self._triage_repo.create(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            created_by_id=current_user.id,
            assigned_specialist_id=specialist_user_id,
            chief_complaint=payload.chief_complaint,
            symptoms=payload.symptoms,
            vitals=payload.vitals.model_dump(),
            pain_score=payload.pain_score,
            duration_hours=payload.duration_hours,
            acuity_level=assessment.acuity_level,
            priority_score=assessment.priority_score,
            recommended_specialty=assessment.recommended_specialty,
            red_flags=assessment.red_flags,
            routing_rationale=assessment.routing_rationale,
            decision_support_disclaimer=DECISION_SUPPORT_DISCLAIMER,
            status=initial_status,
        )

        # Persist normalized patient_cases, vital_signs, triage_assessments, and case_assignments
        patient_case = self._case_repo.create_patient_case(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            triage_case_id=triage_case.id,
            created_by_id=current_user.id,
            case_number=f"CASE-{current_user.clinic_id}-{uuid.uuid4().hex[:8].upper()}",
            chief_complaint=payload.chief_complaint,
            symptoms=payload.symptoms,
            pain_score=payload.pain_score,
            duration_hours=payload.duration_hours,
            status="assigned" if specialist_user_id else "triaged",
        )
        self._case_repo.add_vital_sign(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            patient_case_id=patient_case.id,
            recorded_by_id=current_user.id,
            heart_rate=payload.vitals.heart_rate,
            bp_systolic=payload.vitals.bp_systolic,
            bp_diastolic=payload.vitals.bp_diastolic,
            temperature_c=payload.vitals.temperature_c,
            spo2=payload.vitals.spo2,
        )
        self._case_repo.add_triage_assessment(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            patient_case_id=patient_case.id,
            assessed_by_id=current_user.id,
            matched_rule_ids=[],
            acuity_level=assessment.acuity_level,
            priority_score=assessment.priority_score,
            recommended_specialty=assessment.recommended_specialty,
            red_flags=assessment.red_flags,
            routing_rationale=assessment.routing_rationale,
            decision_support_disclaimer=DECISION_SUPPORT_DISCLAIMER,
        )
        if specialist_user_id is not None:
            spec_profile = self._specialist_repo.get_specialist_by_user(
                current_user.clinic_id, specialist_user_id
            )
            if spec_profile is not None:
                self._case_repo.add_case_assignment(
                    clinic_id=current_user.clinic_id,
                    patient_case_id=patient_case.id,
                    specialist_id=spec_profile.id,
                    assigned_by_id=current_user.id,
                    status="assigned",
                )
            self._notif_repo.create(
                clinic_id=current_user.clinic_id,
                recipient_user_id=specialist_user_id,
                notification_type="triage_routed",
                title=f"New {assessment.acuity_level.upper()} Triage Case",
                body=f"Case #{patient_case.case_number} routed to {assessment.recommended_specialty}.",
                resource_type="triage_case",
                resource_id=triage_case.id,
            )

        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="triage_assessed",
            resource_type="triage_case",
            resource_id=triage_case.id,
            metadata_json={
                "acuity_level": assessment.acuity_level,
                "priority_score": assessment.priority_score,
                "recommended_specialty": assessment.recommended_specialty,
            },
        )
        return triage_case

    def update_case(
        self, current_user: User, case_id: int, payload: TriageCaseUpdate
    ) -> TriageCase:
        if current_user.role == UserRole.PATIENT.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clinical staff can update triage routing or status",
            )
        case = self.get_case(current_user, case_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "assigned_specialist_id" in updates
            and updates["assigned_specialist_id"] is not None
        ):
            specialist = self._clinic_repo.get_user_by_id(
                current_user.clinic_id, int(updates["assigned_specialist_id"])
            )
            if specialist is None or specialist.role != UserRole.SPECIALIST.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned specialist not found in this clinic",
                )
        updated = self._triage_repo.update(case, updates)
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="triage_updated",
            resource_type="triage_case",
            resource_id=updated.id,
            metadata_json={"status": updated.status},
        )
        return updated
