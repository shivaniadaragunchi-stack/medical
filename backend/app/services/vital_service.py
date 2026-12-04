from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.core.security import UserRole
from app.models.case import PatientCase, VitalSign
from app.models.clinic import User
from app.repositories.clinical_repository import ClinicalCaseRepository
from app.repositories.governance_repository import AuditLogRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.vital_repository import VitalSignRepository
from app.schemas.vitals import VitalSignCreate, VitalSignRead, VitalTrendsResponse

VITAL_WARNING_DISCLAIMER = (
    "Unvalidated informational threshold flag only; not a medical diagnosis. "
    "Licensed clinician evaluation is required."
)


def evaluate_vital_threshold_warnings(
    *,
    temperature_c: float | None,
    heart_rate: int | None,
    bp_systolic: int | None,
    bp_diastolic: int | None,
    respiratory_rate: int | None,
    spo2: int | None,
    blood_glucose_mg_dl: float | None,
) -> list[str]:
    """Return informational out-of-range threshold warnings without diagnosing disease."""
    flags: list[str] = []

    if temperature_c is not None:
        if temperature_c >= 38.0:
            flags.append(f"Elevated body temperature reading ({temperature_c:.1f} C)")
        elif temperature_c < 35.5:
            flags.append(f"Low body temperature reading ({temperature_c:.1f} C)")

    if heart_rate is not None:
        if heart_rate > 100:
            flags.append(f"Elevated heart rate reading ({heart_rate} bpm)")
        elif heart_rate < 50:
            flags.append(f"Low heart rate reading ({heart_rate} bpm)")

    if bp_systolic is not None or bp_diastolic is not None:
        sys_val = bp_systolic or 0
        dia_val = bp_diastolic or 0
        if (bp_systolic is not None and sys_val >= 140) or (
            bp_diastolic is not None and dia_val >= 90
        ):
            flags.append(
                f"Elevated blood pressure reading ({bp_systolic or '-'}/{bp_diastolic or '-'} mmHg)"
            )
        elif bp_systolic is not None and sys_val < 90:
            flags.append(
                f"Low systolic blood pressure reading ({bp_systolic} mmHg)"
            )

    if respiratory_rate is not None:
        if respiratory_rate > 22:
            flags.append(
                f"Elevated respiratory rate reading ({respiratory_rate} /min)"
            )
        elif respiratory_rate < 10:
            flags.append(
                f"Low respiratory rate reading ({respiratory_rate} /min)"
            )

    if spo2 is not None and spo2 < 94:
        flags.append(f"Low oxygen saturation reading (SpO2 {spo2}%)")

    if blood_glucose_mg_dl is not None:
        if blood_glucose_mg_dl >= 180.0:
            flags.append(
                f"Elevated blood glucose reading ({blood_glucose_mg_dl:.1f} mg/dL)"
            )
        elif blood_glucose_mg_dl < 70.0:
            flags.append(
                f"Low blood glucose reading ({blood_glucose_mg_dl:.1f} mg/dL)"
            )

    return flags


