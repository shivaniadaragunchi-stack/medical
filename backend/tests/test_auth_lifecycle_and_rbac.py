from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.seed import seed_demo_data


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


def test_login_refresh_rotation_replay_detection_and_logout(
    client: TestClient,
) -> None:
    clinic = _register_clinic(client, "auth-clinic", "admin@auth.org")
    access_1 = clinic["access_token"]
    refresh_1 = clinic["refresh_token"]

    # /auth/me works with valid access token
    me_resp = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["role"] == "clinic_admin"

    # Refresh rotates token and issues a new pair
    ref_resp = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_1}
    )
    assert ref_resp.status_code == 200
    ref_data = ref_resp.json()
    access_2 = ref_data["access_token"]
    refresh_2 = ref_data["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying old refresh_1 triggers family revocation and returns 401
    replay = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_1}
    )
    assert replay.status_code == 401

    # refresh_2 from the same family is now also revoked
    revoked_2 = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_2}
    )
    assert revoked_2.status_code == 401

    # Fresh login -> logout revokes both access and refresh tokens
    login_data = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "auth-clinic",
            "email": "admin@auth.org",
            "password": "StrongPassword123!",
        },
    ).json()
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert logout_resp.status_code == 204

    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {login_data['access_token']}"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_data["refresh_token"]},
        ).status_code
        == 401
    )


def test_expired_access_token_and_unauthenticated_requests_rejected(
    client: TestClient,
) -> None:
    clinic = _register_clinic(client, "exp-clinic", "admin@exp.org")
    expired_access = create_access_token(
        str(clinic["user"]["id"]),
        clinic_id=clinic["clinic"]["id"],
        role="clinic_admin",
        token_version=1,
        expires_delta=timedelta(seconds=-5),
    )

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/patients").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_access}"},
        ).status_code
        == 401
    )


def test_password_change_and_forgot_reset_password_workflow(
    client: TestClient,
) -> None:
    clinic = _register_clinic(client, "pw-clinic", "admin@pw.org")
    old_token = clinic["access_token"]

    # Wrong current password rejected
    bad_change = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {old_token}"},
        json={
            "current_password": "WrongPassword!",
            "new_password": "NewStrongPassword1!",
        },
    )
    assert bad_change.status_code == 400

    # Valid password change rotates session and invalidates old_token
    good_change = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {old_token}"},
        json={
            "current_password": "StrongPassword123!",
            "new_password": "NewStrongPassword1!",
        },
    )
    assert good_change.status_code == 200
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_token}"},
        ).status_code
        == 401
    )

    # Forgot password issues dev_reset_token and resets password cleanly
    forgot_resp = client.post(
        "/api/v1/auth/forgot-password",
        json={"clinic_slug": "pw-clinic", "email": "admin@pw.org"},
    )
    assert forgot_resp.status_code == 200
    reset_token = forgot_resp.json()["dev_reset_token"]
    assert reset_token

    reset_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "ResetPassword999!"},
    )
    assert reset_resp.status_code == 204

    # Reusing reset token fails
    reuse_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "AnotherPassword999!"},
    )
    assert reuse_resp.status_code == 400

    # Login with new password succeeds
    login_ok = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "pw-clinic",
            "email": "admin@pw.org",
            "password": "ResetPassword999!",
        },
    )
    assert login_ok.status_code == 200


