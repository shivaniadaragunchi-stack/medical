import logging

from celery import Celery

from app.core.config import settings
from app.core.logging import configure_logging

configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

celery_app = Celery(
    "telemed_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)


@celery_app.task(name="triage.notify_specialist_queue")
def notify_specialist_queue(
    clinic_id: int, triage_case_id: int, acuity_level: str
) -> dict[str, object]:
    """Emit a non-PHI queue notification event for a routed triage case."""
    logger.info(
        "Dispatched specialist queue notification",
        extra={
            "clinic_id": clinic_id,
            "triage_case_id": triage_case_id,
            "acuity_level": acuity_level,
        },
    )
    return {
        "clinic_id": clinic_id,
        "triage_case_id": triage_case_id,
        "acuity_level": acuity_level,
        "notified": True,
    }
