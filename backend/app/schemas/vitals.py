from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VitalSource = Literal["patient_reported", "clinician_measured"]
TemperatureUnit = Literal["C", "F"]
GlucoseUnit = Literal["mg_dl", "mmol_l"]


class VitalSignCreate(BaseModel):
    patient_id: int
    patient_case_id: int | None = None
    source: VitalSource = "clinician_measured"
    measured_at: datetime | None = None

    # Temperature (stored as Celsius; optional F->C normalization)
    temperature: float | None = Field(default=None)
    temperature_unit: TemperatureUnit = "C"

    heart_rate: int | None = Field(default=None, ge=20, le=260)
    bp_systolic: int | None = Field(default=None, ge=40, le=280)
    bp_diastolic: int | None = Field(default=None, ge=20, le=180)
    respiratory_rate: int | None = Field(default=None, ge=4, le=70)
    spo2: int | None = Field(default=None, ge=40, le=100)

    # Blood glucose (stored as mg/dL; optional mmol/L->mg/dL normalization)
    blood_glucose: float | None = Field(default=None)
    glucose_unit: GlucoseUnit = "mg_dl"

    height_cm: float | None = Field(default=None, ge=30.0, le=275.0)
    weight_kg: float | None = Field(default=None, ge=1.0, le=450.0)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _validate_units_and_ranges(self) -> "VitalSignCreate":
        if (
            self.bp_systolic is not None
            and self.bp_diastolic is not None
            and self.bp_diastolic >= self.bp_systolic
        ):
            raise ValueError(
                "Diastolic blood pressure must be lower than systolic blood pressure"
            )

        if self.temperature is not None:
            temp_c = (
                (self.temperature - 32.0) * 5.0 / 9.0
                if self.temperature_unit == "F"
                else self.temperature
            )
            if temp_c < 30.0 or temp_c > 45.0:
                raise ValueError(
                    "Body temperature must be between 30.0 C and 45.0 C (86.0 F - 113.0 F)"
                )

        if self.blood_glucose is not None:
            mg_dl = (
                self.blood_glucose * 18.0182
                if self.glucose_unit == "mmol_l"
                else self.blood_glucose
            )
            if mg_dl < 20.0 or mg_dl > 1000.0:
                raise ValueError(
                    "Blood glucose must be between 20 and 1000 mg/dL (1.1 - 55.5 mmol/L)"
                )

        has_any_measurement = any(
            v is not None
            for v in (
                self.temperature,
                self.heart_rate,
                self.bp_systolic,
                self.bp_diastolic,
                self.respiratory_rate,
                self.spo2,
                self.blood_glucose,
                self.height_cm,
                self.weight_kg,
            )
        )
        if not has_any_measurement:
            raise ValueError("At least one vital sign measurement must be provided")

        return self


class VitalSignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    patient_case_id: int | None
    recorded_by_id: int | None
    source: str
    temperature_c: float | None
    heart_rate: int | None
    bp_systolic: int | None
    bp_diastolic: int | None
    respiratory_rate: int | None
    spo2: int | None
    blood_glucose_mg_dl: float | None
    height_cm: float | None
    weight_kg: float | None
    bmi: float | None
    abnormal_flags: list[str]
    warning_disclaimer: str | None
    notes: str | None
    measured_at: datetime
    recorded_at: datetime


class VitalTrendsResponse(BaseModel):
    patient_id: int
    total_readings: int
    flagged_readings: int
    latest: VitalSignRead | None
    readings: list[VitalSignRead]