class VitalSignService:
    """Tenant-isolated service for recording and trending historical vital signs."""

    def __init__(
        self,
        vital_repo: VitalSignRepository,
        patient_repo: PatientRepository,
        case_repo: ClinicalCaseRepository,
        audit_repo: AuditLogRepository,
    ) -> None:
        self._repo = vital_repo
        self._patient_repo = patient_repo
        self._case_repo = case_repo
        self._audit = audit_repo

    def list_vitals(
        self,
        current_user: User,
        *,
        patient_id: int | None = None,
        patient_case_id: int | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[VitalSign]:
        if current_user.role == UserRole.PATIENT.value:
            patients = self._patient_repo.list_by_clinic(
                current_user.clinic_id, portal_user_id=current_user.id
            )
            allowed_ids = [p.id for p in patients]
            if patient_id is not None and patient_id not in allowed_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients may only view their own vital sign history",
                )
            return self._repo.list_readings(
                current_user.clinic_id,
                patient_id=patient_id,
                patient_ids=allowed_ids,
                patient_case_id=patient_case_id,
                source=source,
                ascending=False,
                limit=limit,
            )

        if patient_id is not None:
            patient = self._patient_repo.get_by_id(
                current_user.clinic_id, patient_id
            )
            if patient is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Patient not found in this clinic",
                )

        return self._repo.list_readings(
            current_user.clinic_id,
            patient_id=patient_id,
            patient_case_id=patient_case_id,
            source=source,
            ascending=False,
            limit=limit,
        )

    def get_patient_trends(
        self, current_user: User, patient_id: int
    ) -> VitalTrendsResponse:
        patient = self._patient_repo.get_by_id(current_user.clinic_id, patient_id)
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )
        if (
            current_user.role == UserRole.PATIENT.value
            and patient.portal_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients may only view their own vital sign trends",
            )

        readings = self._repo.list_readings(
            current_user.clinic_id,
            patient_id=patient.id,
            ascending=True,
            limit=250,
        )
        serialized = [VitalSignRead.model_validate(r) for r in readings]
        flagged = sum(1 for r in serialized if len(r.abnormal_flags) > 0)
        return VitalTrendsResponse(
            patient_id=patient.id,
            total_readings=len(serialized),
            flagged_readings=flagged,
            latest=serialized[-1] if serialized else None,
            readings=serialized,
        )

    def record_vital_sign(
        self, current_user: User, payload: VitalSignCreate
    ) -> VitalSign:
        patient = self._patient_repo.get_by_id(
            current_user.clinic_id, payload.patient_id
        )
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found in this clinic",
            )

        if current_user.role == UserRole.PATIENT.value:
            if patient.portal_user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients may only submit vital signs for their own record",
                )
            if payload.source != "patient_reported":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients may only submit patient_reported measurements",
                )

        if payload.patient_case_id is not None:
            case = self._repo._db.get(PatientCase, payload.patient_case_id)
            if (
                case is None
                or case.clinic_id != current_user.clinic_id
                or case.patient_id != patient.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Patient case does not belong to this patient and clinic",
                )

        now = datetime.now(timezone.utc)
        measured_at = payload.measured_at or now
        if measured_at.tzinfo is None:
            measured_at = measured_at.replace(tzinfo=timezone.utc)
        if measured_at > now + timedelta(minutes=5):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Measurement timestamp cannot be in the future",
            )

        temp_c: float | None = None
        if payload.temperature is not None:
            raw_c = (
                (payload.temperature - 32.0) * 5.0 / 9.0
                if payload.temperature_unit == "F"
                else payload.temperature
            )
            temp_c = round(raw_c, 2)

        glucose_mg_dl: float | None = None
        if payload.blood_glucose is not None:
            raw_mg = (
                payload.blood_glucose * 18.0182
                if payload.glucose_unit == "mmol_l"
                else payload.blood_glucose
            )
            glucose_mg_dl = round(raw_mg, 1)

        bmi: float | None = None
        if payload.height_cm is not None and payload.weight_kg is not None:
            height_m = payload.height_cm / 100.0
            bmi = round(payload.weight_kg / (height_m * height_m), 1)

        flags = evaluate_vital_threshold_warnings(
            temperature_c=temp_c,
            heart_rate=payload.heart_rate,
            bp_systolic=payload.bp_systolic,
            bp_diastolic=payload.bp_diastolic,
            respiratory_rate=payload.respiratory_rate,
            spo2=payload.spo2,
            blood_glucose_mg_dl=glucose_mg_dl,
        )

        vital = self._repo.create(
            clinic_id=current_user.clinic_id,
            patient_id=patient.id,
            patient_case_id=payload.patient_case_id,
            recorded_by_id=current_user.id,
            source=payload.source,
            temperature_c=temp_c,
            heart_rate=payload.heart_rate,
            bp_systolic=payload.bp_systolic,
            bp_diastolic=payload.bp_diastolic,
            respiratory_rate=payload.respiratory_rate,
            spo2=payload.spo2,
            blood_glucose_mg_dl=glucose_mg_dl,
            height_cm=payload.height_cm,
            weight_kg=payload.weight_kg,
            bmi=bmi,
            abnormal_flags=flags,
            warning_disclaimer=VITAL_WARNING_DISCLAIMER if flags else None,
            notes=payload.notes,
            measured_at=measured_at,
        )
        self._audit.record(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="vital_sign_recorded",
            resource_type="vital_sign",
            resource_id=vital.id,
            metadata_json={"source": payload.source, "flag_count": len(flags)},
        )
        return vital
