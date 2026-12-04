from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SexType = Literal["female", "male", "other", "unspecified"]
BloodGroupType = Literal[
    "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "unknown"
]


class PatientCreate(BaseModel):
    mrn: str | None = Field(default=None, min_length=2, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=160)
    date_of_birth: date
    sex: SexType = "unspecified"
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=300)
    emergency_contact_name: str | None = Field(default=None, max_length=160)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    emergency_contact_relation: str | None = Field(default=None, max_length=64)
    blood_group: BloodGroupType | None = None
    allergies: list[str] = Field(default_factory=list, max_length=50)
    existing_conditions: list[str] = Field(default_factory=list, max_length=50)
    current_medications: list[str] = Field(default_factory=list, max_length=50)
    consent_given: bool = True
    portal_user_id: int | None = None

    @field_validator("date_of_birth")
    @classmethod
    def _dob_not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return value


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    date_of_birth: date | None = None
    sex: SexType | None = None
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=300)
    emergency_contact_name: str | None = Field(default=None, max_length=160)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    emergency_contact_relation: str | None = Field(default=None, max_length=64)
    blood_group: BloodGroupType | None = None
    allergies: list[str] | None = Field(default=None, max_length=50)
    existing_conditions: list[str] | None = Field(default=None, max_length=50)
    current_medications: list[str] | None = Field(default=None, max_length=50)
    consent_given: bool | None = None

    @field_validator("date_of_birth")
    @classmethod
    def _dob_not_in_future(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return value


class PatientSelfUpdate(BaseModel):
    """Permitted personal contact fields a PATIENT may self-update."""

    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=300)
    emergency_contact_name: str | None = Field(default=None, max_length=160)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    emergency_contact_relation: str | None = Field(default=None, max_length=64)


class PatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    mrn: str
    full_name: str
    date_of_birth: date
    sex: str
    phone: str | None
    email: str | None
    address: str | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    emergency_contact_relation: str | None
    blood_group: str | None
    allergies: list[str]
    existing_conditions: list[str]
    current_medications: list[str]
    consent_given: bool
    portal_user_id: int | None
    created_at: datetime
    updated_at: datetime


class PaginatedPatientsResponse(BaseModel):
    items: list[PatientRead]
    total: int
    page: int
    page_size: int
    total_pages: int
