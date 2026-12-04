import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

REDACTED = "[REDACTED]"

# Keys that may contain PHI / PII or credentials and must never appear in logs.
SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "patient",
        "patient_id",
        "patient_name",
        "first_name",
        "last_name",
        "full_name",
        "name",
        "dob",
        "date_of_birth",
        "birth_date",
        "ssn",
        "mrn",
        "medical_record",
        "medical_record_number",
        "chief_complaint",
        "symptoms",
        "vitals",
        "diagnosis",
        "medication",
        "medications",
        "prescription",
        "treatment",
        "clinical_notes",
        "notes",
        "body",
        "subject",
        "email",
        "phone",
        "phone_number",
        "address",
        "street",
        "zip_code",
        "postal_code",
        "insurance_id",
        "password",
        "hashed_password",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "secret",
        "secret_key",
    }
)

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(?i)\b("
    + "|".join(re.escape(k) for k in sorted(SENSITIVE_KEYS, key=len, reverse=True))
    + r")\b\s*[:=]\s*([^\s,;]+)"
)
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_PATTERN = re.compile(
    r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"
)

_STANDARD_LOG_ATTRS: frozenset[str] = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "thread",
        "threadName",
        "taskName",
    }
)


def sanitize_message(text: str) -> str:
    """Redact common PHI/PII patterns from free-form log messages."""
    cleaned = _SENSITIVE_KEY_PATTERN.sub(rf"\1={REDACTED}", text)
    cleaned = _EMAIL_PATTERN.sub(REDACTED, cleaned)
    cleaned = _SSN_PATTERN.sub(REDACTED, cleaned)
    cleaned = _PHONE_PATTERN.sub(REDACTED, cleaned)
    return cleaned


def sanitize_value(value: Any, key: str | None = None) -> Any:
    """Recursively redact sensitive keys and PHI/PII strings."""
    if key is not None:
        normalized = key.strip().lower()
        if normalized in SENSITIVE_KEYS or "patient" in normalized:
            return REDACTED

    if isinstance(value, dict):
        return {str(k): sanitize_value(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [sanitize_value(item) for item in value]
    if isinstance(value, str):
        return sanitize_message(value)
    return value


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter that strips patient data and secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_message(record.getMessage()),
        }

        extra_fields: dict[str, Any] = {}
        for attr, val in record.__dict__.items():
            if attr in _STANDARD_LOG_ATTRS or attr.startswith("_"):
                continue
            extra_fields[attr] = sanitize_value(val, key=attr)

        if extra_fields:
            payload["context"] = extra_fields

        if record.exc_info:
            payload["exception"] = sanitize_message(
                self.formatException(record.exc_info)
            )

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root and application loggers to emit sanitized JSON logs."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level.upper())

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy"):
        target = logging.getLogger(logger_name)
        target.handlers.clear()
        target.addHandler(handler)
        target.propagate = False
