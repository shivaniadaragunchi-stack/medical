from fastapi.testclient import TestClient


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


def test_patient_auto_mrn_search_filter_pagination_and_full_crud(
    client: TestClient,
) -> None:
    clinic = _register_clinic(client, "harbor-care", "admin@harbor.org")
    admin_headers = {"Authorization": f"Bearer {clinic['access_token']}"}

    # Create DOCTOR in Harbor Care
    client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "doc@harbor.org",
            "full_name": "Dr. Harbor",
            "password": "DoctorPass123!",
            "role": "DOCTOR",
            "specialty": "Family Medicine",
        },
    )
    doc_token = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "harbor-care",
            "email": "doc@harbor.org",
            "password": "DoctorPass123!",
        },
    ).json()["access_token"]
    doc_headers = {"Authorization": f"Bearer {doc_token}"}

    # Doctor registers 3 patients without supplying MRN -> auto-generated unique clinic IDs
    created_ids: list[int] = []
    for idx, (name, sex, blood) in enumerate(
        [
            ("Maya Lin", "female", "O+"),
            ("Noah Mercer", "male", "A-"),
            ("Priya Rao", "female", "O+"),
        ],
        start=1,
    ):
        resp = client.post(
            "/api/v1/patients",
            headers=doc_headers,
            json={
                "full_name": name,
                "date_of_birth": f"198{idx}-03-10",
                "sex": sex,
                "phone": f"555-010-000{idx}",
                "address": f"{idx}00 Harbor Way",
                "emergency_contact_name": "Contact Person",
                "emergency_contact_phone": "555-010-9999",
                "emergency_contact_relation": "Sibling",
                "blood_group": blood,
                "allergies": ["Peanuts"] if idx == 1 else [],
                "existing_conditions": ["Asthma"] if idx == 2 else [],
                "current_medications": ["Cetirizine"] if idx == 1 else [],
                "consent_given": True,
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["mrn"].startswith("HARB-")
        created_ids.append(body["id"])

    # Search, filter, and paginate
    page1 = client.get(
        "/api/v1/patients/search?blood_group=O%2B&page=1&page_size=1",
        headers=doc_headers,
    )
    assert page1.status_code == 200
    p1_data = page1.json()
    assert p1_data["total"] == 2
    assert p1_data["total_pages"] == 2
    assert len(p1_data["items"]) == 1

    search_q = client.get(
        "/api/v1/patients/search?q=Mercer", headers=doc_headers
    )
    assert search_q.status_code == 200
    assert search_q.json()["total"] == 1
    assert search_q.json()["items"][0]["full_name"] == "Noah Mercer"

    # Doctor updates patient profile & manages medical history
    target_id = created_ids[0]
    upd = client.patch(
        f"/api/v1/patients/{target_id}",
        headers=doc_headers,
        json={
            "address": "999 Updated Blvd",
            "allergies": ["Peanuts", "Shellfish"],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["address"] == "999 Updated Blvd"
    assert upd.json()["allergies"] == ["Peanuts", "Shellfish"]

    hist_add = client.post(
        f"/api/v1/patients/{target_id}/histories",
        headers=doc_headers,
        json={
            "category": "medication",
            "summary": "Cetirizine 10mg daily",
            "details": "Seasonal allergy maintenance",
        },
    )
    assert hist_add.status_code == 201
    hist_id = hist_add.json()["id"]

    hist_upd = client.patch(
        f"/api/v1/patients/{target_id}/histories/{hist_id}",
        headers=doc_headers,
        json={"is_active": False},
    )
    assert hist_upd.status_code == 200
    assert hist_upd.json()["is_active"] is False

    assert (
        client.delete(
            f"/api/v1/patients/{target_id}/histories/{hist_id}",
            headers=doc_headers,
        ).status_code
        == 204
    )

    # Doctor cannot delete a patient (CLINIC_ADMIN only)
    assert (
        client.delete(
            f"/api/v1/patients/{target_id}", headers=doc_headers
        ).status_code
        == 403
    )
    # CLINIC_ADMIN can delete patient
    assert (
        client.delete(
            f"/api/v1/patients/{target_id}", headers=admin_headers
        ).status_code
        == 204
    )


def test_patient_self_service_consent_management_and_cross_tenant_isolation(
    client: TestClient,
) -> None:
    clinic_a = _register_clinic(client, "clinic-one", "admin@one.org")
    clinic_b = _register_clinic(client, "clinic-two", "admin@two.org")
    headers_a = {"Authorization": f"Bearer {clinic_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {clinic_b['access_token']}"}

    # Patient self-registers in clinic-one
    pat_reg = client.post(
        "/api/v1/auth/register",
        json={
            "clinic_slug": "clinic-one",
            "full_name": "Taylor Self",
            "email": "taylor@one.org",
            "password": "TaylorPass123!",
            "date_of_birth": "1992-09-12",
            "sex": "female",
            "phone": "555-011-1111",
        },
    ).json()
    pat_headers = {"Authorization": f"Bearer {pat_reg['access_token']}"}

    # Patient views own profile via /patients/me
    me = client.get("/api/v1/patients/me", headers=pat_headers)
    assert me.status_code == 200
    pat_id = me.json()["id"]
    assert me.json()["full_name"] == "Taylor Self"

    # Patient updates permitted personal contact info via PATCH /patients/me
    self_upd = client.patch(
        "/api/v1/patients/me",
        headers=pat_headers,
        json={
            "phone": "555-011-2222",
            "address": "42 Elm Street",
            "emergency_contact_name": "Jordan Self",
            "emergency_contact_phone": "555-011-3333",
            "emergency_contact_relation": "Partner",
        },
    )
    assert self_upd.status_code == 200
    assert self_upd.json()["phone"] == "555-011-2222"
    assert self_upd.json()["address"] == "42 Elm Street"

    # Patient cannot use staff full-edit endpoint or modify another patient
    assert (
        client.patch(
            f"/api/v1/patients/{pat_id}",
            headers=pat_headers,
            json={"blood_group": "AB+"},
        ).status_code
        == 403
    )

    # Admin creates a second patient in clinic-one; Taylor cannot access them
    other_pat = client.post(
        "/api/v1/patients",
        headers=headers_a,
        json={
            "full_name": "Other ClinicOne Patient",
            "date_of_birth": "1975-01-01",
            "sex": "male",
        },
    ).json()
    assert (
        client.get(
            f"/api/v1/patients/{other_pat['id']}", headers=pat_headers
        ).status_code
        == 403
    )

    # Consent grant & revoke by patient on own record
    consent = client.post(
        f"/api/v1/patients/{pat_id}/consents",
        headers=pat_headers,
        json={
            "consent_type": "diagnostic_storage",
            "granted": True,
            "scope": "imaging_vault",
        },
    )
    assert consent.status_code == 201
    consent_id = consent.json()["id"]

    consents_list = client.get(
        f"/api/v1/patients/{pat_id}/consents", headers=pat_headers
    )
    assert consents_list.status_code == 200
    assert any(c["id"] == consent_id for c in consents_list.json())

    revoked = client.post(
        f"/api/v1/patients/{pat_id}/consents/{consent_id}/revoke",
        headers=pat_headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["granted"] is False
    assert revoked.json()["revoked_at"] is not None

    # Cross-clinic isolation: clinic-two cannot read/search/modify/consent on clinic-one's patient
    assert (
        client.get("/api/v1/patients/search?q=Taylor", headers=headers_b).json()[
            "total"
        ]
        == 0
    )
    assert (
        client.get(
            f"/api/v1/patients/{pat_id}/consents", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/patients/{pat_id}/consents",
            headers=headers_b,
            json={"consent_type": "telemedicine", "granted": True},
        ).status_code
        == 404
    )
