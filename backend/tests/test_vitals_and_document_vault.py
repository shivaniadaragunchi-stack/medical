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


def test_vital_signs_validation_history_trends_and_tenant_isolation(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "vitals-one", "admin@v1.org")
    clinic_b = _register_clinic(client, "vitals-two", "admin@v2.org")
    headers_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    # Register a doctor and two patients in clinic_a
    client.post(
        "/api/v1/clinics/users",
        headers=headers_a,
        json={
            "email": "doc@v1.org",
            "full_name": "Dr. Vitals",
            "password": "DoctorPass123!",
            "role": "DOCTOR",
        },
    )
    doc_headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'clinic_slug': 'vitals-one', 'email': 'doc@v1.org', 'password': 'DoctorPass123!'}).json()['access_token']}"
    }

    pat1_auth = client.post(
        "/api/v1/auth/register",
        json={
            "clinic_slug": "vitals-one",
            "full_name": "Patient One",
            "email": "p1@v1.org",
            "password": "PatientPass123!",
            "date_of_birth": "1988-05-05",
            "sex": "female",
        },
    ).json()
    p1_headers = {"Authorization": f"Bearer {pat1_auth['access_token']}"}
    p1_id = client.get("/api/v1/patients/me", headers=p1_headers).json()["id"]

    p2_id = client.post(
        "/api/v1/patients",
        headers=doc_headers,
        json={
            "full_name": "Patient Two",
            "date_of_birth": "1970-02-02",
            "sex": "male",
        },
    ).json()["id"]

    # Invalid diastolic >= systolic rejected
    bad_bp = client.post(
        "/api/v1/vitals",
        headers=doc_headers,
        json={
            "patient_id": p1_id,
            "bp_systolic": 110,
            "bp_diastolic": 120,
        },
    )
    assert bad_bp.status_code == 422

    # Future timestamp rejected
    future_ts = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    bad_ts = client.post(
        "/api/v1/vitals",
        headers=doc_headers,
        json={
            "patient_id": p1_id,
            "heart_rate": 72,
            "measured_at": future_ts,
        },
    )
    assert bad_ts.status_code == 422

    # Patient cannot submit clinician_measured or view/submit for Patient Two
    assert (
        client.post(
            "/api/v1/vitals",
            headers=p1_headers,
            json={
                "patient_id": p1_id,
                "source": "clinician_measured",
                "heart_rate": 80,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/vitals",
            headers=p1_headers,
            json={
                "patient_id": p2_id,
                "source": "patient_reported",
                "heart_rate": 80,
            },
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/vitals/patient/{p2_id}/trends", headers=p1_headers
        ).status_code
        == 403
    )

    # Reading 1: Patient submits Fahrenheit temperature & mmol/L glucose -> normalized & preserved
    r1 = client.post(
        "/api/v1/vitals",
        headers=p1_headers,
        json={
            "patient_id": p1_id,
            "source": "patient_reported",
            "temperature": 101.3,
            "temperature_unit": "F",
            "blood_glucose": 10.5,
            "glucose_unit": "mmol_l",
            "height_cm": 170,
            "weight_kg": 68,
            "measured_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        },
    )
    assert r1.status_code == 201
    r1_data = r1.json()
    assert 38.4 <= r1_data["temperature_c"] <= 38.6
    assert r1_data["blood_glucose_mg_dl"] > 180.0
    assert r1_data["bmi"] == 23.5
    assert len(r1_data["abnormal_flags"]) >= 2
    assert "not a medical diagnosis" in r1_data["warning_disclaimer"].lower()

    # Reading 2: Doctor submits clinician-measured normal vitals -> both preserved chronologically
    r2 = client.post(
        "/api/v1/vitals",
        headers=doc_headers,
        json={
            "patient_id": p1_id,
            "source": "clinician_measured",
            "temperature": 36.8,
            "temperature_unit": "C",
            "heart_rate": 74,
            "bp_systolic": 118,
            "bp_diastolic": 76,
            "respiratory_rate": 16,
            "spo2": 99,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["abnormal_flags"] == []

    trends = client.get(
        f"/api/v1/vitals/patient/{p1_id}/trends", headers=doc_headers
    )
    assert trends.status_code == 200
    t_body = trends.json()
    assert t_body["total_readings"] == 2
    assert t_body["flagged_readings"] == 1
    assert t_body["latest"]["id"] == r2.json()["id"]

    # Cross-clinic isolation: clinic_b cannot list, trend, or submit for clinic_a's patient
    assert (
        client.get(
            f"/api/v1/vitals?patient_id={p1_id}", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/vitals/patient/{p1_id}/trends", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/vitals",
            headers=headers_b,
            json={"patient_id": p1_id, "heart_rate": 70},
        ).status_code
        == 404
    )


def test_diagnostic_vault_magic_bytes_scanner_consent_preview_and_audit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_a = _register_clinic(client, "vault-one", "admin@vault1.org")
    clinic_b = _register_clinic(client, "vault-two", "admin@vault2.org")
    headers_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    pat_auth = client.post(
        "/api/v1/auth/register",
        json={
            "clinic_slug": "vault-one",
            "full_name": "Vault Patient",
            "email": "vp@vault1.org",
            "password": "VaultPass123!",
            "date_of_birth": "1985-08-08",
            "sex": "male",
        },
    ).json()
    pat_headers = {"Authorization": f"Bearer {pat_auth['access_token']}"}
    pat_id = client.get("/api/v1/patients/me", headers=pat_headers).json()["id"]

    # 1. Spoofed client Content-Type (plain text/HTML pretending to be PDF) rejected via magic bytes
    spoof_pdf = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(pat_id), "category": "lab_report"},
        files={"file": ("fake.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert spoof_pdf.status_code == 415

    # 2. Extension mismatch (PNG bytes renamed to .pdf) rejected
    mismatch = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(pat_id), "category": "imaging"},
        files={
            "file": (
                "masquerade.pdf",
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",
                "application/pdf",
            )
        },
    )
    assert mismatch.status_code == 415

    # 3. Malware / EICAR signature inside PDF rejected by scanner & audited
    eicar_payload = (
        b"%PDF-1.4\n"
        + b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-"
        + b"STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    )
    malware_resp = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(pat_id), "category": "lab_report"},
        files={"file": ("infected.pdf", eicar_payload, "application/pdf")},
    )
    assert malware_resp.status_code == 422

    # 4. Oversized file rejected based on MAX_UPLOAD_SIZE_MB
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    oversized = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(pat_id), "category": "imaging"},
        files={
            "file": (
                "huge.jpg",
                b"\xff\xd8\xff" + (b"0" * (1024 * 1024 + 50)),
                "image/jpeg",
            )
        },
    )
    assert oversized.status_code == 400

    # 5. Valid JPG with path-traversal filename is sanitized and stored cleanly
    valid_jpg = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={"patient_id": str(pat_id), "category": "imaging", "notes": "Chest XR"},
        files={
            "file": (
                "../../etc/chest_xray.jpg",
                b"\xff\xd8\xff\xe0\x00\x10JFIF",
                "application/octet-stream",  # intentionally untrusted client MIME
            )
        },
    )
    assert valid_jpg.status_code == 201
    doc_data = valid_jpg.json()
    doc_id = doc_data["id"]
    assert doc_data["filename"] == "chest_xray.jpg"
    assert doc_data["content_type"] == "image/jpeg"
    assert doc_data["scan_status"] == "clean"
    assert doc_data["uploaded_by_name"] == "Admin vault-one"

    # 6. Protected preview & download require auth, enforce nosniff/no-store, and emit audit logs
    assert client.get(f"/api/v1/documents/{doc_id}/preview").status_code == 401
    preview = client.get(
        f"/api/v1/documents/{doc_id}/preview", headers=pat_headers
    )
    assert preview.status_code == 200
    assert preview.headers["x-content-type-options"] == "nosniff"
    assert preview.headers["cache-control"] == "no-store"
    assert "inline;" in preview.headers["content-disposition"]

    download = client.get(
        f"/api/v1/documents/{doc_id}/download", headers=pat_headers
    )
    assert download.status_code == 200
    assert "attachment;" in download.headers["content-disposition"]

    # 7. Cross-clinic isolation
    assert client.get(f"/api/v1/documents/{doc_id}/preview", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=headers_b).status_code == 404

    # 8. Revoking patient storage consent blocks access & uploads
    client.patch(
        f"/api/v1/patients/{pat_id}",
        headers=headers_a,
        json={"consent_given": False},
    )
    consents = client.get(
        f"/api/v1/patients/{pat_id}/consents", headers=headers_a
    ).json()
    for c in consents:
        if c["granted"] and not c["revoked_at"]:
            client.post(
                f"/api/v1/patients/{pat_id}/consents/{c['id']}/revoke",
                headers=headers_a,
            )

    assert (
        client.get(
            f"/api/v1/documents/{doc_id}/download", headers=headers_a
        ).status_code
        == 403
    )

    # Verify audit log actions recorded
    audits = client.get("/api/v1/audit-logs", headers=headers_a).json()
    actions = {a["action"] for a in audits}
    assert "document_upload_blocked_malware" in actions
    assert "document_uploaded" in actions
    assert "document_previewed" in actions
    assert "document_downloaded" in actions