def test_patient_self_registration_role_assignment_and_account_suspension(
    client: TestClient,
) -> None:
    clinic = _register_clinic(client, "role-clinic", "admin@role.org")
    admin_headers = {"Authorization": f"Bearer {clinic['access_token']}"}

    # Clinic-specific patient self-registration
    pat_reg = client.post(
        "/api/v1/auth/register",
        json={
            "clinic_slug": "role-clinic",
            "full_name": "Self Registered Patient",
            "email": "selfpat@role.org",
            "password": "SelfPatient123!",
            "date_of_birth": "1991-07-04",
            "sex": "female",
        },
    )
    assert pat_reg.status_code == 201
    assert pat_reg.json()["user"]["role"] == "patient"

    # Admin creates a DOCTOR user
    doc_resp = client.post(
        "/api/v1/clinics/users",
        headers=admin_headers,
        json={
            "email": "doc@role.org",
            "full_name": "Dr. Role",
            "password": "DoctorPass123!",
            "role": "DOCTOR",
            "specialty": "General Practice",
        },
    )
    assert doc_resp.status_code == 201
    doc_id = doc_resp.json()["id"]
    assert doc_resp.json()["role"] == "doctor"

    # Doctor logs in
    doc_login = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "role-clinic",
            "email": "doc@role.org",
            "password": "DoctorPass123!",
        },
    ).json()
    doc_headers = {"Authorization": f"Bearer {doc_login['access_token']}"}

    # Doctor can register patients, but cannot manage clinic users or platform clinics
    assert (
        client.post(
            "/api/v1/patients",
            headers=doc_headers,
            json={
                "mrn": "RL-100",
                "full_name": "Clinic Patient",
                "date_of_birth": "1980-01-01",
                "sex": "male",
            },
        ).status_code
        == 201
    )
    assert client.get("/api/v1/admin/clinics", headers=doc_headers).status_code == 403

    # Admin assigns Doctor -> SPECIALIST (Cardiology), invalidating prior token
    role_upd = client.patch(
        f"/api/v1/clinics/users/{doc_id}/role",
        headers=admin_headers,
        json={"role": "SPECIALIST", "specialty": "Cardiology"},
    )
    assert role_upd.status_code == 200
    assert role_upd.json()["role"] == "specialist"
    assert client.get("/api/v1/auth/me", headers=doc_headers).status_code == 401

    # Admin suspends user -> active sessions fail and login returns 403
    spec_login = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "role-clinic",
            "email": "doc@role.org",
            "password": "DoctorPass123!",
        },
    ).json()
    spec_headers = {"Authorization": f"Bearer {spec_login['access_token']}"}

    suspend = client.patch(
        f"/api/v1/clinics/users/{doc_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert suspend.status_code == 200
    assert suspend.json()["is_active"] is False

    assert client.get("/api/v1/auth/me", headers=spec_headers).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "clinic_slug": "role-clinic",
                "email": "doc@role.org",
                "password": "DoctorPass123!",
            },
        ).status_code
        == 403
    )

    # Admin reactivates user -> login succeeds again
    reactivate = client.patch(
        f"/api/v1/clinics/users/{doc_id}/status",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert reactivate.status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "clinic_slug": "role-clinic",
                "email": "doc@role.org",
                "password": "DoctorPass123!",
            },
        ).status_code
        == 200
    )


def test_demo_seed_all_five_roles_super_admin_governance_and_phi_boundary(
    client: TestClient, db_session: Session
) -> None:
    seed_demo_data(db_session)

    # All 5 roles can sign in across seeded clinics
    for clinic_slug, email, expected_role in [
        ("northside-clinic", "superadmin@northside.example.org", "super_admin"),
        ("northside-clinic", "admin@northside.example.org", "clinic_admin"),
        ("northside-clinic", "doctor@northside.example.org", "doctor"),
        ("northside-clinic", "cardio@northside.example.org", "specialist"),
        ("northside-clinic", "patient@northside.example.org", "patient"),
        ("metro-heart", "admin@metroheart.example.org", "clinic_admin"),
        ("metro-heart", "doctor@metroheart.example.org", "doctor"),
        ("metro-heart", "neuro@metroheart.example.org", "specialist"),
        ("metro-heart", "patient@metroheart.example.org", "patient"),
    ]:
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "clinic_slug": clinic_slug,
                "email": email,
                "password": "DemoPass123!",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["user"]["role"] == expected_role

    super_login = client.post(
        "/api/v1/auth/login",
        json={
            "clinic_slug": "northside-clinic",
            "email": "superadmin@northside.example.org",
            "password": "DemoPass123!",
        },
    ).json()
    super_headers = {"Authorization": f"Bearer {super_login['access_token']}"}

    # SUPER_ADMIN can manage platform clinics, but is blocked from clinical patient PHI endpoints
    clinics = client.get("/api/v1/admin/clinics", headers=super_headers)
    assert clinics.status_code == 200
    assert len(clinics.json()) == 2
    assert client.get("/api/v1/patients", headers=super_headers).status_code == 403
    assert client.get("/api/v1/triage", headers=super_headers).status_code == 403

    # SUPER_ADMIN can suspend metro-heart clinic and reactivate it
    metro = next(c for c in clinics.json() if c["slug"] == "metro-heart")
    assert (
        client.patch(
            f"/api/v1/admin/clinics/{metro['id']}/status",
            headers=super_headers,
            json={"is_active": False},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "clinic_slug": "metro-heart",
                "email": "admin@metroheart.example.org",
                "password": "DemoPass123!",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/admin/clinics/{metro['id']}/status",
            headers=super_headers,
            json={"is_active": True},
        ).status_code
        == 200
    )
