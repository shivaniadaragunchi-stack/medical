from fastapi.testclient import TestClient


def test_triage_routing_document_storage_and_async_consultation(
    client: TestClient,
) -> None:
    reg = client.post(
        "/api/v1/auth/register-clinic",
        json={
            "clinic_name": "Summit Clinic",
            "clinic_slug": "summit-clinic",
            "contact_email": "admin@summit.org",
            "admin_full_name": "Admin Summit",
            "admin_email": "admin@summit.org",
            "admin_password": "SummitPass123!",
        },
    ).json()
    admin_headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Create a Cardiology specialist and a Patient portal user
    spec = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "cardio@summit.org",
            "full_name": "Dr. Heart",
            "password": "CardioPass123!",
            "role": "specialist",
            "specialty": "Cardiology",
        },
    ).json()

    pat_user = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "patient@summit.org",
            "full_name": "Sam Patient",
            "password": "PatientPass123!",
            "role": "patient",
        },
    ).json()

    patient = client.post(
        "/api/v1/patients",
        headers=admin_headers,
        json={
            "mrn": "SM-100",
            "full_name": "Sam Patient",
            "date_of_birth": "1979-08-19",
            "sex": "male",
            "portal_user_id": pat_user["id"],
        },
    ).json()

    # Submit high-acuity chest pain triage intake
    triage = client.post(
        "/api/v1/triage",
        headers=admin_headers,
        json={
            "patient_id": patient["id"],
            "chief_complaint": "Acute chest pain and palpitations",
            "symptoms": ["chest pain", "palpitation"],
            "vitals": {"heart_rate": 134, "bp_systolic": 168, "spo2": 95},
            "pain_score": 8,
            "duration_hours": 2,
        },
    )
    assert triage.status_code == 201
    triage_data = triage.json()
    assert triage_data["acuity_level"] == "emergency"
    assert triage_data["priority_score"] >= 75
    assert "not a medical diagnosis" in triage_data["decision_support_disclaimer"].lower()
    assert triage_data["assigned_specialist_id"] == spec["id"]

    # Upload & download a diagnostic ECG PDF
    upload_resp = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={
            "patient_id": str(patient["id"]),
            "triage_case_id": str(triage_data["id"]),
            "category": "ecg",
            "notes": "12-lead ECG PDF",
        },
        files={"file": ("ecg_strip.pdf", b"%PDF-1.4 sample-ecg-bytes", "application/pdf")},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]
    assert len(upload_resp.json()["sha256_checksum"]) == 64

    download_resp = client.get(
        f"/api/v1/documents/{doc_id}/download", headers=admin_headers
    )
    assert download_resp.status_code == 200
    assert download_resp.content == b"%PDF-1.4 sample-ecg-bytes"

    # Asynchronous consultation + internal clinician note hidden from patient
    consult = client.post(
        "/api/v1/consultations",
        headers=admin_headers,
        json={
            "patient_id": patient["id"],
            "triage_case_id": triage_data["id"],
            "specialist_id": spec["id"],
            "subject": "Urgent Cardiology Intake Review",
            "initial_message": "Please review attached ECG and vitals.",
        },
    )
    assert consult.status_code == 201
    consult_id = consult.json()["id"]

    client.post(
        f"/api/v1/consultations/{consult_id}/messages",
        headers=admin_headers,
        json={
            "body": "Internal clinician huddle note",
            "is_internal_note": True,
        },
    )

    pat_token = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "summit-clinic",
            "email": "patient@summit.org",
            "password": "PatientPass123!",
        },
    ).json()["access_token"]
    pat_view = client.get(
        f"/api/v1/consultations/{consult_id}",
        headers={"Authorization": f"Bearer {pat_token}"},
    )
    assert pat_view.status_code == 200
    messages = pat_view.json()["messages"]
    assert len(messages) == 1
    assert "Internal clinician huddle note" not in [m["body"] for m in messages]
