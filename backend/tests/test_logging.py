import json
import logging

from app.core.logging import REDACTED, JsonFormatter


def test_json_formatter_emits_valid_json_and_strips_patient_data() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Encountered patient=JaneDoe email=jane@example.com ssn=123-45-6789",
        args=(),
        exc_info=None,
    )
    record.patient_name = "Jane Doe"
    record.patient_id = "PT-9988"
    record.dob = "1985-04-12"
    record.diagnosis = "Hypertension"
    record.request_id = "req-123"

    rendered = formatter.format(record)
    parsed = json.loads(rendered)

    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "app.test"
    assert "JaneDoe" not in parsed["message"]
    assert "jane@example.com" not in parsed["message"]
    assert "123-45-6789" not in parsed["message"]
    assert REDACTED in parsed["message"]

    ctx = parsed["context"]
    assert ctx["request_id"] == "req-123"
    assert ctx["patient_name"] == REDACTED
    assert ctx["patient_id"] == REDACTED
    assert ctx["dob"] == REDACTED
    assert ctx["diagnosis"] == REDACTED
    assert "Jane Doe" not in rendered
    assert "PT-9988" not in rendered
    assert "1985-04-12" not in rendered
    assert "Hypertension" not in rendered
