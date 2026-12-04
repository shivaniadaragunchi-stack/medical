from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings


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
    role: str,
    specialty: str | None = None,
) -> dict:
    resp = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": f"{role} User",
            "password": "UserPass123!",
            "role": role,
            "specialty": specialty,
        },
    )
    assert resp.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": slug,
            "email": email,
            "password": "UserPass123!",
        },
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_cds_rule_governance_permissions_versioning_expiry_and_rollback(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic = _register_clinic(client, "cds-gov", "admin@cdsgov.org")
    admin_headers = {"Authorization": f"Bearer {clinic['access_token']}"}
    doc_headers = _create_user_and_login(
        client, "cds-gov", admin_headers, email="doc@cdsgov.org", role="DOCTOR"
    )

    # Admin can author a draft, but CANNOT approve or activate clinical rules (403)
    draft1 = client.post(
        "/api/v1/cds/rules",
        headers=admin_headers,
        json={
            "code": "HYPOXEMIA_CRIT",
            "name": "Severe Hypoxemia Threshold",
            "clinical_source": "Clinic Pulmonology Protocol v1",
            "condition_json": {"spo2_lt": 90},
            "priority_delta": 50,
            "target_acuity": "CRITICAL",
            "recommended_specialty": "Pulmonology",
        },
    )
    assert draft1.status_code == 201
    r1_id = draft1.json()["id"]
    assert draft1.json()["status"] == "draft"
    assert draft1.json()["version"] == 1

    assert (
        client.post(
            f"/api/v1/cds/rules/{r1_id}/submit-review", headers=admin_headers
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/cds/rules/{r1_id}/approve", headers=admin_headers
        ).status_code
        == 403
    )

    # Qualified DOCTOR approves and activates v1
    assert (
        client.post(
            f"/api/v1/cds/rules/{r1_id}/approve", headers=doc_headers
        ).status_code
        == 200
    )
    act1 = client.post(
        f"/api/v1/cds/rules/{r1_id}/activate", headers=doc_headers
    )
    assert act1.status_code == 200
    assert act1.json()["status"] == "active"

    # Author v2 -> approve & activate v2 (auto-retires v1), then rollback to v1
    draft2 = client.post(
        "/api/v1/cds/rules",
        headers=doc_headers,
        json={
            "code": "HYPOXEMIA_CRIT",
            "name": "Severe Hypoxemia Threshold Strict",
            "clinical_source": "Clinic Pulmonology Protocol v2",
            "condition_json": {"spo2_lt": 92},
            "priority_delta": 55,
            "target_acuity": "CRITICAL",
            "recommended_specialty": "Pulmonology",
        },
    )
    assert draft2.status_code == 201
    r2_id = draft2.json()["id"]
    assert draft2.json()["version"] == 2
    assert draft2.json()["parent_rule_id"] == r1_id

    client.post(f"/api/v1/cds/rules/{r2_id}/approve", headers=doc_headers)
    client.post(f"/api/v1/cds/rules/{r2_id}/activate", headers=doc_headers)

    rules_after_v2 = {
        r["id"]: r for r in client.get("/api/v1/cds/rules", headers=doc_headers).json()
    }
    assert rules_after_v2[r1_id]["status"] == "retired"
    assert rules_after_v2[r2_id]["status"] == "active"

    # Non-medical admin cannot rollback
    assert (
        client.post(
            f"/api/v1/cds/rules/{r2_id}/rollback",
            headers=admin_headers,
            json={"reason": "Attempted admin rollback"},
        ).status_code
        == 403
    )

    rb = client.post(
        f"/api/v1/cds/rules/{r2_id}/rollback",
        headers=doc_headers,
        json={"reason": "Threshold too sensitive in outpatient intake"},
    )
    assert rb.status_code == 200
    assert rb.json()["status"] == "rolled_back"

    rules_after_rb = {
        r["id"]: r for r in client.get("/api/v1/cds/rules", headers=doc_headers).json()
    }
    assert rules_after_rb[r1_id]["status"] == "active"

    # UNVALIDATED demo rule cannot be activated in production mode
    demo_draft = client.post(
        "/api/v1/cds/rules",
        headers=doc_headers,
        json={
            "code": "DEMO_RULE",
            "name": "Demo Rule",
            "clinical_source": "Demo",
            "is_unvalidated": True,
            "condition_json": {"heart_rate_gte": 120},
            "priority_delta": 25,
            "target_acuity": "HIGH",
            "recommended_specialty": "Cardiology",
        },
    ).json()
    client.post(
        f"/api/v1/cds/rules/{demo_draft['id']}/approve", headers=doc_headers
    )
    monkeypatch.setattr(settings, "APP_ENV", "production")
    prod_activate = client.post(
        f"/api/v1/cds/rules/{demo_draft['id']}/activate", headers=doc_headers
    )
    assert prod_activate.status_code == 403

    # Expired rule cannot be activated
    expired_draft = client.post(
        "/api/v1/cds/rules",
        headers=doc_headers,
        json={
            "code": "EXPIRED_RULE",
            "name": "Expired Rule",
            "clinical_source": "Archive",
            "condition_json": {"pain_score_gte": 9},
            "priority_delta": 20,
            "target_acuity": "HIGH",
            "recommended_specialty": "General Practice",
            "expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        },
    ).json()
    client.post(
        f"/api/v1/cds/rules/{expired_draft['id']}/approve", headers=doc_headers
    )
    assert (
        client.post(
            f"/api/v1/cds/rules/{expired_draft['id']}/activate",
            headers=doc_headers,
        ).status_code
        == 400
    )


def test_cds_missing_data_manual_triage_evaluation_review_escalation_and_isolation(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "triage-a", "admin@ta.org")
    clinic_b = _register_clinic(client, "triage-b", "admin@tb.org")
    admin_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    admin_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    doc_a = _create_user_and_login(
        client, "triage-a", admin_a, email="doc@ta.org", role="DOCTOR"
    )
    spec_a = _create_user_and_login(
        client,
        "triage-a",
        admin_a,
        email="cardio@ta.org",
        role="SPECIALIST",
        specialty="Cardiology",
    )

    patient_a = client.post(
        "/api/v1/patients",
        headers=doc_a,
        json={
            "full_name": "Evelyn Hart",
            "date_of_birth": "1968-02-14",
            "sex": "female",
            "existing_conditions": ["Coronary Artery Disease"],
            "allergies": ["Aspirin"],
        },
    ).json()

    # 1. With NO active rules yet -> requires_manual_triage=True and flags missing vitals
    no_rules_eval = client.post(
        "/api/v1/cds/evaluate",
        headers=doc_a,
        json={
            "patient_id": patient_a["id"],
            "chief_complaint": "Mild fatigue",
            "symptoms": ["fatigue"],
            "pain_score": 2,
        },
    )
    assert no_rules_eval.status_code == 201
    nr_data = no_rules_eval.json()
    assert nr_data["requires_manual_triage"] is True
    assert len(nr_data["missing_data_flags"]) >= 5
    assert "No vital signs available" in nr_data["data_reliability_warnings"][0]

    # 2. Activate a clinic-approved CRITICAL rule matching history + observations + vitals
    rule = client.post(
        "/api/v1/cds/rules",
        headers=doc_a,
        json={
            "code": "CAD_CHEST_CRIT",
            "name": "Cardiac History + Chest Symptom Critical Rule",
            "clinical_source": "AHA/ACC Outpatient Triage SOP 2026",
            "condition_json": {
                "match_mode": "all",
                "any_history_keywords": ["coronary artery disease"],
                "any_symptom_keywords": ["chest tightness", "diaphoresis"],
                "bp_systolic_gte": 160,
            },
            "priority_delta": 50,
            "target_acuity": "CRITICAL",
            "recommended_specialty": "Cardiology",
        },
    ).json()
    client.post(f"/api/v1/cds/rules/{rule['id']}/approve", headers=doc_a)
    client.post(f"/api/v1/cds/rules/{rule['id']}/activate", headers=doc_a)

    crit_eval = client.post(
        "/api/v1/cds/evaluate",
        headers=doc_a,
        json={
            "patient_id": patient_a["id"],
            "chief_complaint": "Chest tightness at rest",
            "symptoms": ["chest tightness"],
            "clinician_observations": "Visible diaphoresis on video check",
            "vitals": {
                "heart_rate": 118,
                "bp_systolic": 172,
                "bp_diastolic": 98,
                "temperature_c": 37.0,
                "spo2": 95,
            },
            "respiratory_rate": 22,
            "pain_score": 7,
        },
    )
    assert crit_eval.status_code == 201
    ce = crit_eval.json()
    assert ce["suggested_priority"] == "CRITICAL"
    assert ce["final_priority"] == "CRITICAL"
    assert ce["has_critical_alert"] is True
    assert ce["emergency_instructions"] is not None
    assert len(ce["triggered_rules_detail"]) == 1
    assert ce["triggered_rules_detail"][0]["rule_code"] == "CAD_CHEST_CRIT"
    assert (
        ce["triggered_rules_detail"][0]["clinical_source"]
        == "AHA/ACC Outpatient Triage SOP 2026"
    )

    # Escalation notification dispatched to specialist
    notifs = client.get("/api/v1/notifications", headers=spec_a).json()
    assert any(n["notification_type"] == "cds_escalation_alert" for n in notifs)

    # 3. Critical downgrade protection:
    # - CLINIC_ADMIN cannot downgrade CRITICAL (403)
    assert (
        client.post(
            f"/api/v1/cds/assessments/{ce['id']}/review",
            headers=admin_a,
            json={
                "action": "override",
                "new_priority": "LOW",
                "reason": "Admin trying to downgrade critical alert",
                "acknowledge_critical_alert": True,
            },
        ).status_code
        == 403
    )

    # - Doctor without acknowledge_critical_alert=True is blocked (400)
    assert (
        client.post(
            f"/api/v1/cds/assessments/{ce['id']}/review",
            headers=doc_a,
            json={
                "action": "override",
                "new_priority": "HIGH",
                "reason": "Repeat cuff BP normal after rest",
                "acknowledge_critical_alert": False,
            },
        ).status_code
        == 400
    )

    # - Doctor WITH acknowledgement + detailed reason succeeds, preserving immutable decision
    downgrade_ok = client.post(
        f"/api/v1/cds/assessments/{ce['id']}/review",
        headers=doc_a,
        json={
            "action": "override",
            "new_priority": "HIGH",
            "reason": "Repeat calibrated clinic cuff BP 132/82 and chest discomfort resolved on follow-up",
            "acknowledge_critical_alert": True,
        },
    )
    assert downgrade_ok.status_code == 200
    assert downgrade_ok.json()["final_priority"] == "HIGH"
    assert downgrade_ok.json()["review_status"] == "overridden"
    assert len(downgrade_ok.json()["decisions"]) == 1

    # Specialist escalates back to CRITICAL
    esc_ok = client.post(
        f"/api/v1/cds/assessments/{ce['id']}/review",
        headers=spec_a,
        json={
            "action": "escalate",
            "new_priority": "CRITICAL",
            "reason": "Prior CAD warrants immediate emergency evaluation",
        },
    )
    assert esc_ok.status_code == 200
    assert esc_ok.json()["final_priority"] == "CRITICAL"
    assert len(esc_ok.json()["decisions"]) == 2

    # 4. Cross-clinic isolation
    assert client.get("/api/v1/cds/rules", headers=admin_b).json() == []
    assert client.get("/api/v1/cds/assessments", headers=admin_b).json() == []
    assert (
        client.post(
            f"/api/v1/cds/assessments/{ce['id']}/review",
            headers=admin_b,
            json={
                "action": "confirm",
                "reason": "Cross-clinic tampering",
            },
        ).status_code
        == 404
    )
