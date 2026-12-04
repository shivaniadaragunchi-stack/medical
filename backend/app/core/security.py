import base64
import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any

from app.core.config import settings

_PBKDF2_ITERATIONS = 200_000


class UserRole(StrEnum):
    """Supported RBAC roles."""

    SUPER_ADMIN = "super_admin"
    CLINIC_ADMIN = "clinic_admin"
    DOCTOR = "doctor"
    SPECIALIST = "specialist"
    PATIENT = "patient"
    TRIAGE_NURSE = "triage_nurse"


def normalize_role(role: str) -> str:
    """Normalize incoming role names (e.g. SUPER_ADMIN -> super_admin)."""
    return role.strip().lower()


PERMISSION_CATALOG: list[tuple[str, str, str, str]] = [
    ("platform:manage", "platform", "manage", "Manage platform clinics and clinic admins"),
    ("users:manage", "users", "manage", "Create, activate, suspend, and assign clinic users"),
    ("users:read", "users", "read", "List clinic staff and specialists"),
    ("patients:read", "patients", "read", "View clinic patient records"),
    ("patients:write", "patients", "write", "Register and update patient records"),
    ("consents:write", "consents", "write", "Record or revoke patient consents"),
    ("histories:write", "histories", "write", "Record patient medical history items"),
    ("triage:read", "triage", "read", "View triage cases and decision-support outputs"),
    ("triage:write", "triage", "write", "Submit triage intakes and vitals"),
    ("triage:assign", "triage", "assign", "Assign specialists and update triage status"),
    ("documents:read", "documents", "read", "View and download diagnostic documents"),
    ("documents:write", "documents", "write", "Upload diagnostic documents"),
    ("consultations:read", "consultations", "read", "View asynchronous consultations"),
    ("consultations:write", "consultations", "write", "Create consultations and messages"),
    ("clinical_notes:read", "clinical_notes", "read", "Read internal and shared clinical notes"),
    ("clinical_notes:write", "clinical_notes", "write", "Author clinical notes"),
    ("shares:request", "shares", "request", "Request authorized cross-clinic record sharing"),
    ("shares:approve", "shares", "approve", "Approve or revoke outgoing cross-clinic shares"),
    ("audit:read", "audit", "read", "Inspect clinic audit logs"),
]

DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    UserRole.SUPER_ADMIN.value: [
        "platform:manage",
        "users:manage",
        "users:read",
        "audit:read",
    ],
    UserRole.CLINIC_ADMIN.value: [
        code
        for code, *_ in PERMISSION_CATALOG
        if code != "platform:manage"
    ],
    UserRole.DOCTOR.value: [
        "users:read",
        "patients:read",
        "patients:write",
        "consents:write",
        "histories:write",
        "triage:read",
        "triage:write",
        "triage:assign",
        "documents:read",
        "documents:write",
        "consultations:read",
        "consultations:write",
        "clinical_notes:read",
        "clinical_notes:write",
        "shares:request",
    ],
    UserRole.TRIAGE_NURSE.value: [
        "users:read",
        "patients:read",
        "patients:write",
        "consents:write",
        "histories:write",
        "triage:read",
        "triage:write",
        "triage:assign",
        "documents:read",
        "documents:write",
        "consultations:read",
        "consultations:write",
        "clinical_notes:read",
        "clinical_notes:write",
        "shares:request",
    ],
    UserRole.SPECIALIST.value: [
        "users:read",
        "patients:read",
        "histories:write",
        "triage:read",
        "triage:assign",
        "documents:read",
        "documents:write",
        "consultations:read",
        "consultations:write",
        "clinical_notes:read",
        "clinical_notes:write",
        "shares:request",
    ],
    UserRole.PATIENT.value: [
        "patients:read",
        "triage:read",
        "triage:write",
        "documents:read",
        "documents:write",
        "consultations:read",
        "consultations:write",
    ],
}


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a per-user random salt."""
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${derived.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        scheme, iter_str, salt, expected_hex = hashed_password.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(derived.hex(), expected_hex)


def generate_opaque_token() -> str:
    """Generate a high-entropy URL-safe opaque token for refresh/reset flows."""
    return secrets.token_urlsafe(48)


def hash_opaque_token(raw_token: str) -> str:
    """Hash an opaque token with SHA-256 before persisting to the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(
    subject: str,
    clinic_id: int | None = None,
    role: str | None = None,
    token_version: int = 1,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed HS256 JWT access token with tenant, role, jti, and token_version."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "typ": "access",
        "jti": uuid.uuid4().hex,
        "token_version": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if clinic_id is not None:
        payload["clinic_id"] = clinic_id
    if role is not None:
        payload["role"] = role
    if extra_claims:
        for k, v in extra_claims.items():
            if k not in {
                "sub",
                "typ",
                "iat",
                "exp",
                "clinic_id",
                "role",
                "jti",
                "token_version",
            }:
                payload[k] = v

    header_b64 = _b64url_encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode(
            "utf-8"
        )
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode an HS256 JWT access token."""
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
    except ValueError as exc:
        raise ValueError("Invalid token format") from exc

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    actual_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(actual_sig, expected_sig):
        raise ValueError("Invalid token signature")

    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if payload.get("typ") != "access":
        raise ValueError("Invalid token type")
    exp = payload.get("exp")
    if not isinstance(exp, int) or datetime.now(timezone.utc).timestamp() > exp:
        raise ValueError("Token has expired")
    return payload
