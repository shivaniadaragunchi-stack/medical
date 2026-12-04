from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.clinic import User


def _register_clinic(client: TestClient, slug: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-clinic",
        json={
            "clinic_name": f"Clinic {slug}",
            "clinic_slug": slug,
            "contact_email": email,
            "admin_full_name": f"Admin {slug}",
            "admin_email": email,
            "admin_password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _create_user_and_login(
    client: TestClient,
    slug: str,
    admin_headers: dict,
    *,
    email: str,
    full_name: str,
    role: str,
    specialty: str | None = None,
) -> tuple[dict, dict]:
    created = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": full_name,
            "password": "UserPass123!",
            "role": role,
            "specialty": specialty,
        },
    )
    assert created.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": slug,
            "email": email,
            "password": "UserPass123!",
        },
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return created.json(), headers


def test_specialist_crud_schedules_leaves_search_and_rbac(
    client: TestClient, db_session: Session
) -> None:
    clinic = _register_clinic(client, "spec-crud", "admin@spec.org")
    admin_headers = {"Authorization": f"Bearer {clinic['access_token']}"}

    doc_user, doc_headers = _create_user_and_login(
        client,
        "spec-crud",
        admin_headers,
        email="doc@spec.org",
        full_name="Dr. Elena Vance",
        role="DOCTOR",
    )
    spec_user_resp, spec_headers = _create_user_and_login(
        client,
        "spec-crud",
        admin_headers,
        email="neuro@spec.org",
        full_name="Dr. Maya Lin",
        role="SPECIALIST",
        specialty="Neurology",
    )

    # Non-admin doctor cannot create a specialist profile or update routing policy
    forbidden_create = client.post(
        "/api/v1/specialists",
        headers=doc_headers,
        json={
            "user_id": doc_user["id"],
            "specialty_name": "Internal Medicine",
        },
    )
    assert forbidden_create.status_code == 403

    forbidden_policy = client.put(
        "/api/v1/specialists/policy/routing",
        headers=doc_headers,
        json={
            "auto_assign_enabled": True,
            "allow_cross_clinic_routing": False,
            "default_max_active_cases": 8,
        },
    )
    assert forbidden_policy.status_code == 403

    # Create a TRIAGE_NURSE and switch role directly so no specialist row exists yet, exercising POST /specialists
    promoted_user, _ = _create_user_and_login(
        client,
        "spec-crud",
        admin_headers,
        email="promoted@spec.org",
        full_name="Dr. Arjun Patel",
        role="TRIAGE_NURSE",
    )
    user_row = db_session.get(User, promoted_user["id"])
    assert user_row is not None
    user_row.role = "specialist"
    db_session.commit()

    # Admin creates specialist profile for promoted user (and duplicate on doc_user returns 409)
    dup_create = client.post(
        "/api/v1/specialists",
        headers=admin_headers,
        json={"user_id": doc_user["id"], "specialty_name": "Internal Medicine"},
    )
    assert dup_create.status_code == 409

    created_spec = client.post(
        "/api/v1/specialists",
        headers=admin_headers,
        json={
            "user_id": promoted_user["id"],
            "specialty_name": "Cardiology",
            "license_number": "SPEC-CA-901",
            "qualifications": "MD, FACC",
            "years_experience": 11,
            "affiliations": ["Westside Cardiac Institute"],
            "service_capabilities": ["ECG Review", "Arrhythmia Triage"],
            "working_hours_summary": "Mon-Fri 08:00-17:00 UTC",
            "max_daily_cases": 15,
            "max_active_cases": 5,
            "is_accepting_cases": True,
            "is_active": True,
        },
    )
    assert created_spec.status_code == 201
    cardio = created_spec.json()
    assert cardio["specialty_code"] == "cardiology"
    assert cardio["qualifications"] == "MD, FACC"
    assert cardio["max_active_cases"] == 5

    # Specialist created via clinic/users can view /specialists/me and update own profile
    my_prof = client.get("/api/v1/specialists/me", headers=spec_headers)
    assert my_prof.status_code == 200
    neuro_id = my_prof.json()["id"]
    assert my_prof.json()["user_id"] == spec_user_resp["id"]

    # Doctor cannot edit another specialist's profile
    assert (
        client.patch(
            f"/api/v1/specialists/{neuro_id}",
            headers=doc_headers,
            json={"years_experience": 20},
        ).status_code
        == 403
    )

    # Specialist updates own capabilities and adds availability + leave
    updated = client.patch(
        f"/api/v1/specialists/{neuro_id}",
        headers=spec_headers,
        json={
            "qualifications": "MD, FAAN",
            "years_experience": 9,
            "service_capabilities": ["Migraine", "Stroke Screen"],
            "working_hours_summary": "Mon-Thu 09:00-17:00 UTC",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["qualifications"] == "MD, FAAN"

    # Invalid availability end <= start returns 422
    assert (
        client.post(
            f"/api/v1/specialists/{neuro_id}/availability",
            headers=spec_headers,
            json={
                "day_of_week": 1,
                "start_time": "17:00:00",
                "end_time": "09:00:00",
                "timezone": "UTC",
                "slot_type": "regular",
            },
        ).status_code
        == 422
    )

    slot = client.post(
        f"/api/v1/specialists/{neuro_id}/availability",
        headers=spec_headers,
        json={
            "day_of_week": 1,
            "start_time": "09:00:00",
            "end_time": "17:00:00",
            "timezone": "UTC",
            "slot_type": "regular",
        },
    )
    assert slot.status_code == 201
    slot_id = slot.json()["id"]

    # Add leave covering today -> specialist filtered out from available_only=true
    today = date.today()
    leave = client.post(
        f"/api/v1/specialists/{neuro_id}/leaves",
        headers=spec_headers,
        json={
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=2)).isoformat(),
            "reason": "Annual Clinical Conference",
        },
    )
    assert leave.status_code == 201
    leave_id = leave.json()["id"]

    avail_list = client.get(
        "/api/v1/specialists?available_only=true", headers=admin_headers
    ).json()
    assert all(s["id"] != neuro_id for s in avail_list)

    # Cancel leave + delete slot
    cancelled = client.post(
        f"/api/v1/specialists/{neuro_id}/leaves/{leave_id}/cancel",
        headers=spec_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    search_ecg = client.get(
        "/api/v1/specialists?q=ECG&available_only=true", headers=admin_headers
    ).json()
    assert len(search_ecg) == 1
    assert search_ecg[0]["id"] == cardio["id"]

    del_slot = client.delete(
        f"/api/v1/specialists/{neuro_id}/availability/{slot_id}",
        headers=spec_headers,
    )
    assert del_slot.status_code == 204


def test_intelligent_routing_policy_exclusions_capacity_consent_critical_and_isolation(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "route-a", "admin@ra.org")
    clinic_b = _register_clinic(client, "route-b", "admin@rb.org")
    admin_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    admin_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    doc_user, doc_a = _create_user_and_login(
        client,
        "route-a",
        admin_a,
        email="doc@ra.org",
        full_name="Dr. Primary Care",
        role="DOCTOR",
    )
    _, cardio1_headers = _create_user_and_login(
        client,
        "route-a",
        admin_a,
        email="cardio1@ra.org",
        full_name="Dr. Cardio Primary",
        role="SPECIALIST",
        specialty="Cardiology",
    )
    _, cardio2_headers = _create_user_and_login(
        client,
        "route-a",
        admin_a,
        email="cardio2@ra.org",
        full_name="Dr. Cardio Leave",
        role="SPECIALIST",
        specialty="Cardiology",
    )
    _, spec_b_headers = _create_user_and_login(
        client,
        "route-b",
        admin_b,
        email="cardio@rb.org",
        full_name="Dr. Clinic B Cardio",
        role="SPECIALIST",
        specialty="Cardiology",
    )

    cardio1 = client.get("/api/v1/specialists/me", headers=cardio1_headers).json()
    cardio2 = client.get("/api/v1/specialists/me", headers=cardio2_headers).json()
    spec_b = client.get("/api/v1/specialists/me", headers=spec_b_headers).json()

    # Configure cardio1 with max_active_cases=1 and capability match; put cardio2 on leave
    client.patch(
        f"/api/v1/specialists/{cardio1['id']}",
        headers=admin_a,
        json={
            "max_active_cases": 1,
            "years_experience": 12,
            "service_capabilities": ["Chest pain", "Acute ECG"],
        },
    )
    client.post(
        f"/api/v1/specialists/{cardio2['id']}/leaves",
        headers=admin_a,
        json={
            "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=1)).isoformat(),
            "reason": "Medical Leave",
        },
    )

    # Fallback General Practice specialist already auto-provisioned for DOCTOR user
    gp_spec = client.get("/api/v1/specialists/me", headers=doc_a).json()
    client.patch(
        f"/api/v1/specialists/{gp_spec['id']}",
        headers=admin_a,
        json={"years_experience": 4, "max_active_cases": 5},
    )

    # Register two patients (patient2 without care consent initially)
    patient1 = client.post(
        "/api/v1/patients",
        headers=doc_a,
        json={
            "full_name": "Arthur Pendelton",
            "date_of_birth": "1962-05-12",
            "sex": "male",
            "consent_given": True,
        },
    ).json()
    patient2 = client.post(
        "/api/v1/patients",
        headers=doc_a,
        json={
            "full_name": "Beatrice Vance",
            "date_of_birth": "1974-09-03",
            "sex": "female",
            "consent_given": False,
        },
    ).json()

    # Activate a CRITICAL cardiology rule so CDS classifies chest pain with low SpO2 as CRITICAL
    rule = client.post(
        "/api/v1/cds/rules",
        headers=doc_a,
        json={
            "code": "ACUTE_CHEST_SPO2",
            "name": "Chest Pain + Hypoxemia Rule",
            "clinical_source": "AHA Chest Pain Protocol 2026",
            "condition_json": {
                "match_mode": "all",
                "any_symptom_keywords": ["chest pain"],
                "spo2_lt": 92,
            },
            "priority_delta": 50,
            "target_acuity": "CRITICAL",
            "recommended_specialty": "Cardiology",
        },
    ).json()
    client.post(f"/api/v1/cds/rules/{rule['id']}/approve", headers=doc_a)
    client.post(f"/api/v1/cds/rules/{rule['id']}/activate", headers=doc_a)

    eval1 = client.post(
        "/api/v1/cds/evaluate",
        headers=doc_a,
        json={
            "patient_id": patient1["id"],
            "chief_complaint": "Acute chest pain with shortness of breath",
            "symptoms": ["chest pain"],
            "vitals": {"spo2": 88, "heart_rate": 116, "bp_systolic": 165, "bp_diastolic": 95},
        },
    ).json()
    case1_id = eval1["patient_case_id"]
    assert eval1["final_priority"] == "CRITICAL"

    eval2 = client.post(
        "/api/v1/cds/evaluate",
        headers=doc_a,
        json={
            "patient_id": patient2["id"],
            "chief_complaint": "Chest pain evaluation",
            "symptoms": ["chest pain"],
            "vitals": {"spo2": 89, "heart_rate": 110, "bp_systolic": 150, "bp_diastolic": 92},
        },
    ).json()
    case2_id = eval2["patient_case_id"]

    # 1. Default clinic policy has auto_assign_enabled=False -> route_case requires human confirmation
    rec_resp = client.get(
        f"/api/v1/routing/cases/{case1_id}/recommendations", headers=doc_a
    )
    assert rec_resp.status_code == 200
    rec = rec_resp.json()
    assert rec["case_priority"] == "CRITICAL"
    assert rec["requires_human_confirmation"] is True
    assert rec["emergency_instructions"] is not None
    assert rec["monitoring_warning"] is not None
    assert rec["eligible_candidates"][0]["specialist_id"] == cardio1["id"]
    assert "Exact specialty match" in rec["eligible_candidates"][0]["explanation"]
    assert any(
        ex["specialist_id"] == cardio2["id"]
        and "active leave" in " ".join(ex["reasons"]).lower()
        for ex in rec["excluded_candidates"]
    )

    route_confirm = client.post(
        f"/api/v1/routing/cases/{case1_id}/route", headers=doc_a
    )
    assert route_confirm.status_code == 200
    assert route_confirm.json()["assignment_created"] is False
    assert route_confirm.json()["requires_human_confirmation"] is True

    # 2. Enable auto_assign_enabled=True and route case1 automatically
    pol = client.put(
        "/api/v1/specialists/policy/routing",
        headers=admin_a,
        json={
            "auto_assign_enabled": True,
            "allow_cross_clinic_routing": False,
            "default_max_active_cases": 5,
        },
    )
    assert pol.status_code == 200
    assert pol.json()["auto_assign_enabled"] is True

    auto_routed = client.post(
        f"/api/v1/routing/cases/{case1_id}/route", headers=doc_a
    )
    assert auto_routed.status_code == 200
    auto_data = auto_routed.json()
    assert auto_data["assignment_created"] is True
    a1 = auto_data["assignment"]
    assert a1["specialist_id"] == cardio1["id"]
    assert a1["assignment_mode"] == "auto_policy"
    assert a1["case_priority"] == "CRITICAL"
    assert a1["monitoring_warning"] is not None
    assert a1["emergency_instructions"] is not None

    # 3. Duplicate active assignment on case1 returns 409 Conflict
    dup_assign = client.post(
        f"/api/v1/routing/cases/{case1_id}/assign",
        headers=doc_a,
        json={"specialist_id": gp_spec["id"], "notes": "Duplicate check"},
    )
    assert dup_assign.status_code == 409

    # 4. Patient without active care consent is blocked with 403
    no_consent = client.post(
        f"/api/v1/routing/cases/{case2_id}/assign",
        headers=doc_a,
        json={"specialist_id": gp_spec["id"], "notes": "Missing consent check"},
    )
    assert no_consent.status_code == 403

    # Grant care consent for patient2
    consent_grant = client.post(
        f"/api/v1/patients/{patient2['id']}/consents",
        headers=doc_a,
        json={"consent_type": "telemedicine", "granted": True, "notes": "Signed verbally"},
    )
    assert consent_grant.status_code == 201

    # 5. cardio1 has max_active_cases=1 -> assigning case2 to cardio1 hits 409 capacity limit
    at_capacity = client.post(
        f"/api/v1/routing/cases/{case2_id}/assign",
        headers=doc_a,
        json={"specialist_id": cardio1["id"], "notes": "Capacity test"},
    )
    assert at_capacity.status_code == 409
    assert "workload limit" in at_capacity.json()["detail"].lower()

    # Cross-clinic specialist assignment (Clinic B specialist on Clinic A case) is blocked (404/403)
    cross_spec = client.post(
        f"/api/v1/routing/cases/{case2_id}/assign",
        headers=doc_a,
        json={"specialist_id": spec_b["id"], "notes": "Cross-clinic test"},
    )
    assert cross_spec.status_code == 404

    # Cross-clinic admin cannot view or modify Clinic A recommendations, specialists, or assignments
    assert (
        client.get(
            f"/api/v1/routing/cases/{case1_id}/recommendations", headers=admin_b
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/specialists/{cardio1['id']}", headers=admin_b
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/routing/assignments/{a1['id']}/accept", headers=spec_b_headers
        ).status_code
        == 404
    )

    # 6. Assignment lifecycle: accept -> reassign (preserves history) -> reject -> escalate -> unassign -> manual -> complete
    accepted = client.post(
        f"/api/v1/routing/assignments/{a1['id']}/accept", headers=cardio1_headers
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    # Reassign case1 from cardio1 to gp_spec -> old assignment inactive ("reassigned"), new active
    reassigned = client.post(
        f"/api/v1/routing/assignments/{a1['id']}/reassign",
        headers=doc_a,
        json={"new_specialist_id": gp_spec["id"], "reason": "Subspecialty balancing required"},
    )
    assert reassigned.status_code == 200
    a2 = reassigned.json()
    assert a2["specialist_id"] == gp_spec["id"]
    assert a2["is_active"] is True

    # Historical check shows both assignment rows for case1
    history = client.get(
        f"/api/v1/routing/assignments?active_only=false", headers=doc_a
    ).json()
    case1_rows = [r for r in history if r["patient_case_id"] == case1_id]
    assert len(case1_rows) == 2
    assert any(r["id"] == a1["id"] and not r["is_active"] and r["status"] == "reassigned" for r in case1_rows)

    # cardio1 capacity freed up after reassignment -> now assign case2 manually to cardio1
    manual_case2 = client.post(
        f"/api/v1/routing/cases/{case2_id}/assign",
        headers=doc_a,
        json={"specialist_id": cardio1["id"], "notes": "Manual assignment after capacity freed"},
    )
    assert manual_case2.status_code == 201
    c2_assign_id = manual_case2.json()["id"]

    # Reject with reason frees capacity and marks inactive
    rejected = client.post(
        f"/api/v1/routing/assignments/{c2_assign_id}/reject",
        headers=cardio1_headers,
        json={"reason": "Requires interventional cath availability"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["is_active"] is False

    # Escalate GP assignment on case1 back to cardio1 with CRITICAL urgency
    escalated = client.post(
        f"/api/v1/routing/assignments/{a2['id']}/escalate",
        headers=doc_a,
        json={
            "new_priority": "CRITICAL",
            "target_specialist_id": cardio1["id"],
            "reason": "Escalated chest discomfort during triage call",
        },
    )
    assert escalated.status_code == 200
    a3 = escalated.json()
    assert a3["specialist_id"] == cardio1["id"]
    assert a3["case_priority"] == "CRITICAL"
    assert a3["monitoring_warning"] is not None

    # Complete assignment by assigned specialist
    completed = client.post(
        f"/api/v1/routing/assignments/{a3['id']}/complete", headers=cardio1_headers
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["is_active"] is False

    # Assign case2 to GP and then unassign with reason
    re_case2 = client.post(
        f"/api/v1/routing/cases/{case2_id}/assign",
        headers=doc_a,
        json={"specialist_id": gp_spec["id"], "notes": "Interim review"},
    ).json()
    unassigned = client.post(
        f"/api/v1/routing/assignments/{re_case2['id']}/unassign",
        headers=doc_a,
        json={"reason": "Patient rescheduled consultation"},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["status"] == "unassigned"
    assert unassigned.json()["is_active"] is False
