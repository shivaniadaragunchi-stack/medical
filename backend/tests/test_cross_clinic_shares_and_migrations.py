from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from alembic import command
from alembic.config import Config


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


def test_authorized_and_audited_cross_clinic_sharing_workflow(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "origin-clinic", "admin@origin.org")
    clinic_b = _register_clinic(client, "consult-clinic", "admin@consult.org")

    headers_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    # Origin clinic registers patient + diagnostic document
    patient = client.post(
        "/api/v1/patients",
        headers=headers_a,
        json={
            "mrn": "OR-500",
            "full_name": "Shared Patient",
            "date_of_birth": "1982-04-10",
            "sex": "female",
        },
    ).json()

    doc = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(patient["id"]), "category": "imaging"},
        files={"file": ("xray.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
    ).json()

    # Clinic B requests cross-clinic share
    req_resp = client.post(
        "/api/v1/shares",
        headers=headers_b,
        json={
            "source_clinic_id": clinic_a["clinic"]["id"],
            "patient_id": patient["id"],
            "scope": "read_documents",
            "reason": "External cardiology second-opinion review",
        },
    )
    assert req_resp.status_code == 201
    share_id = req_resp.json()["id"]
    assert req_resp.json()["status"] == "pending"

    # Reading before approval is denied
    assert (
        client.get(
            f"/api/v1/shares/{share_id}/records", headers=headers_b
        ).status_code
        == 403
    )

    # Approval without active patient cross_clinic_share consent is blocked
    no_consent_approve = client.post(
        f"/api/v1/shares/{share_id}/decision",
        headers=headers_a,
        json={"approve": True},
    )
    assert no_consent_approve.status_code == 403

    # Origin clinic records explicit patient cross_clinic_share consent for Clinic B
    consent_resp = client.post(
        f"/api/v1/patients/{patient['id']}/consents",
        headers=headers_a,
        json={
            "consent_type": "cross_clinic_share",
            "granted": True,
            "granted_to_clinic_id": clinic_b["clinic"]["id"],
            "scope": "read_documents",
        },
    )
    assert consent_resp.status_code == 201

    # Clinic B admin cannot approve Clinic A's share
    assert (
        client.post(
            f"/api/v1/shares/{share_id}/decision",
            headers=headers_b,
            json={"approve": True},
        ).status_code
        == 404
    )

    # Origin clinic admin approves share
    approve_resp = client.post(
        f"/api/v1/shares/{share_id}/decision",
        headers=headers_a,
        json={"approve": True},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # Now Clinic B can read shared patient records and download shared document
    shared_bundle = client.get(
        f"/api/v1/shares/{share_id}/records", headers=headers_b
    )
    assert shared_bundle.status_code == 200
    assert shared_bundle.json()["patient"]["id"] == patient["id"]
    assert len(shared_bundle.json()["documents"]) == 1

    dl = client.get(
        f"/api/v1/shares/{share_id}/documents/{doc['id']}/download",
        headers=headers_b,
    )
    assert dl.status_code == 200
    assert dl.content == b"\x89PNG\r\n\x1a\nfake"

    # Origin clinic audit logs record both approval and cross-clinic access
    audits = client.get("/api/v1/audit-logs", headers=headers_a).json()
    actions = {a["action"] for a in audits}
    assert "cross_clinic_share_approved" in actions
    assert "cross_clinic_record_accessed" in actions
    assert "cross_clinic_document_downloaded" in actions

    # Origin clinic revokes share -> Clinic B access immediately fails
    revoke_resp = client.post(
        f"/api/v1/shares/{share_id}/revoke", headers=headers_a
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == "revoked"

    assert (
        client.get(
            f"/api/v1/shares/{share_id}/records", headers=headers_b
        ).status_code
        == 403
    )


def test_alembic_migrations_create_all_normalized_tables(
    tmp_path, monkeypatch
) -> None:
    db_file = tmp_path / "migration_check.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    from app.core.config import settings

    monkeypatch.setattr(settings, "DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    expected = {
        "clinics",
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "patients",
        "patient_consents",
        "patient_medical_histories",
        "patient_cases",
        "vital_signs",
        "diagnostic_documents",
        "medical_specialties",
        "specialists",
        "specialist_availability",
        "case_assignments",
        "triage_rules",
        "triage_assessments",
        "triage_cases",
        "clinical_notes",
        "consultations",
        "consultation_messages",
        "notifications",
        "audit_logs",
        "cross_clinic_shares",
        "refresh_tokens",
        "password_reset_tokens",
    }
    assert expected.issubset(tables)
    engine.dispose()
