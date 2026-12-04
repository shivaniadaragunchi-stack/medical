from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.core.security import (
    UserRole,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.deps import require_roles
from app.models.clinic import User


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("s3cur3-pass!")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("s3cur3-pass!", hashed) is True
    assert verify_password("wrong-pass", hashed) is False


def test_jwt_create_and_decode_with_tenant_claims() -> None:
    token = create_access_token(
        "42", clinic_id=7, role=UserRole.SPECIALIST.value
    )
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["clinic_id"] == 7
    assert payload["role"] == "specialist"


def test_jwt_rejects_tampered_or_expired_tokens() -> None:
    expired = create_access_token(
        "42", clinic_id=1, role="specialist", expires_delta=timedelta(seconds=-10)
    )
    with pytest.raises(ValueError):
        decode_access_token(expired)

    valid = create_access_token("42", clinic_id=1, role="specialist")
    tampered = valid[:-2] + "aa"
    with pytest.raises(ValueError):
        decode_access_token(tampered)


def test_rbac_guard_enforces_allowed_roles() -> None:
    guard = require_roles(UserRole.CLINIC_ADMIN, UserRole.TRIAGE_NURSE)
    nurse = User(
        id=1,
        clinic_id=1,
        email="nurse@clinic.org",
        full_name="Nurse",
        hashed_password="x",
        role=UserRole.TRIAGE_NURSE.value,
        is_active=True,
    )
    patient = User(
        id=2,
        clinic_id=1,
        email="patient@clinic.org",
        full_name="Patient",
        hashed_password="x",
        role=UserRole.PATIENT.value,
        is_active=True,
    )
    assert guard(nurse) is nurse
    with pytest.raises(HTTPException) as exc:
        guard(patient)
    assert exc.value.status_code == 403
