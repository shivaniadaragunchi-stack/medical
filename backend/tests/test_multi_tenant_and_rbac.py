from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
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


def test_strict_tenant_isolation_read_modify_delete_across_clinics(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "alpha-clinic", "admin@alpha.org")
    clinic_b = _register_clinic(client, "beta-clinic", "admin@beta.org")

    headers_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    # Clinic A creates a patient, medical history, triage case, document, and consultation
    p_resp = client.post(
        "/api/v1/patients",
        headers=headers_a,
        json={
            "mrn": "A-001",
            "full_name": "Alice Alpha",
            "date_of_birth": "1990-01-15",
            "sex": "female",
        },
    )
    assert p_resp.status_code == 201
    patient_id = p_resp.json()["id"]

    hist_resp = client.post(
        f"/api/v1/patients/{patient_id}/histories",
        headers=headers_a,
        json={"category": "allergy", "summary": "Latex sensitivity"},
    )
    assert hist_resp.status_code == 201

    t_resp = client.post(
        "/api/v1/triage",
        headers=headers_a,
        json={
            "patient_id": patient_id,
            "chief_complaint": "Mild cough",
            "symptoms": ["cough"],
            "vitals": {"spo2": 98, "heart_rate": 78},
            "pain_score": 2,
        },
    )
    assert t_resp.status_code == 201
    triage_id = t_resp.json()["id"]

    doc_resp = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(patient_id), "category": "lab_report"},
        files={"file": ("cbc.pdf", b"%PDF-1.4\nWBC 6.2", "application/pdf")},
    )
    assert doc_resp.status_code == 201
    doc_id = doc_resp.json()["id"]

    consult_resp = client.post(
        "/api/v1/consultations",
        headers=headers_a,
        json={
            "patient_id": patient_id,
            "triage_case_id": triage_id,
            "subject": "Alpha Follow-up",
            "initial_message": "Review CBC",
        },
    )
    assert consult_resp.status_code == 201
    consult_id = consult_resp.json()["id"]

    # Clinic B cannot READ Clinic A's data
    assert client.get("/api/v1/patients", headers=headers_b).json() == []
    assert client.get(f"/api/v1/patients/{patient_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/patients/{patient_id}/histories", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/triage/{triage_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/documents", headers=headers_b).json() == []
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/consultations/{consult_id}", headers=headers_b).status_code == 404

    # Clinic B cannot MODIFY Clinic A's data
    assert (
        client.patch(
            f"/api/v1/patients/{patient_id}",
            headers=headers_b,
            json={"full_name": "Tampered Name"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/triage/{triage_id}",
            headers=headers_b,
            json={"status": "resolved"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/consultations/{consult_id}/messages",
            headers=headers_b,
            json={"body": "Cross-tenant injection"},
        ).status_code
        == 404
    )

    # Clinic B cannot DELETE Clinic A's patient
    assert (
        client.delete(
            f"/api/v1/patients/{patient_id}", headers=headers_b
        ).status_code
        == 404
    )
    # Confirm Clinic A's patient still exists intact
    assert (
        client.get(
            f"/api/v1/patients/{patient_id}", headers=headers_a
        ).json()["full_name"]
        == "Alice Alpha"
    )

    # Spoofing X-Clinic-Slug header is rejected
    spoof_headers = {
        "Authorization": f"Bearer {clinic_b['access_token']}",
        "X-Clinic-Slug": "alpha-clinic",
    }
    assert client.get("/api/v1/patients", headers=spoof_headers).status_code == 403


def test_rbac_and_token_ownership_checks(
    client: TestClient, db_session: Session
) -> None:
    clinic = _register_clinic(client, "gamma-clinic", "admin@gamma.org")
    admin_headers = {"Authorization": f"Bearer {clinic['access_token']}"}

    # Admin creates a patient portal user and a triage nurse
    pat_user = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "pat@gamma.org",
            "full_name": "Pat Portal",
            "password": "PatientPass123!",
            "role": "patient",
        },
    ).json()

    nurse_user = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "nurse@gamma.org",
            "full_name": "Nina Nurse",
            "password": "NursePass123!",
            "role": "triage_nurse",
        },
    ).json()

    pat_token = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "gamma-clinic",
            "email": "pat@gamma.org",
            "password": "PatientPass123!",
        },
    ).json()["access_token"]
    patient_headers = {"Authorization": f"Bearer {pat_token}"}

    # Patient cannot create staff, register patients, or read audit logs
    assert (
        client.post(
            "/api/v1/clinics/users",
            headers=patient_headers,
            json={
                "email": "rogue@gamma.org",
                "full_name": "Rogue",
                "password": "Password123!",
                "role": "clinic_admin",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/patients",
            headers=patient_headers,
            json={
                "mrn": "G-999",
                "full_name": "Unauthorized",
                "date_of_birth": "1985-05-05",
                "sex": "other",
            },
        ).status_code
        == 403
    )
    assert client.get("/api/v1/audit-logs", headers=patient_headers).status_code == 403

    # Triage nurse cannot read audit logs (admin-only permission)
    nurse_token = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "gamma-clinic",
            "email": "nurse@gamma.org",
            "password": "NursePass123!",
        },
    ).json()["access_token"]
    assert (
        client.get(
            "/api/v1/audit-logs",
            headers={"Authorization": f"Bearer {nurse_token}"},
        ).status_code
        == 403
    )

    # Token ownership check: bumping token_version invalidates existing tokens
    db_nurse = db_session.get(User, nurse_user["id"])
    assert db_nurse is not None
    db_nurse.token_version += 1
    db_session.commit()
    assert (
        client.get(
            "/api/v1/patients",
            headers={"Authorization": f"Bearer {nurse_token}"},
        ).status_code
        == 401
    )

    # Forged cross-clinic token claim (user from clinic 1 claiming clinic 999) is rejected
    forged = create_access_token(
        str(pat_user["id"]), clinic_id=999, role="clinic_admin"
    )
    assert (
        client.get(
            "/api/v1/patients",
            headers={"Authorization": f"Bearer {forged}"},
        ).status_code
        == 401
    )
