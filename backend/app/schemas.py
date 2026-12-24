from typing import Any, Literal

from pydantic import BaseModel, Field


DocumentType = Literal["lab_report", "order_sheet", "admission_note", "progress_note", "discharge_summary"]


class PatientCreate(BaseModel):
    display_label: str | None = Field(default=None, max_length=120)
    sex: str | None = Field(default=None, max_length=20)
    birth_date: str | None = Field(default=None, max_length=40)
    diagnosis: str | None = Field(default=None, max_length=255)
    diagnosis_detail: str | None = Field(default=None, max_length=4000)
    disease_status: str | None = Field(default=None, max_length=120)
    shared_with_all: bool | None = None


class PatientOut(BaseModel):
    patient_id: str
    owner_username: str | None = None
    is_owner: bool = False
    shared_with_all: bool = False
    display_label: str | None = None
    sex: str | None = None
    birth_date: str | None = None
    age: int | None = None
    diagnosis: str | None = None
    diagnosis_code: str | None = None
    diagnosis_detail: str | None = None
    disease_status: str | None = None


class AuthStatus(BaseModel):
    auth_required: bool


class LoginIn(BaseModel):
    username: str | None = Field(default=None, max_length=80)
    password: str


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    username: str | None = None
    display_name: str | None = None
    is_admin: bool = False


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str | None = None
    is_admin: bool = False
    is_active: bool = True


class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=4, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)
    is_admin: bool = False


class PatientShareIn(BaseModel):
    shared_with_all: bool


class AdmissionEpisodeIn(BaseModel):
    episode_no: int | None = Field(default=None, ge=1)
    admission_date: str | None = Field(default=None, max_length=40)
    discharge_date: str | None = Field(default=None, max_length=40)
    department: str | None = Field(default=None, max_length=120)
    reason: str | None = Field(default=None, max_length=255)
    diagnosis_snapshot: str | None = Field(default=None, max_length=4000)
    status: str = Field(default="inpatient", max_length=40)


class AdmissionEpisodeOut(BaseModel):
    id: int
    patient_id: str
    episode_no: int
    admission_date: str | None = None
    discharge_date: str | None = None
    department: str | None = None
    reason: str | None = None
    diagnosis_snapshot: str | None = None
    status: str = "inpatient"
    created_at: Any | None = None


class UploadResponse(BaseModel):
    patient_id: str
    document_id: int
    document_type: str
    ocr_status: str
    draft_id: int
    draft_status: str
    parsed_payload: Any
    batch_id: int | None = None
    document_ids: list[int] | None = None
    image_count: int = 1
    job_id: int | None = None


class ManualInputCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=12000)
    document_type: str = "manual_note"
    patient_id: str | None = None
    display_label: str | None = Field(default=None, max_length=120)
    admission_episode_id: int | None = None


class ManualDraftCreate(BaseModel):
    payload: dict[str, Any]
    document_type: str = "manual_note"
    patient_id: str | None = None
    display_label: str | None = Field(default=None, max_length=120)
    admission_episode_id: int | None = None


class ManualInputResponse(BaseModel):
    patient_id: str
    document_id: int
    document_type: str
    draft_id: int
    draft_status: str
    parsed_payload: Any


class DraftOut(BaseModel):
    id: int
    patient_id: str
    admission_episode_id: int | None = None
    document_id: int
    batch_id: int | None = None
    document_type: str
    parser_name: str
    payload: Any
    status: str
    document: Any | None = None
    ocr_result: Any | None = None
    ocr_job: Any | None = None


class ConfirmDraftIn(BaseModel):
    payload: Any | None = None
    reviewer_note: str | None = None
    admission_episode_id: int | None = None


class RejectDraftIn(BaseModel):
    reviewer_note: str | None = None


class RecordUpdateIn(BaseModel):
    payload: dict[str, Any]


class CalendarTodoCreate(BaseModel):
    due_date: str = Field(..., min_length=4, max_length=40)
    title: str = Field(..., min_length=1, max_length=255)
    details: str | None = Field(default=None, max_length=4000)
    status: str = Field(default="pending", max_length=40)
    admission_episode_id: int | None = None


class ReminderActionIn(BaseModel):
    reminder_key: str = Field(..., min_length=1, max_length=255)
    status: str = Field(..., max_length=40)
    note: str | None = Field(default=None, max_length=1000)


class AIAssessmentIn(BaseModel):
    assessment_date: str | None = Field(default=None, max_length=40)
    admission_episode_id: int | None = None
    allow_external_ai: bool = False
