from app.routers.admin import router as admin_router
from app.routers.audit import router as audit_router
from app.routers.auth import router as auth_router
from app.routers.cds import router as cds_router
from app.routers.clinics import router as clinics_router
from app.routers.consultations import router as consultations_router
from app.routers.documents import router as documents_router
from app.routers.health import router as health_router
from app.routers.patients import router as patients_router
from app.routers.routing import router as routing_router
from app.routers.shares import router as shares_router
from app.routers.specialists import router as specialists_router
from app.routers.triage import router as triage_router
from app.routers.vitals import router as vitals_router

__all__ = [
    "admin_router",
    "audit_router",
    "auth_router",
    "cds_router",
    "clinics_router",
    "consultations_router",
    "documents_router",
    "health_router",
    "patients_router",
    "routing_router",
    "shares_router",
    "specialists_router",
    "triage_router",
    "vitals_router",
]
