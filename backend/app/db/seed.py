import logging
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import UserRole, hash_password
from app.models.case import (
    CaseAssignment,
    PatientCase,
    TriageAssessment,
    TriageRule,
    VitalSign,
)
from app.models.clinic import Clinic, User
from app.models.consultation import Consultation, ConsultationMessage
from app.models.governance import AuditLog, Notification
from app.models.patient import Patient, PatientConsent, PatientMedicalHistory
from app.models.specialist import (
    ClinicRoutingPolicy,
    MedicalSpecialty,
    Specialist,
    SpecialistAvailability,
)
from app.models.triage import TriageCase
from app.repositories.rbac_repository import RbacRepository
from app.schemas.triage import VitalsInput
from app.services.triage_service import (
    DECISION_SUPPORT_DISCLAIMER,
    evaluate_triage_decision_support,
)

logger = logging.getLogger("app.seed")


def seed_demo_data(db: Session) -> None:
    """Populate development-only demo accounts across all 5 roles and 2 clinics."""
    existing_clinic = db.scalar(select(Clinic).limit(1))
    if existing_clinic is not None:
        return

    demo_hash = hash_password("DemoPass123!")
    rbac_repo = RbacRepository(db)

    northside = Clinic(
        name="Northside Care Clinic",
        slug="northside-clinic",
        contact_email="admin@northside.example.org",
    )
    metro = Clinic(
        name="Metro Heart & Diagnostics",
        slug="metro-heart",
        contact_email="admin@metroheart.example.org",
    )
    db.add_all([northside, metro])
    db.flush()

    ns_roles = rbac_repo.provision_clinic_roles(northside.id)
    mh_roles = rbac_repo.provision_clinic_roles(metro.id)

    ns_super_admin = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.SUPER_ADMIN.value].id,
        email="superadmin@northside.example.org",
        full_name="Morgan Sterling",
        hashed_password=demo_hash,
        role=UserRole.SUPER_ADMIN.value,
        specialty="Platform Governance",
    )
    ns_admin = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.CLINIC_ADMIN.value].id,
        email="admin@northside.example.org",
        full_name="Elena Vance",
        hashed_password=demo_hash,
        role=UserRole.CLINIC_ADMIN.value,
        specialty="Administration",
    )
    ns_doctor = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.DOCTOR.value].id,
        email="doctor@northside.example.org",
        full_name="Dr. Marcus Cole",
        hashed_password=demo_hash,
        role=UserRole.DOCTOR.value,
        specialty="General Practice",
    )
    ns_cardio = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.SPECIALIST.value].id,
        email="cardio@northside.example.org",
        full_name="Dr. Priya Nair",
        hashed_password=demo_hash,
        role=UserRole.SPECIALIST.value,
        specialty="Cardiology",
    )
    ns_pulm = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.SPECIALIST.value].id,
        email="pulm@northside.example.org",
        full_name="Dr. David Kim",
        hashed_password=demo_hash,
        role=UserRole.SPECIALIST.value,
        specialty="Pulmonology",
    )
    ns_patient_user = User(
        clinic_id=northside.id,
        role_id=ns_roles[UserRole.PATIENT.value].id,
        email="patient@northside.example.org",
        full_name="Jordan Taylor",
        hashed_password=demo_hash,
        role=UserRole.PATIENT.value,
        specialty=None,
    )

    mh_super_admin = User(
        clinic_id=metro.id,
        role_id=mh_roles[UserRole.SUPER_ADMIN.value].id,
        email="superadmin@metroheart.example.org",
        full_name="Morgan Sterling (Metro)",
        hashed_password=demo_hash,
        role=UserRole.SUPER_ADMIN.value,
        specialty="Platform Governance",
    )
    mh_admin = User(
        clinic_id=metro.id,
        role_id=mh_roles[UserRole.CLINIC_ADMIN.value].id,
        email="admin@metroheart.example.org",
        full_name="Sophia Patel",
        hashed_password=demo_hash,
        role=UserRole.CLINIC_ADMIN.value,
        specialty="Administration",
    )
    mh_doctor = User(
        clinic_id=metro.id,
        role_id=mh_roles[UserRole.DOCTOR.value].id,
        email="doctor@metroheart.example.org",
        full_name="Dr. Hannah Reed",
        hashed_password=demo_hash,
        role=UserRole.DOCTOR.value,
        specialty="Internal Medicine",
    )
    mh_spec = User(
        clinic_id=metro.id,
        role_id=mh_roles[UserRole.SPECIALIST.value].id,
        email="neuro@metroheart.example.org",
        full_name="Dr. Liam Brooks",
        hashed_password=demo_hash,
        role=UserRole.SPECIALIST.value,
        specialty="Neurology",
    )
    mh_patient_user = User(
        clinic_id=metro.id,
        role_id=mh_roles[UserRole.PATIENT.value].id,
        email="patient@metroheart.example.org",
        full_name="Claire Bennett",
        hashed_password=demo_hash,
        role=UserRole.PATIENT.value,
        specialty=None,
    )
    db.add_all(
        [
            ns_super_admin,
            ns_admin,
            ns_doctor,
            ns_cardio,
            ns_pulm,
            ns_patient_user,
            mh_super_admin,
            mh_admin,
            mh_doctor,
            mh_spec,
            mh_patient_user,
        ]
    )
    db.flush()

    spec_cardio = MedicalSpecialty(
        clinic_id=northside.id, code="cardiology", name="Cardiology"
    )
    spec_pulm = MedicalSpecialty(
        clinic_id=northside.id, code="pulmonology", name="Pulmonology"
    )
    spec_neuro = MedicalSpecialty(
        clinic_id=metro.id, code="neurology", name="Neurology"
    )
    db.add_all([spec_cardio, spec_pulm, spec_neuro])
    db.flush()

    sp1 = Specialist(
        clinic_id=northside.id,
        user_id=ns_cardio.id,
        specialty_id=spec_cardio.id,
        license_number="MD-NS-4401",
        qualifications="MD, FACC (Cardiovascular Medicine)",
        years_experience=11,
        affiliations=["Northside Care Clinic", "Regional Heart Institute"],
        service_capabilities=["chest tightness", "palpitation", "ecg", "hypertension"],
        working_hours_summary="Mon–Fri 09:00–17:00 UTC",
        max_active_cases=8,
    )
    sp2 = Specialist(
        clinic_id=northside.id,
        user_id=ns_pulm.id,
        specialty_id=spec_pulm.id,
        license_number="MD-NS-4402",
        qualifications="MD, FCCP (Pulmonary & Critical Care)",
        years_experience=9,
        affiliations=["Northside Care Clinic"],
        service_capabilities=["dyspnea", "asthma", "cough", "hypoxemia"],
        working_hours_summary="Tue–Sat 09:00–17:00 UTC",
        max_active_cases=8,
    )
    sp3 = Specialist(
        clinic_id=metro.id,
        user_id=mh_spec.id,
        specialty_id=spec_neuro.id,
        license_number="MD-MH-9101",
        qualifications="MD, PhD (Neurology)",
        years_experience=14,
        affiliations=["Metro Heart & Diagnostics"],
        service_capabilities=["migraine", "seizure", "dizziness", "weakness"],
        working_hours_summary="Mon–Fri 08:00–16:00 UTC",
        max_active_cases=10,
    )
    db.add_all(
        [
            sp1,
            sp2,
            sp3,
            ClinicRoutingPolicy(
                clinic_id=northside.id,
                auto_assign_enabled=False,
                allow_cross_clinic_routing=False,
                default_max_active_cases=8,
            ),
            ClinicRoutingPolicy(
                clinic_id=metro.id,
                auto_assign_enabled=False,
                allow_cross_clinic_routing=False,
                default_max_active_cases=10,
            ),
        ]
    )
    db.flush()

    db.add_all(
        [
            SpecialistAvailability(
                clinic_id=northside.id,
                specialist_id=sp1.id,
                day_of_week=1,
                start_time=time(9, 0),
                end_time=time(17, 0),
            ),
            SpecialistAvailability(
                clinic_id=northside.id,
                specialist_id=sp2.id,
                day_of_week=2,
                start_time=time(9, 0),
                end_time=time(17, 0),
            ),
            TriageRule(
                clinic_id=northside.id,
                code="DEMO_HYPOXEMIA_ALERT",
                version=1,
                name="Hypoxemia Threshold Alert (Demo)",
                description="Flags SpO2 readings below 90% for immediate review.",
                clinical_source="UNVALIDATED DEMONSTRATION RULE — NOT FOR PRODUCTION CLINICAL USE",
                is_unvalidated=True,
                status="active",
                is_active=True,
                condition_json={"spo2_lt": 90},
                priority_delta=45,
                target_acuity="CRITICAL",
                recommended_specialty="Pulmonology",
                created_by_id=ns_doctor.id,
                approved_by_id=ns_doctor.id,
                approved_at=datetime.now(timezone.utc),
                activated_at=datetime.now(timezone.utc),
            ),
            TriageRule(
                clinic_id=northside.id,
                code="DEMO_CHEST_PAIN_HIGH",
                version=1,
                name="Chest Tightness & Tachycardia Escalation (Demo)",
                description="Routes chest tightness/pain with elevated HR to Cardiology.",
                clinical_source="UNVALIDATED DEMONSTRATION RULE — NOT FOR PRODUCTION CLINICAL USE",
                is_unvalidated=True,
                status="active",
                is_active=True,
                condition_json={
                    "any_symptom_keywords": ["chest pain", "chest tightness"],
                    "heart_rate_gte": 105,
                },
                priority_delta=35,
                target_acuity="HIGH",
                recommended_specialty="Cardiology",
                created_by_id=ns_doctor.id,
                approved_by_id=ns_cardio.id,
                approved_at=datetime.now(timezone.utc),
                activated_at=datetime.now(timezone.utc),
            ),
        ]
    )

    p1 = Patient(
        clinic_id=northside.id,
        mrn="NS-1001",
        full_name="Jordan Taylor",
        date_of_birth=date(1984, 6, 14),
        sex="female",
        phone="555-010-1001",
        email="patient@northside.example.org",
        address="410 Oakridge Avenue, Apt 3B",
        emergency_contact_name="Alex Taylor",
        emergency_contact_phone="555-010-9001",
        emergency_contact_relation="Spouse",
        blood_group="A+",
        allergies=["Penicillin"],
        existing_conditions=["Mild Hypertension"],
        current_medications=["Lisinopril 10mg"],
        consent_given=True,
        portal_user_id=ns_patient_user.id,
        created_by_id=ns_doctor.id,
    )
    p2 = Patient(
        clinic_id=northside.id,
        mrn="NS-1002",
        full_name="Arthur Pendelton",
        date_of_birth=date(1962, 11, 2),
        sex="male",
        phone="555-010-1002",
        email="arthur.p@example.org",
        address="88 Cedar Lane",
        emergency_contact_name="Martha Pendelton",
        emergency_contact_phone="555-010-9002",
        emergency_contact_relation="Sister",
        blood_group="O-",
        allergies=["Sulfa drugs"],
        existing_conditions=["Asthma"],
        current_medications=["Albuterol PRN"],
        consent_given=True,
        created_by_id=ns_doctor.id,
    )
    p_metro = Patient(
        clinic_id=metro.id,
        mrn="MH-2001",
        full_name="Claire Bennett",
        date_of_birth=date(1977, 3, 21),
        sex="female",
        phone="555-020-2001",
        email="patient@metroheart.example.org",
        address="1920 Harbor Boulevard",
        emergency_contact_name="Noah Bennett",
        emergency_contact_phone="555-020-9001",
        emergency_contact_relation="Brother",
        blood_group="B+",
        allergies=[],
        existing_conditions=["Migraine"],
        current_medications=["Sumatriptan 50mg PRN"],
        consent_given=True,
        portal_user_id=mh_patient_user.id,
        created_by_id=mh_doctor.id,
    )
    db.add_all([p1, p2, p_metro])
    db.flush()

    db.add_all(
        [
            PatientConsent(
                clinic_id=northside.id,
                patient_id=p1.id,
                consent_type="telemedicine",
                granted=True,
                scope="clinic_care",
                recorded_by_id=ns_doctor.id,
            ),
            PatientMedicalHistory(
                clinic_id=northside.id,
                patient_id=p1.id,
                recorded_by_id=ns_doctor.id,
                category="allergy",
                summary="Penicillin intolerance",
            ),
        ]
    )

    vitals1 = VitalsInput(
        heart_rate=112, bp_systolic=156, bp_diastolic=94, temperature_c=37.1, spo2=96
    )
    eval1 = evaluate_triage_decision_support(
        chief_complaint="Intermittent chest tightness on exertion",
        symptoms=["chest tightness", "palpitation"],
        vitals=vitals1,
        pain_score=6,
    )
    case1 = TriageCase(
        clinic_id=northside.id,
        patient_id=p1.id,
        created_by_id=ns_doctor.id,
        assigned_specialist_id=ns_cardio.id,
        chief_complaint="Intermittent chest tightness on exertion",
        symptoms=["chest tightness", "palpitation"],
        vitals=vitals1.model_dump(),
        pain_score=6,
        duration_hours=12,
        acuity_level=eval1.acuity_level,
        priority_score=eval1.priority_score,
        recommended_specialty=eval1.recommended_specialty,
        red_flags=eval1.red_flags,
        routing_rationale=eval1.routing_rationale,
        decision_support_disclaimer=DECISION_SUPPORT_DISCLAIMER,
        status="routed",
    )
    db.add(case1)
    db.flush()

    pc1 = PatientCase(
        clinic_id=northside.id,
        patient_id=p1.id,
        triage_case_id=case1.id,
        created_by_id=ns_doctor.id,
        case_number="CASE-NS-1001",
        chief_complaint=case1.chief_complaint,
        symptoms=case1.symptoms,
        pain_score=6,
        duration_hours=12,
        status="assigned",
    )
    db.add(pc1)
    db.flush()

    db.add_all(
        [
            VitalSign(
                clinic_id=northside.id,
                patient_id=p1.id,
                patient_case_id=pc1.id,
                recorded_by_id=ns_patient_user.id,
                source="patient_reported",
                heart_rate=98,
                bp_systolic=142,
                bp_diastolic=88,
                temperature_c=36.9,
                spo2=97,
                respiratory_rate=18,
                blood_glucose_mg_dl=118.0,
                height_cm=168.0,
                weight_kg=66.0,
                bmi=23.4,
                abnormal_flags=["Elevated blood pressure reading (142/88 mmHg)"],
                warning_disclaimer="Unvalidated informational threshold flag only; not a medical diagnosis. Licensed clinician evaluation is required.",
                measured_at=datetime.now(timezone.utc) - timedelta(days=2),
            ),
            VitalSign(
                clinic_id=northside.id,
                patient_id=p1.id,
                patient_case_id=pc1.id,
                recorded_by_id=ns_doctor.id,
                source="clinician_measured",
                heart_rate=112,
                bp_systolic=156,
                bp_diastolic=94,
                temperature_c=37.1,
                spo2=96,
                respiratory_rate=20,
                blood_glucose_mg_dl=132.0,
                height_cm=168.0,
                weight_kg=66.0,
                bmi=23.4,
                abnormal_flags=[
                    "Elevated heart rate reading (112 bpm)",
                    "Elevated blood pressure reading (156/94 mmHg)",
                ],
                warning_disclaimer="Unvalidated informational threshold flag only; not a medical diagnosis. Licensed clinician evaluation is required.",
                measured_at=datetime.now(timezone.utc) - timedelta(hours=4),
            ),
            TriageAssessment(
                clinic_id=northside.id,
                patient_id=p1.id,
                patient_case_id=pc1.id,
                assessed_by_id=ns_doctor.id,
                matched_rule_ids=[],
                triggered_rules_detail=[
                    {
                        "rule_code": "DEMO_CHEST_PAIN_HIGH",
                        "version": 1,
                        "rule_name": "Chest Tightness & Tachycardia Escalation (Demo)",
                        "clinical_source": "UNVALIDATED DEMONSTRATION RULE — NOT FOR PRODUCTION CLINICAL USE",
                        "is_unvalidated": True,
                        "target_priority": "HIGH",
                        "recommended_specialty": "Cardiology",
                        "matched_criteria": [
                            "Heart rate (112 bpm) >= 105 bpm",
                            "Matched symptom/observation terms: chest tightness",
                        ],
                    }
                ],
                suggested_priority="HIGH",
                final_priority="HIGH",
                review_status="pending_review",
                requires_manual_triage=False,
                has_critical_alert=False,
                missing_data_flags=[],
                data_reliability_warnings=[],
                emergency_instructions="POTENTIALLY DANGEROUS CLINICAL INDICATORS DETECTED: Do not rely on asynchronous platform review or wait for queued responses. Seek immediate in-person emergency medical evaluation or contact local emergency services immediately.",
                acuity_level=eval1.acuity_level,
                priority_score=eval1.priority_score,
                recommended_specialty=eval1.recommended_specialty,
                red_flags=eval1.red_flags,
                routing_rationale=eval1.routing_rationale,
                decision_support_disclaimer=DECISION_SUPPORT_DISCLAIMER,
            ),
            CaseAssignment(
                clinic_id=northside.id,
                patient_case_id=pc1.id,
                specialist_id=sp1.id,
                assigned_by_id=ns_doctor.id,
                assignment_mode="manual",
                case_priority="HIGH",
                status="assigned",
                is_active=True,
                routing_explanation="Exact specialty match (Cardiology); Capacity 0/8 active cases",
            ),
            Notification(
                clinic_id=northside.id,
                recipient_user_id=ns_cardio.id,
                notification_type="triage_routed",
                title="New URGENT Triage Case",
                body="Case #CASE-NS-1001 routed to Cardiology.",
                resource_type="triage_case",
                resource_id=case1.id,
            ),
            AuditLog(
                clinic_id=northside.id,
                actor_user_id=ns_admin.id,
                actor_role=ns_admin.role,
                action="demo_tenant_seeded",
                resource_type="clinic",
                resource_id=northside.id,
                metadata_json={"clinic_slug": northside.slug},
            ),
        ]
    )

    consult1 = Consultation(
        clinic_id=northside.id,
        patient_id=p1.id,
        triage_case_id=case1.id,
        patient_case_id=pc1.id,
        specialist_id=ns_cardio.id,
        subject="Asynchronous Cardiology Triage Review",
        status="pending_specialist",
    )
    db.add(consult1)
    db.flush()

    db.add(
        ConsultationMessage(
            clinic_id=northside.id,
            consultation_id=consult1.id,
            sender_id=ns_doctor.id,
            sender_role=ns_doctor.role,
            body="Routed intake vitals and prior resting ECG attachment for asynchronous cardiology queue review.",
            is_internal_note=False,
        )
    )
    db.commit()
    logger.info("Seeded development-only demo clinics and all 5 RBAC roles")
