import csv
import hashlib
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth import bearer_scheme, auth_required, create_token, hash_password, require_auth, token_payload, verify_password, verify_password_hash
from app.config import get_settings
from app.database import get_db, init_db
from app.models import (
    AdmissionEpisode,
    Antibiotic,
    AuditLog,
    CalendarTodo,
    DeletedRecord,
    Document,
    ExtractionDraft,
    FeverEvent,
    Lab,
    MicrobiologyResult,
    OCRJob,
    OCRResult,
    Patient,
    ReminderAction,
    TimelineEvent,
    Treatment,
    UploadBatch,
    User,
)
from app.schemas import (
    AIAssessmentIn,
    AdmissionEpisodeIn,
    AdmissionEpisodeOut,
    AuthStatus,
    CalendarTodoCreate,
    ConfirmDraftIn,
    DraftOut,
    LoginIn,
    LoginOut,
    ManualDraftCreate,
    ManualInputCreate,
    ManualInputResponse,
    PatientCreate,
    PatientOut,
    PatientShareIn,
    RecordUpdateIn,
    RejectDraftIn,
    ReminderActionIn,
    UserCreate,
    UserOut,
    UploadResponse,
)
from app.services.fhir import lab_bundle
from app.services.parsers import parse_document
from app.services.terminology import normalize_diagnosis, normalize_drug, normalize_lab, public_terminology

settings = get_settings()
app = FastAPI(title="Hematology Patient Manager API", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    _validate_security_settings()
    init_db()
    _ensure_default_admin_user()
    Path(settings.storage_dir, "originals").mkdir(parents=True, exist_ok=True)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": "1.1.0"}


@app.get("/api/terminology")
def get_terminology(auth: None = Depends(require_auth)) -> dict:
    return public_terminology()


@app.get("/api/ocr/status")
def get_ocr_status(auth: None = Depends(require_auth)) -> dict[str, str | bool | int | list[str]]:
    provider = settings.ocr_provider.lower()
    external = provider in {"qwen", "qwen_ocr", "dashscope", "ai"}
    return {
        "provider": provider,
        "model": settings.ocr_model,
        "external_transfer": external,
        "external_allowed": settings.allow_external_ocr,
        "max_upload_mb": settings.max_upload_mb,
        "allowed_content_types": settings.allowed_upload_content_type_list,
        "delete_lab_original_after_confirm": settings.delete_lab_original_after_confirm,
        "queue_enabled": settings.ocr_queue_enabled,
    }


@app.get("/api/auth/status", response_model=AuthStatus)
def get_auth_status() -> AuthStatus:
    return AuthStatus(auth_required=auth_required())


@app.post("/api/auth/login", response_model=LoginOut)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> LoginOut:
    user_count = db.query(User).count()
    if user_count and payload.username:
        user = db.query(User).filter(User.username == payload.username.strip(), User.is_active == True).first()  # noqa: E712
        if not user or not verify_password_hash(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid username or password")
        token, expires_in = create_token(user.username, user.id, bool(user.is_admin))
        return LoginOut(
            access_token=token,
            expires_in_seconds=expires_in,
            username=user.username,
            display_name=user.display_name,
            is_admin=bool(user.is_admin),
        )
    if user_count and verify_password(payload.password):
        user = db.query(User).filter(User.username == "doctor", User.is_active == True).first()  # noqa: E712
        if user:
            token, expires_in = create_token(user.username, user.id, bool(user.is_admin))
            return LoginOut(
                access_token=token,
                expires_in_seconds=expires_in,
                username=user.username,
                display_name=user.display_name,
                is_admin=bool(user.is_admin),
            )
    if not auth_required():
        token, expires_in = create_token()
        return LoginOut(access_token=token, expires_in_seconds=expires_in)
    if not verify_password(payload.password):
        raise HTTPException(status_code=401, detail="Invalid password")
    token, expires_in = create_token()
    return LoginOut(access_token=token, expires_in_seconds=expires_in)


@app.get("/api/users/me", response_model=UserOut | None)
def get_me(db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    current = _current_user(db, credentials)
    return _user_out(current) if current else None


@app.get("/api/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> list[UserOut]:
    _require_admin_user(db, credentials)
    users = db.query(User).order_by(User.created_at.asc()).all()
    return [_user_out(user) for user in users]


@app.post("/api/users", response_model=UserOut)
def create_user(payload: UserCreate, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> UserOut:
    _require_admin_user(db, credentials)
    username = payload.username.strip()
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(
        username=username,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        is_admin=payload.is_admin,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@app.delete("/api/users/{user_id}")
def deactivate_user(user_id: int, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict[str, str | int]:
    current = _require_admin_user(db, credentials)
    if current.id == user_id:
        raise HTTPException(status_code=400, detail="Cannot deactivate yourself")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    db.commit()
    return {"status": "deactivated", "user_id": user_id}


@app.post("/api/patients", response_model=PatientOut)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> PatientOut:
    current = _current_user(db, credentials)
    patient = Patient(
        **_patient_fields(payload),
        owner_user_id=current.id if current else None,
        shared_with_all=bool(payload.shared_with_all),
    )
    db.add(patient)
    db.flush()
    _audit_log(db, current, patient.patient_id, "create", "patient", patient.patient_id, after=patient)
    db.commit()
    db.refresh(patient)
    return _patient_out(patient, current, db)


@app.get("/api/patients", response_model=list[PatientOut])
def list_patients(
    q: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> list[PatientOut]:
    current = _current_user(db, credentials)
    query = _visible_patient_query(db, current)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(
            (Patient.patient_id.ilike(pattern))
            | (Patient.display_label.ilike(pattern))
            | (Patient.diagnosis.ilike(pattern))
            | (Patient.diagnosis_detail.ilike(pattern))
            | (Patient.disease_status.ilike(pattern))
        )
    patients = query.order_by(Patient.created_at.desc()).limit(100).all()
    return [_patient_out(p, current, db) for p in patients]


@app.put("/api/patients/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: str,
    payload: PatientCreate,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> PatientOut:
    current = _current_user(db, credentials)
    patient = _require_patient_owner(db, patient_id, current)
    before = _json_safe(patient)
    for key, value in _patient_fields(payload).items():
        setattr(patient, key, value)
    _audit_log(db, current, patient_id, "update", "patient", patient_id, before=before, after=patient)
    db.commit()
    db.refresh(patient)
    return _patient_out(patient, current, db)


@app.put("/api/patients/{patient_id}/share", response_model=PatientOut)
def update_patient_share(
    patient_id: str,
    payload: PatientShareIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> PatientOut:
    current = _current_user(db, credentials)
    patient = _require_patient_owner(db, patient_id, current)
    before = _json_safe(patient)
    patient.shared_with_all = payload.shared_with_all
    _audit_log(db, current, patient_id, "share_update", "patient", patient_id, before=before, after=patient)
    db.commit()
    db.refresh(patient)
    return _patient_out(patient, current, db)


@app.get("/api/patients/{patient_id}/admission-episodes", response_model=list[AdmissionEpisodeOut])
def list_admission_episodes(
    patient_id: str,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> list[AdmissionEpisodeOut]:
    current = _current_user(db, credentials)
    _get_accessible_patient(db, patient_id, current)
    episodes = _admission_episode_query(db, patient_id).all()
    return [_admission_episode_out(item) for item in episodes]


@app.post("/api/patients/{patient_id}/admission-episodes", response_model=AdmissionEpisodeOut)
def create_admission_episode(
    patient_id: str,
    payload: AdmissionEpisodeIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AdmissionEpisodeOut:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    episode = AdmissionEpisode(patient_id=patient_id, **_admission_episode_fields(db, patient_id, payload))
    db.add(episode)
    db.flush()
    _audit_log(db, current, patient_id, "create", "admission_episode", episode.id, after=episode)
    db.commit()
    db.refresh(episode)
    return _admission_episode_out(episode)


@app.put("/api/patients/{patient_id}/admission-episodes/{episode_id}", response_model=AdmissionEpisodeOut)
def update_admission_episode(
    patient_id: str,
    episode_id: int,
    payload: AdmissionEpisodeIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AdmissionEpisodeOut:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    episode = _get_patient_episode(db, patient_id, episode_id)
    before = _json_safe(episode)
    for key, value in _admission_episode_fields(db, patient_id, payload, existing=episode).items():
        setattr(episode, key, value)
    _audit_log(db, current, patient_id, "update", "admission_episode", episode.id, before=before, after=episode)
    db.commit()
    db.refresh(episode)
    return _admission_episode_out(episode)


@app.delete("/api/patients/{patient_id}/admission-episodes/{episode_id}")
def delete_admission_episode(
    patient_id: str,
    episode_id: int,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int]:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    episode = _get_patient_episode(db, patient_id, episode_id)
    before = _json_safe(episode)
    deleted_record = _store_deleted_record(db, current, patient_id, "admission_episodes", episode_id, before)
    episode.status = "deleted"
    _audit_log(db, current, patient_id, "delete", "admission_episode", episode.id, before=before)
    db.commit()
    return {"status": "soft_deleted", "episode_id": episode_id, "deleted_record_id": deleted_record.id}


@app.delete("/api/patients/{patient_id}")
def delete_patient(patient_id: str, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict[str, str | int]:
    current = _current_user(db, credentials)
    patient = _require_patient_owner(db, patient_id, current)
    before = _json_safe(patient)
    patient.deleted_at = datetime.utcnow()
    patient.deleted_by_user_id = current.id if current else None
    _audit_log(db, current, patient_id, "delete", "patient", patient_id, before=before)
    db.commit()
    return {"status": "soft_deleted", "patient_id": patient_id, "deleted_files": 0}


@app.get("/api/patients-deleted", response_model=list[PatientOut])
def list_deleted_patients(db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> list[PatientOut]:
    current = _current_user(db, credentials)
    query = db.query(Patient).filter(Patient.deleted_at.is_not(None))
    if current and not current.is_admin:
        query = query.filter((Patient.owner_user_id == current.id) | (Patient.owner_user_id.is_(None)))
    patients = query.order_by(Patient.deleted_at.desc()).limit(100).all()
    return [_patient_out(patient, current, db) for patient in patients]


@app.post("/api/patients/{patient_id}/restore", response_model=PatientOut)
def restore_patient(patient_id: str, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> PatientOut:
    current = _current_user(db, credentials)
    patient = _require_deleted_patient_owner(db, patient_id, current)
    before = _json_safe(patient)
    patient.deleted_at = None
    patient.deleted_by_user_id = None
    _audit_log(db, current, patient_id, "restore", "patient", patient_id, before=before, after=patient)
    db.commit()
    db.refresh(patient)
    return _patient_out(patient, current, db)


@app.post("/api/documents/upload", response_model=UploadResponse)
async def upload_document(
    document_type: str = Form(...),
    patient_id: str | None = Form(default=None),
    display_label: str | None = Form(default=None),
    admission_episode_id: int | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UploadResponse:
    if not settings.ocr_queue_enabled:
        raise HTTPException(status_code=503, detail="OCR queue is disabled")
    if document_type not in {"lab_report", "order_sheet", "admission_note", "progress_note", "discharge_summary"}:
        raise HTTPException(status_code=400, detail="Unsupported document_type")

    current = _current_user(db, credentials)
    patient = _get_or_create_patient(db, patient_id, display_label, current)
    episode_id = _validate_episode_id(db, patient.patient_id, admission_episode_id)
    saved_path, content_type, file_hash = await _save_original(file)

    document = Document(
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=document_type,
        original_filename=file.filename or "upload",
        storage_path=str(saved_path),
        file_hash=file_hash,
        content_type=content_type,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    ocr_result = OCRResult(
        document_id=document.id,
        engine=settings.ocr_provider,
        raw_text="",
        raw_blocks=[],
        status="queued",
    )
    db.add(ocr_result)
    draft = ExtractionDraft(
        document_id=document.id,
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=document_type,
        parser_name="ocr_queue_v1",
        payload={"warnings": ["OCR 正在后台处理中，请稍后刷新待确认区。"]},
        status="processing",
    )
    db.add(draft)
    db.flush()
    job = OCRJob(
        patient_id=patient.patient_id,
        document_id=document.id,
        draft_id=draft.id,
        max_attempts=settings.ocr_job_max_attempts,
    )
    db.add(job)
    db.flush()
    document.status = "ocr_queued"
    _audit_log(db, current, patient.patient_id, "upload", "document", document.id, after={"document_type": document_type, "draft_id": draft.id, "job_id": job.id, "ocr_status": "queued"})
    db.commit()
    db.refresh(draft)

    return UploadResponse(
        patient_id=patient.patient_id,
        document_id=document.id,
        document_type=document_type,
        ocr_status="queued",
        draft_id=draft.id,
        draft_status=draft.status,
        parsed_payload=draft.payload,
        job_id=job.id,
    )


@app.post("/api/documents/batch-upload", response_model=UploadResponse)
async def batch_upload_documents(
    document_type: str = Form(...),
    patient_id: str | None = Form(default=None),
    display_label: str | None = Form(default=None),
    admission_episode_id: int | None = Form(default=None),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UploadResponse:
    if not settings.ocr_queue_enabled:
        raise HTTPException(status_code=503, detail="OCR queue is disabled")
    if document_type not in {"lab_report", "order_sheet", "admission_note", "progress_note", "discharge_summary"}:
        raise HTTPException(status_code=400, detail="Unsupported document_type")
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    if len(files) > 12:
        raise HTTPException(status_code=400, detail="Batch upload supports up to 12 images at a time")

    current = _current_user(db, credentials)
    patient = _get_or_create_patient(db, patient_id, display_label, current)
    episode_id = _validate_episode_id(db, patient.patient_id, admission_episode_id)
    batch = UploadBatch(patient_id=patient.patient_id, admission_episode_id=episode_id, document_type=document_type, image_count=len(files))
    db.add(batch)
    db.commit()
    db.refresh(batch)

    documents: list[Document] = []
    ocr_results: list[OCRResult] = []

    for index, file in enumerate(files, start=1):
        saved_path, content_type, file_hash = await _save_original(file)
        document = Document(
            patient_id=patient.patient_id,
            admission_episode_id=episode_id,
            batch_id=batch.id,
            document_type=document_type,
            original_filename=file.filename or f"batch-page-{index}.jpg",
            storage_path=str(saved_path),
            file_hash=file_hash,
            content_type=content_type,
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        ocr_result = OCRResult(
            document_id=document.id,
            engine=settings.ocr_provider,
            raw_text="",
            raw_blocks=[],
            status="queued",
        )
        db.add(ocr_result)
        documents.append(document)
        ocr_results.append(ocr_result)
        document.status = "ocr_queued"
        db.commit()

    payload = {
        "warnings": ["批量 OCR 正在后台处理中，请稍后刷新待确认区。"],
        "batch_info": {
            "batch_id": batch.id,
            "image_count": len(documents),
            "document_ids": [document.id for document in documents],
            "filenames": [document.original_filename for document in documents],
        },
    }
    draft = ExtractionDraft(
        document_id=documents[0].id,
        batch_id=batch.id,
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=document_type,
        parser_name="batch_ocr_queue_v1",
        payload=payload,
        status="processing",
    )
    db.add(draft)
    db.flush()
    job = OCRJob(
        patient_id=patient.patient_id,
        batch_id=batch.id,
        draft_id=draft.id,
        max_attempts=settings.ocr_job_max_attempts,
    )
    db.add(job)
    db.flush()
    batch.status = "ocr_queued"
    _audit_log(db, current, patient.patient_id, "batch_upload", "upload_batch", batch.id, after={"document_type": document_type, "draft_id": draft.id, "job_id": job.id, "image_count": len(documents), "ocr_status": "queued"})
    db.commit()
    db.refresh(draft)

    return UploadResponse(
        patient_id=patient.patient_id,
        document_id=documents[0].id,
        document_type=document_type,
        ocr_status="queued",
        draft_id=draft.id,
        draft_status=draft.status,
        parsed_payload=draft.payload,
        batch_id=batch.id,
        document_ids=[document.id for document in documents],
        image_count=len(documents),
        job_id=job.id,
    )


@app.get("/api/ocr/jobs/{job_id}")
def get_ocr_job(job_id: int, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    current = _current_user(db, credentials)
    job = db.get(OCRJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="OCR job not found")
    _get_accessible_patient(db, job.patient_id, current)
    return _to_dict(job, ["id", "patient_id", "document_id", "batch_id", "draft_id", "status", "attempts", "max_attempts", "error_message", "queued_at", "started_at", "finished_at"])


@app.post("/api/ocr/jobs/{job_id}/retry")
def retry_ocr_job(job_id: int, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    current = _current_user(db, credentials)
    job = db.get(OCRJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="OCR job not found")
    _require_patient_owner(db, job.patient_id, current)
    if job.status not in {"failed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Only failed or cancelled OCR jobs can be retried")
    job.status = "queued"
    job.attempts = 0
    job.error_message = None
    job.started_at = None
    job.finished_at = None
    draft = db.get(ExtractionDraft, job.draft_id)
    if draft:
        draft.status = "processing"
        draft.payload = {"warnings": ["OCR 已重新排队，请稍后刷新待确认区。"]}
    _audit_log(db, current, job.patient_id, "retry", "ocr_job", job.id)
    db.commit()
    return {"status": "queued", "job_id": job.id}


@app.post("/api/manual-inputs/analyze", response_model=ManualInputResponse)
def analyze_manual_input(
    payload: ManualInputCreate,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> ManualInputResponse:
    if payload.document_type not in {
        "manual_note",
        "lab_report",
        "order_sheet",
        "admission_note",
        "progress_note",
        "discharge_summary",
    }:
        raise HTTPException(status_code=400, detail="Unsupported document_type")

    current = _current_user(db, credentials)
    patient = _get_or_create_patient(db, payload.patient_id, payload.display_label, current)
    episode_id = _validate_episode_id(db, patient.patient_id, payload.admission_episode_id)
    document = Document(
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=payload.document_type,
        original_filename="manual-input.txt",
        storage_path=f"manual://{uuid4().hex}",
        content_type="text/plain",
        status="draft_pending",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    parser_name, parsed_payload = _safe_parse_document(payload.document_type, payload.text)
    draft = ExtractionDraft(
        document_id=document.id,
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=payload.document_type,
        parser_name=f"manual_{parser_name}",
        payload=parsed_payload,
        status="pending",
    )
    db.add(draft)
    db.flush()
    _audit_log(db, current, patient.patient_id, "manual_analyze", "document", document.id, after={"document_type": payload.document_type, "draft_id": draft.id})
    db.commit()
    db.refresh(draft)

    return ManualInputResponse(
        patient_id=patient.patient_id,
        document_id=document.id,
        document_type=payload.document_type,
        draft_id=draft.id,
        draft_status=draft.status,
        parsed_payload=draft.payload,
    )


@app.post("/api/manual-inputs/draft", response_model=ManualInputResponse)
def create_manual_draft(
    payload: ManualDraftCreate,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> ManualInputResponse:
    if payload.document_type not in {
        "manual_note",
        "lab_report",
        "order_sheet",
        "admission_note",
        "progress_note",
        "discharge_summary",
    }:
        raise HTTPException(status_code=400, detail="Unsupported document_type")

    current = _current_user(db, credentials)
    patient = _get_or_create_patient(db, payload.patient_id, payload.display_label, current)
    episode_id = _validate_episode_id(db, patient.patient_id, payload.admission_episode_id)
    document = Document(
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=payload.document_type,
        original_filename="manual-structured.json",
        storage_path=f"manual://{uuid4().hex}",
        content_type="application/json",
        status="draft_pending",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    draft = ExtractionDraft(
        document_id=document.id,
        patient_id=patient.patient_id,
        admission_episode_id=episode_id,
        document_type=payload.document_type,
        parser_name="manual_structured_direct_v1",
        payload=payload.payload,
        status="pending",
    )
    db.add(draft)
    db.flush()
    _audit_log(db, current, patient.patient_id, "manual_draft", "document", document.id, after={"document_type": payload.document_type, "draft_id": draft.id})
    db.commit()
    db.refresh(draft)

    return ManualInputResponse(
        patient_id=patient.patient_id,
        document_id=document.id,
        document_type=payload.document_type,
        draft_id=draft.id,
        draft_status=draft.status,
        parsed_payload=draft.payload,
    )


@app.get("/api/drafts", response_model=list[DraftOut])
def list_drafts(
    status: str = "pending",
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> list[DraftOut]:
    current = _current_user(db, credentials)
    visible_patients = _visible_patient_query(db, current).with_entities(Patient.patient_id).subquery()
    drafts = (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.status == status, ExtractionDraft.patient_id.in_(visible_patients))
        .order_by(ExtractionDraft.created_at.desc())
        .all()
    )
    return [_draft_out(draft) for draft in drafts]


@app.get("/api/drafts/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: int, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> DraftOut:
    current = _current_user(db, credentials)
    draft = db.get(ExtractionDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    _get_accessible_patient(db, draft.patient_id, current)
    return _draft_out(draft)


@app.get("/api/documents/{document_id}/image")
def get_document_image(document_id: int, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> FileResponse:
    current = _current_user(db, credentials)
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    _get_accessible_patient(db, document.patient_id, current)
    if document.status == "deleted":
        raise HTTPException(status_code=404, detail="Document is in recycle bin")
    if document.storage_path.startswith("manual://"):
        raise HTTPException(status_code=404, detail="Manual input has no original image")
    if document.storage_path.startswith("deleted://"):
        raise HTTPException(status_code=404, detail="Original image was deleted after confirmation")
    path = Path(document.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Original file not found")
    return FileResponse(path, media_type=document.content_type or "application/octet-stream", filename=document.original_filename)


@app.post("/api/drafts/{draft_id}/confirm")
def confirm_draft(
    draft_id: int,
    payload: ConfirmDraftIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int]:
    current = _current_user(db, credentials)
    draft = db.get(ExtractionDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    _require_patient_owner(db, draft.patient_id, current)
    if draft.status != "pending":
        raise HTTPException(status_code=409, detail="Draft is not pending")

    confirmed_payload = payload.payload if payload.payload is not None else draft.payload
    before = _json_safe(draft)
    if payload.admission_episode_id is not None:
        draft.admission_episode_id = _validate_episode_id(db, draft.patient_id, payload.admission_episode_id)
        if draft.document:
            draft.document.admission_episode_id = draft.admission_episode_id
        if draft.batch_id:
            batch = db.get(UploadBatch, draft.batch_id)
            if batch:
                batch.admission_episode_id = draft.admission_episode_id
    if draft.admission_episode_id is None:
        inferred_episode = _ensure_or_infer_episode_for_payload(db, draft.patient_id, confirmed_payload)
        if inferred_episode:
            draft.admission_episode_id = inferred_episode.id
            if draft.document:
                draft.document.admission_episode_id = inferred_episode.id
            if draft.batch_id:
                batch = db.get(UploadBatch, draft.batch_id)
                if batch:
                    batch.admission_episode_id = inferred_episode.id
    _write_confirmed_payload(db, draft, confirmed_payload)
    draft.payload = confirmed_payload
    draft.status = "confirmed"
    draft.reviewer_note = payload.reviewer_note
    draft.confirmed_at = datetime.utcnow()
    draft.document.status = "confirmed"
    _audit_log(db, current, draft.patient_id, "confirm", "extraction_draft", draft.id, before=before, after=draft)
    db.commit()
    _delete_lab_original_after_confirm(db, draft)
    return {"status": "confirmed", "draft_id": draft.id}


@app.post("/api/drafts/{draft_id}/reject")
def reject_draft(
    draft_id: int,
    payload: RejectDraftIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int]:
    current = _current_user(db, credentials)
    draft = db.get(ExtractionDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    _require_patient_owner(db, draft.patient_id, current)
    before = _json_safe(draft)
    draft.status = "rejected"
    draft.reviewer_note = payload.reviewer_note
    draft.document.status = "rejected"
    _audit_log(db, current, draft.patient_id, "reject", "extraction_draft", draft.id, before=before, after=draft)
    db.commit()
    return {"status": "rejected", "draft_id": draft.id}


@app.get("/api/patients/{patient_id}/summary")
def patient_summary(patient_id: str, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    current = _current_user(db, credentials)
    _get_accessible_patient(db, patient_id, current)
    return _patient_summary_payload(db, patient_id, current)


@app.post("/api/patients/{patient_id}/ai-assessment")
def ai_assessment(
    patient_id: str,
    payload: AIAssessmentIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    current = _current_user(db, credentials)
    _get_accessible_patient(db, patient_id, current)
    summary = _patient_summary_payload(db, patient_id, current)
    if payload.admission_episode_id is not None:
        _validate_episode_id(db, patient_id, payload.admission_episode_id)
        summary = _summary_for_episode(summary, payload.admission_episode_id)
    assessment_date = payload.assessment_date or datetime.utcnow().date().isoformat()
    compact = _assessment_context(summary, assessment_date)
    fallback = _rule_based_assessment(compact)
    if not payload.allow_external_ai:
        fallback["warnings"].append("External AI was not authorized for this assessment; local rules were used.")
        _audit_log(db, current, patient_id, "assess_local", "ai_assessment", after={"assessment_date": assessment_date, "admission_episode_id": payload.admission_episode_id})
        db.commit()
        return fallback
    _require_patient_owner(db, patient_id, current)
    if not settings.external_data_transfer_acknowledged:
        raise HTTPException(status_code=503, detail="External AI data transfer has not been approved by the administrator")
    if not settings.llm_endpoint or not settings.llm_api_key:
        _audit_log(db, current, patient_id, "assess_local", "ai_assessment", after={"assessment_date": assessment_date, "reason": "llm_not_configured"})
        db.commit()
        return fallback
    try:
        llm_payload = _llm_assessment(_deidentified_external_context(compact, assessment_date))
        llm_payload.setdefault("assessment_date", assessment_date)
        llm_payload.setdefault("patient_id", patient_id)
        llm_payload.setdefault("mode", "ai_assisted_review")
        llm_payload.setdefault("safety_note", fallback["safety_note"])
        _audit_log(db, current, patient_id, "assess_external", "ai_assessment", after={"assessment_date": assessment_date, "admission_episode_id": payload.admission_episode_id, "model": settings.llm_model})
        db.commit()
        return llm_payload
    except Exception as exc:
        fallback["warnings"].append(f"LLM assessment failed: {exc}")
        _audit_log(db, current, patient_id, "assess_external_failed", "ai_assessment", after={"assessment_date": assessment_date, "model": settings.llm_model})
        db.commit()
        return fallback


@app.post("/api/patients/{patient_id}/todos")
def create_calendar_todo(
    patient_id: str,
    payload: CalendarTodoCreate,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    episode_id = _validate_episode_id(db, patient_id, payload.admission_episode_id)
    todo = CalendarTodo(
        patient_id=patient_id,
        admission_episode_id=episode_id,
        due_date=payload.due_date,
        title=payload.title,
        details=payload.details,
        status=payload.status or "pending",
    )
    db.add(todo)
    db.flush()
    _audit_log(db, current, patient_id, "create", "calendar_todo", todo.id, after=todo)
    db.commit()
    db.refresh(todo)
    return {"status": "created", "todo": _to_dict(todo, ["id", "due_date", "title", "details", "status", "created_at"])}


@app.post("/api/patients/{patient_id}/reminders")
def handle_reminder_action(
    patient_id: str,
    payload: ReminderActionIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    if payload.status not in {"confirmed", "cancelled"}:
        raise HTTPException(status_code=400, detail="Unsupported reminder status")
    action = (
        db.query(ReminderAction)
        .filter(ReminderAction.patient_id == patient_id, ReminderAction.reminder_key == payload.reminder_key)
        .first()
    )
    if not action:
        action = ReminderAction(patient_id=patient_id, reminder_key=payload.reminder_key)
        db.add(action)
    action.status = payload.status
    action.note = payload.note
    action.handled_at = datetime.utcnow()
    db.flush()
    _audit_log(db, current, patient_id, "handle", "reminder_action", action.id, after=action)
    db.commit()
    db.refresh(action)
    return {
        "status": action.status,
        "reminder_action": _to_dict(action, ["id", "reminder_key", "status", "note", "handled_at", "created_at"]),
    }


@app.delete("/api/patients/{patient_id}/records/{record_type}/{record_id}")
def delete_patient_record(
    patient_id: str,
    record_type: str,
    record_id: int,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int]:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)

    if record_type == "documents":
        document = db.query(Document).filter(Document.id == record_id, Document.patient_id == patient_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="Record not found")
        before = _json_safe(document)
        deleted_record = _store_deleted_record(db, current, patient_id, record_type, record_id, before)
        document.status = "deleted"
        _audit_log(db, current, patient_id, "delete", "documents", record_id, before=before)
        db.commit()
        return {"status": "soft_deleted", "record_type": record_type, "record_id": record_id, "deleted_record_id": deleted_record.id, "deleted_files": 0}

    model_map = {
        "labs": Lab,
        "timeline_events": TimelineEvent,
        "treatments": Treatment,
        "fever_events": FeverEvent,
        "antibiotics": Antibiotic,
        "microbiology_results": MicrobiologyResult,
        "calendar_todos": CalendarTodo,
    }
    model = model_map.get(record_type)
    if not model:
        raise HTTPException(status_code=400, detail="Unsupported record_type")
    record = db.query(model).filter(model.id == record_id, model.patient_id == patient_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    before = _json_safe(record)
    deleted_record = _store_deleted_record(db, current, patient_id, record_type, record_id, before)
    _audit_log(db, current, patient_id, "delete", record_type, record_id, before=before)
    db.delete(record)
    db.commit()
    return {"status": "deleted", "record_type": record_type, "record_id": record_id, "deleted_record_id": deleted_record.id}


@app.get("/api/patients/{patient_id}/deleted-records")
def list_deleted_records(
    patient_id: str,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> list[dict]:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    rows = (
        db.query(DeletedRecord)
        .filter(DeletedRecord.patient_id == patient_id, DeletedRecord.restored_at.is_(None))
        .order_by(DeletedRecord.deleted_at.desc())
        .limit(200)
        .all()
    )
    return [_deleted_record_out(row) for row in rows]


@app.post("/api/patients/{patient_id}/deleted-records/{deleted_record_id}/restore")
def restore_deleted_record(
    patient_id: str,
    deleted_record_id: int,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)
    deleted = (
        db.query(DeletedRecord)
        .filter(DeletedRecord.id == deleted_record_id, DeletedRecord.patient_id == patient_id, DeletedRecord.restored_at.is_(None))
        .first()
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Deleted record not found")
    restored_id = _restore_deleted_record(db, deleted)
    deleted.restored_at = datetime.utcnow()
    deleted.restored_by_user_id = current.id if current else None
    _audit_log(db, current, patient_id, "restore", deleted.record_type, restored_id, before=deleted.snapshot)
    db.commit()
    return {"status": "restored", "record_type": deleted.record_type, "record_id": restored_id}


@app.put("/api/patients/{patient_id}/records/{record_type}/{record_id}")
def update_patient_record(
    patient_id: str,
    record_type: str,
    record_id: int,
    payload: RecordUpdateIn,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int | dict]:
    current = _current_user(db, credentials)
    _require_patient_owner(db, patient_id, current)

    if record_type == "documents":
        document = db.query(Document).filter(Document.id == record_id, Document.patient_id == patient_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="Record not found")
        before = _json_safe(document)
        allowed = _record_update_fields()[record_type]
        cleaned = _pick(payload.payload, allowed)
        if "admission_episode_id" in cleaned:
            cleaned["admission_episode_id"] = _validate_episode_id(db, patient_id, cleaned.get("admission_episode_id"))
        for key, value in cleaned.items():
            setattr(document, key, value)
        _audit_log(db, current, patient_id, "update", "documents", record_id, before=before, after=document)
        db.commit()
        db.refresh(document)
        return {"status": "updated", "record_type": record_type, "record_id": record_id, "record": _to_dict(document, ["id", *allowed])}

    model = _record_model_map().get(record_type)
    allowed = _record_update_fields().get(record_type)
    if not model or not allowed:
        raise HTTPException(status_code=400, detail="Unsupported record_type")
    record = db.query(model).filter(model.id == record_id, model.patient_id == patient_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    before = _json_safe(record)

    cleaned = _pick(payload.payload, allowed)
    if "admission_episode_id" in cleaned:
        cleaned["admission_episode_id"] = _validate_episode_id(db, patient_id, cleaned.get("admission_episode_id"))
    if record_type == "labs":
        term = normalize_lab(cleaned.get("item_name"))
        cleaned["item_name"] = term["name"]
        cleaned["standard_code"] = term["code"]
        cleaned["standard_name"] = term["display_name"]
        cleaned["unit"] = cleaned.get("unit") or term["default_unit"]
        cleaned["abnormal_flag"] = cleaned.get("abnormal_flag") or _lab_abnormal_flag(cleaned.get("item_name"), cleaned.get("value"))
    if record_type in {"treatments", "antibiotics"}:
        term = normalize_drug(cleaned.get("drug_name"))
        cleaned["drug_name"] = term["name"]
        cleaned["standard_code"] = term["code"]
        cleaned["standard_name"] = term["name"] if term["code"] else None
        if record_type == "treatments":
            cleaned["category"] = cleaned.get("category") or term["category"]
            cleaned["support_type"] = cleaned.get("support_type") or term["support_type"]
    for key, value in cleaned.items():
        setattr(record, key, value)
    _audit_log(db, current, patient_id, "update", record_type, record_id, before=before, after=record)
    db.commit()
    db.refresh(record)
    return {"status": "updated", "record_type": record_type, "record_id": record_id, "record": _to_dict(record, ["id", *allowed])}


@app.get("/api/patients/{patient_id}/export.fhir.json")
def export_labs_fhir(patient_id: str, db: Session = Depends(get_db),
                     credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> Response:
    current = _current_user(db, credentials)
    if current is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    patient = _require_patient_owner(db, patient_id, current)
    if not current.is_admin and patient.owner_user_id != current.id:
        raise HTTPException(status_code=403, detail="Owner or admin required")
    rows = db.query(Lab).filter(Lab.patient_id == patient_id).order_by(Lab.id).all()
    return Response(
        content=json.dumps(lab_bundle(rows), ensure_ascii=False, allow_nan=False),
        media_type="application/fhir+json",
        headers={"Content-Disposition": 'attachment; filename="labs.fhir.json"',
                 "Cache-Control": "no-store"},
    )



@app.get("/api/patients/{patient_id}/export.json")
def export_patient_json(patient_id: str, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> Response:
    current = _current_user(db, credentials)
    _get_accessible_patient(db, patient_id, current)
    payload = _patient_summary_payload(db, patient_id, current)
    content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{patient_id}-summary.json"'},
    )


@app.get("/api/patients/{patient_id}/export.zip")
def export_patient_zip(patient_id: str, db: Session = Depends(get_db), credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> Response:
    current = _current_user(db, credentials)
    _get_accessible_patient(db, patient_id, current)
    payload = _patient_summary_payload(db, patient_id, current)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("summary.json", json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
        for key in [
            "documents",
            "confirmed_drafts",
            "labs",
            "timeline_events",
            "treatments",
            "fever_events",
            "antibiotics",
            "microbiology_results",
        ]:
            zf.writestr(f"{key}.csv", _csv_bytes(payload.get(key, [])))
    return Response(
        content=archive.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{patient_id}-export.zip"'},
    )


def _patient_summary_payload(db: Session, patient_id: str, current_user: User | None = None) -> dict:
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    owner_username = None
    if patient.owner_user_id:
        owner = db.get(User, patient.owner_user_id)
        owner_username = owner.username if owner else None
    can_view_audit = bool(
        current_user
        and (current_user.is_admin or patient.owner_user_id == current_user.id)
    ) or patient.owner_user_id is None
    return {
        "patient_id": patient.patient_id,
        "owner_username": owner_username,
        "is_owner": bool(current_user and (current_user.is_admin or patient.owner_user_id == current_user.id)) or patient.owner_user_id is None,
        "shared_with_all": bool(patient.shared_with_all),
        "display_label": patient.display_label,
        "sex": patient.sex,
        "birth_date": patient.birth_date,
        "age": _calculate_age(patient.birth_date),
        "diagnosis": patient.diagnosis,
        "diagnosis_code": patient.diagnosis_code,
        "diagnosis_detail": patient.diagnosis_detail,
        "disease_status": patient.disease_status,
        "admission_episodes": [
            _admission_episode_out(item).dict()
            for item in _admission_episode_query(db, patient_id).all()
        ],
        "documents": [
            _to_dict(item, ["id", "admission_episode_id", "batch_id", "document_type", "original_filename", "status", "created_at"])
            for item in db.query(Document).filter(Document.patient_id == patient_id, Document.status != "deleted").order_by(Document.created_at.desc()).all()
        ],
        "confirmed_drafts": [
            _to_dict(item, ["id", "admission_episode_id", "document_id", "batch_id", "document_type", "parser_name", "payload", "confirmed_at"])
            for item in db.query(ExtractionDraft)
            .filter(ExtractionDraft.patient_id == patient_id, ExtractionDraft.status == "confirmed")
            .order_by(ExtractionDraft.confirmed_at.desc())
            .all()
        ],
        "labs": [_to_dict(item, ["id", "admission_episode_id", "item_name", "standard_code", "standard_name", "value", "unit", "reference_range", "abnormal_flag", "measured_at"]) for item in db.query(Lab).filter(Lab.patient_id == patient_id).all()],
        "timeline_events": [_to_dict(item, ["id", "admission_episode_id", "event_type", "event_date", "title", "details"]) for item in db.query(TimelineEvent).filter(TimelineEvent.patient_id == patient_id).all()],
        "treatments": [
            _to_dict(
                item,
                [
                    "id",
                    "admission_episode_id",
                    "drug_name",
                    "standard_code",
                    "standard_name",
                    "regimen_name",
                    "components",
                    "dose",
                    "route",
                    "frequency",
                    "start_date",
                    "end_date",
                    "planned_end_date",
                    "actual_end_date",
                    "stop_reason",
                    "order_time",
                    "order_type",
                    "order_status",
                    "category",
                    "support_type",
                    "note",
                ],
            )
            for item in db.query(Treatment).filter(Treatment.patient_id == patient_id).all()
        ],
        "fever_events": [_to_dict(item, ["id", "admission_episode_id", "occurred_at", "temperature_c", "context"]) for item in db.query(FeverEvent).filter(FeverEvent.patient_id == patient_id).all()],
        "antibiotics": [
            _to_dict(item, ["id", "admission_episode_id", "drug_name", "standard_code", "standard_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "stop_reason", "order_time", "order_type", "order_status", "indication"])
            for item in db.query(Antibiotic).filter(Antibiotic.patient_id == patient_id).all()
        ],
        "microbiology_results": [_to_dict(item, ["id", "admission_episode_id", "specimen", "organism", "susceptibility", "collected_at"]) for item in db.query(MicrobiologyResult).filter(MicrobiologyResult.patient_id == patient_id).all()],
        "calendar_todos": [
            _to_dict(item, ["id", "admission_episode_id", "due_date", "title", "details", "status", "created_at"])
            for item in db.query(CalendarTodo).filter(CalendarTodo.patient_id == patient_id).order_by(CalendarTodo.due_date.asc(), CalendarTodo.created_at.asc()).all()
        ],
        "reminder_actions": [
            _to_dict(item, ["id", "reminder_key", "status", "note", "handled_at", "created_at"])
            for item in db.query(ReminderAction).filter(ReminderAction.patient_id == patient_id).order_by(ReminderAction.handled_at.desc()).all()
        ],
        "audit_logs": [
            _to_dict(item, ["id", "user_id", "action", "entity_type", "entity_id", "created_at"])
            for item in db.query(AuditLog).filter(AuditLog.patient_id == patient_id).order_by(AuditLog.created_at.desc()).limit(100).all()
        ] if can_view_audit else [],
        "deleted_records": [
            _deleted_record_out(item)
            for item in db.query(DeletedRecord)
            .filter(DeletedRecord.patient_id == patient_id, DeletedRecord.restored_at.is_(None))
            .order_by(DeletedRecord.deleted_at.desc())
            .limit(200)
            .all()
        ] if can_view_audit else [],
    }


def _validate_security_settings() -> None:
    errors = []
    if not settings.app_password or len(settings.app_password) < 12:
        errors.append("APP_PASSWORD must contain at least 12 characters")
    if not settings.auth_secret or settings.auth_secret == "change-this-secret" or len(settings.auth_secret) < 32:
        errors.append("AUTH_SECRET must be a random string of at least 32 characters")
    external_transfer = settings.allow_external_ocr or bool(settings.llm_endpoint)
    if external_transfer and not settings.external_data_transfer_acknowledged:
        errors.append("Set EXTERNAL_DATA_TRANSFER_ACKNOWLEDGED=true after approving external OCR/LLM data transfer")
    if errors:
        raise RuntimeError("Security configuration invalid: " + "; ".join(errors))


def _ensure_default_admin_user() -> None:
    if not settings.app_password:
        return
    db = next(get_db())
    try:
        if db.query(User).count():
            return
        user = User(
            username="doctor",
            display_name="默认医生",
            password_hash=hash_password(settings.app_password),
            is_admin=True,
            is_active=True,
        )
        db.add(user)
        db.commit()
    finally:
        db.close()


def _admission_episode_query(db: Session, patient_id: str):
    return (
        db.query(AdmissionEpisode)
        .filter(AdmissionEpisode.patient_id == patient_id, AdmissionEpisode.status != "deleted")
        .order_by(AdmissionEpisode.episode_no.desc(), AdmissionEpisode.admission_date.desc(), AdmissionEpisode.created_at.desc())
    )


def _admission_episode_out(episode: AdmissionEpisode) -> AdmissionEpisodeOut:
    return AdmissionEpisodeOut(
        id=episode.id,
        patient_id=episode.patient_id,
        episode_no=episode.episode_no,
        admission_date=episode.admission_date,
        discharge_date=episode.discharge_date,
        department=episode.department,
        reason=episode.reason,
        diagnosis_snapshot=episode.diagnosis_snapshot,
        status=episode.status or "inpatient",
        created_at=episode.created_at,
    )


def _next_episode_no(db: Session, patient_id: str) -> int:
    latest = db.query(AdmissionEpisode).filter(AdmissionEpisode.patient_id == patient_id).order_by(AdmissionEpisode.episode_no.desc()).first()
    return (latest.episode_no + 1) if latest else 1


def _admission_episode_fields(db: Session, patient_id: str, payload: AdmissionEpisodeIn, existing: AdmissionEpisode | None = None) -> dict:
    episode_no = payload.episode_no or (existing.episode_no if existing else _next_episode_no(db, patient_id))
    if episode_no < 1:
        raise HTTPException(status_code=400, detail="episode_no must be positive")
    duplicate = (
        db.query(AdmissionEpisode)
        .filter(AdmissionEpisode.patient_id == patient_id, AdmissionEpisode.episode_no == episode_no)
        .first()
    )
    if duplicate and (not existing or duplicate.id != existing.id):
        raise HTTPException(status_code=400, detail="episode_no already exists")
    return {
        "episode_no": episode_no,
        "admission_date": payload.admission_date,
        "discharge_date": payload.discharge_date,
        "department": payload.department,
        "reason": payload.reason,
        "diagnosis_snapshot": payload.diagnosis_snapshot,
        "status": payload.status or "inpatient",
    }


def _get_patient_episode(db: Session, patient_id: str, episode_id: int) -> AdmissionEpisode:
    episode = db.query(AdmissionEpisode).filter(AdmissionEpisode.id == episode_id, AdmissionEpisode.patient_id == patient_id, AdmissionEpisode.status != "deleted").first()
    if not episode:
        raise HTTPException(status_code=404, detail="Admission episode not found")
    return episode


def _validate_episode_id(db: Session, patient_id: str, episode_id: int | None) -> int | None:
    if episode_id in {None, 0}:
        return None
    _get_patient_episode(db, patient_id, int(episode_id))
    return int(episode_id)


def _clear_episode_links(db: Session, patient_id: str, episode_id: int) -> None:
    for model in [Document, UploadBatch, ExtractionDraft, Lab, TimelineEvent, Treatment, FeverEvent, Antibiotic, MicrobiologyResult, CalendarTodo]:
        db.query(model).filter(model.patient_id == patient_id, model.admission_episode_id == episode_id).update(
            {"admission_episode_id": None},
            synchronize_session=False,
        )


def _ensure_or_infer_episode_for_payload(db: Session, patient_id: str, payload: dict) -> AdmissionEpisode | None:
    created_or_updated = _ensure_episode_from_timeline(db, patient_id, payload)
    if created_or_updated:
        return created_or_updated
    for date_value in _payload_dates(payload):
        episode = _find_episode_for_date(db, patient_id, date_value)
        if episode:
            return episode
    return None


def _ensure_episode_from_timeline(db: Session, patient_id: str, payload: dict) -> AdmissionEpisode | None:
    events = payload.get("timeline_events") or []
    if not isinstance(events, list):
        return None
    admission_event = None
    discharge_event = None
    for event in events:
        if not isinstance(event, dict):
            continue
        text = f"{event.get('event_type') or ''} {event.get('title') or ''} {event.get('details') or ''}".lower()
        if not admission_event and any(keyword in text for keyword in ["入院", "admission", "住院"]):
            admission_event = event
        if not discharge_event and any(keyword in text for keyword in ["出院", "discharge"]):
            discharge_event = event
    admission_date = _normalize_date_value(admission_event.get("event_date")) if admission_event else None
    discharge_date = _normalize_date_value(discharge_event.get("event_date")) if discharge_event else None
    if not admission_date:
        return None
    episode = (
        db.query(AdmissionEpisode)
        .filter(AdmissionEpisode.patient_id == patient_id, AdmissionEpisode.admission_date == admission_date, AdmissionEpisode.status != "deleted")
        .first()
    )
    if not episode:
        episode = AdmissionEpisode(
            patient_id=patient_id,
            episode_no=_next_episode_no(db, patient_id),
            admission_date=admission_date,
            discharge_date=discharge_date,
            reason=admission_event.get("title") if admission_event else None,
            diagnosis_snapshot=_details_to_text(admission_event.get("details")) if admission_event else None,
            status="discharged" if discharge_date else "inpatient",
        )
        db.add(episode)
        db.flush()
        return episode
    changed = False
    if discharge_date and not episode.discharge_date:
        episode.discharge_date = discharge_date
        episode.status = "discharged"
        changed = True
    if not episode.reason and admission_event:
        episode.reason = admission_event.get("title")
        changed = True
    if changed:
        db.flush()
    return episode


def _find_episode_for_date(db: Session, patient_id: str, date_value: str | None) -> AdmissionEpisode | None:
    date_value = _normalize_date_value(date_value)
    if not date_value:
        return None
    episodes = db.query(AdmissionEpisode).filter(AdmissionEpisode.patient_id == patient_id, AdmissionEpisode.status != "deleted").all()
    open_matches = []
    for episode in episodes:
        admission = _normalize_date_value(episode.admission_date)
        discharge = _normalize_date_value(episode.discharge_date)
        if admission and admission <= date_value and (not discharge or date_value <= discharge):
            open_matches.append(episode)
    if open_matches:
        return sorted(open_matches, key=lambda item: (item.admission_date or "", item.episode_no), reverse=True)[0]
    return None


def _payload_dates(payload: dict) -> list[str]:
    dates: list[str] = []
    for key, field in [
        ("labs", "measured_at"),
        ("timeline_events", "event_date"),
        ("treatments", "start_date"),
        ("fever_events", "occurred_at"),
        ("antibiotics", "start_date"),
        ("microbiology_results", "collected_at"),
    ]:
        items = payload.get(key) or []
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict):
                normalized = _normalize_date_value(item.get(field))
                if normalized:
                    dates.append(normalized)
    return dates


def _normalize_date_value(value) -> str | None:
    if not value:
        return None
    text = str(value).strip().replace("/", "-")
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    return None


def _details_to_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value[:4000]
    return json.dumps(value, ensure_ascii=False)[:4000]


def _current_user(db: Session, credentials: HTTPAuthorizationCredentials | None) -> User | None:
    if not auth_required():
        return None
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = token_payload(credentials.credentials)
    if not payload or int(payload.get("exp", 0)) <= int(datetime.utcnow().timestamp()):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("user_id")
    user = db.get(User, user_id) if user_id else None
    if not user and payload.get("sub"):
        user = db.query(User).filter(User.username == payload["sub"]).first()
    if user and user.is_active:
        return user
    if db.query(User).count():
        raise HTTPException(status_code=401, detail="User is inactive or not found")
    return None


def _require_admin_user(db: Session, credentials: HTTPAuthorizationCredentials | None) -> User:
    user = _current_user(db, credentials)
    if not user or not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin user required")
    return user


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        is_admin=bool(user.is_admin),
        is_active=bool(user.is_active),
    )


def _visible_patient_query(db: Session, user: User | None):
    query = db.query(Patient).filter(Patient.deleted_at.is_(None))
    if user is None or user.is_admin:
        return query
    return query.filter((Patient.owner_user_id == user.id) | (Patient.shared_with_all == True) | (Patient.owner_user_id.is_(None)))  # noqa: E712


def _get_accessible_patient(db: Session, patient_id: str, user: User | None) -> Patient:
    patient = _visible_patient_query(db, user).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


def _require_patient_owner(db: Session, patient_id: str, user: User | None) -> Patient:
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient or patient.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Patient not found")
    if user is None or user.is_admin or patient.owner_user_id is None or patient.owner_user_id == user.id:
        return patient
    raise HTTPException(status_code=403, detail="Only the owner or admin can perform this action")


def _require_deleted_patient_owner(db: Session, patient_id: str, user: User | None) -> Patient:
    patient = db.query(Patient).filter(Patient.patient_id == patient_id, Patient.deleted_at.is_not(None)).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Deleted patient not found")
    if user is None or user.is_admin or patient.owner_user_id is None or patient.owner_user_id == user.id:
        return patient
    raise HTTPException(status_code=403, detail="Only the owner or admin can restore this patient")


def _audit_log(
    db: Session,
    user: User | None,
    patient_id: str | None,
    action: str,
    entity_type: str,
    entity_id=None,
    before=None,
    after=None,
) -> None:
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            patient_id=patient_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            before_data=_json_safe(before),
            after_data=_json_safe(after),
        )
    )


def _json_safe(value):
    if value is None:
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "__table__"):
        return {column.name: _json_safe(getattr(value, column.name)) for column in value.__table__.columns}
    return value


def _patient_fields(payload: PatientCreate) -> dict:
    diagnosis = normalize_diagnosis(payload.diagnosis)
    return {
        "display_label": payload.display_label,
        "sex": payload.sex,
        "birth_date": payload.birth_date,
        "diagnosis": payload.diagnosis,
        "diagnosis_code": diagnosis["code"],
        "diagnosis_detail": payload.diagnosis_detail,
        "disease_status": payload.disease_status,
    }


def _patient_out(patient: Patient, current_user: User | None = None, db: Session | None = None) -> PatientOut:
    owner_username = None
    if patient.owner_user_id and db:
        owner = db.get(User, patient.owner_user_id)
        owner_username = owner.username if owner else None
    return PatientOut(
        patient_id=patient.patient_id,
        owner_username=owner_username,
        is_owner=bool(current_user and (current_user.is_admin or patient.owner_user_id == current_user.id)) or patient.owner_user_id is None,
        shared_with_all=bool(patient.shared_with_all),
        display_label=patient.display_label,
        sex=patient.sex,
        birth_date=patient.birth_date,
        age=_calculate_age(patient.birth_date),
        diagnosis=patient.diagnosis,
        diagnosis_code=patient.diagnosis_code,
        diagnosis_detail=patient.diagnosis_detail,
        disease_status=patient.disease_status,
    )


def _calculate_age(birth_date: str | None) -> int | None:
    if not birth_date:
        return None
    try:
        born = datetime.fromisoformat(str(birth_date)[:10]).date()
    except ValueError:
        return None
    today = datetime.utcnow().date()
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return age if age >= 0 else None


def _csv_bytes(rows: list[dict]) -> bytes:
    if not rows:
        return "empty\r\n".encode("utf-8-sig")

    fieldnames = sorted({key for row in rows for key in row.keys()})
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({key: _csv_value(row.get(key)) for key in fieldnames})
    return output.getvalue().encode("utf-8-sig")


def _csv_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _assessment_context(summary: dict, assessment_date: str) -> dict:
    recent_labs = _latest_labs_by_name(summary.get("labs", []), assessment_date)
    return {
        "case_profile": {
            "age_group": _age_group(summary.get("age")),
            "sex": summary.get("sex"),
            "diagnosis": summary.get("diagnosis"),
            "disease_status": summary.get("disease_status"),
        },
        "assessment_date": assessment_date,
        "latest_labs": recent_labs,
        "recent_fever_events": _recent_by_date(summary.get("fever_events", []), "occurred_at", assessment_date, days=7),
        "active_or_recent_antibiotics": _active_or_recent(summary.get("antibiotics", []), assessment_date, days=14),
        "active_or_recent_treatments": _active_or_recent(summary.get("treatments", []), assessment_date, days=14),
        "recent_microbiology_results": _recent_by_date(summary.get("microbiology_results", []), "collected_at", assessment_date, days=14),
        "recent_timeline_events": _recent_by_date(summary.get("timeline_events", []), "event_date", assessment_date, days=30),
    }


def _summary_for_episode(summary: dict, episode_id: int) -> dict:
    scoped = dict(summary)
    for key in [
        "documents",
        "confirmed_drafts",
        "labs",
        "timeline_events",
        "treatments",
        "fever_events",
        "antibiotics",
        "microbiology_results",
        "calendar_todos",
    ]:
        scoped[key] = [item for item in summary.get(key, []) if item.get("admission_episode_id") == episode_id]
    return scoped


def _age_group(age) -> str | None:
    try:
        value = int(age)
    except (TypeError, ValueError):
        return None
    lower = max(0, (value // 10) * 10)
    return f"{lower}-{lower + 9} years"


def _deidentified_external_context(context: dict, assessment_date: str) -> dict:
    date_keys = {
        "assessment_date",
        "measured_at",
        "occurred_at",
        "start_date",
        "end_date",
        "planned_end_date",
        "actual_end_date",
        "collected_at",
        "event_date",
        "order_time",
    }
    allowed_fields = {
        "latest_labs": {"item_name", "value", "unit", "reference_range", "abnormal_flag", "measured_at"},
        "recent_fever_events": {"occurred_at", "temperature_c"},
        "active_or_recent_antibiotics": {"drug_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date"},
        "active_or_recent_treatments": {"drug_name", "regimen_name", "components", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "category", "support_type"},
        "recent_microbiology_results": {"specimen", "organism", "susceptibility", "collected_at"},
        "recent_timeline_events": {"event_type", "event_date", "title"},
    }
    excluded_keys = {"id", "patient_id", "display_label", "source_document_id", "document_id", "admission_episode_id", "created_at"}

    def clean(value, key=None):
        if key in excluded_keys:
            return None
        if isinstance(value, dict):
            result = {}
            for child_key, child_value in value.items():
                if child_key in excluded_keys:
                    continue
                cleaned = clean(child_value, child_key)
                if cleaned is not None:
                    result[child_key] = cleaned
            return result
        if isinstance(value, list):
            return [clean(item) for item in value]
        if key in date_keys and value:
            return _relative_day(value, assessment_date)
        return value

    selected = {
        "case_profile": context.get("case_profile", {}),
        "assessment_date": context.get("assessment_date"),
    }
    for section, fields in allowed_fields.items():
        selected[section] = [
            {key: item.get(key) for key in fields if item.get(key) is not None}
            for item in context.get(section, [])
            if isinstance(item, dict)
        ]
    return clean(selected)


def _relative_day(value, anchor: str) -> str | None:
    try:
        current = datetime.fromisoformat(str(value).replace("Z", "")[:10]).date()
        base = datetime.fromisoformat(str(anchor)[:10]).date()
    except ValueError:
        return None
    delta = (current - base).days
    return "D0" if delta == 0 else f"D{delta:+d}"


def _rule_based_assessment(context: dict) -> dict:
    labs = {item["item_name"].upper(): item for item in context.get("latest_labs", []) if item.get("item_name")}
    risks = []
    suggestions = []

    def add_risk(level: str, title: str, evidence: list[str], suggestion: str) -> None:
        risks.append({"level": level, "title": title, "evidence": evidence})
        suggestions.append(
            {
                "area": title,
                "priority": level,
                "suggestion": suggestion,
                "evidence": evidence,
                "doctor_action": "仅供核对，需医生结合病情确认；系统不自动生成医嘱。",
            }
        )

    wbc = _lab_value(labs, "WBC")
    anc = _lab_value(labs, "NEUT#") or _lab_value(labs, "ANC")
    plt = _lab_value(labs, "PLT")
    hgb = _lab_value(labs, "HGB")
    crp = _lab_value(labs, "CRP")
    pct = _lab_value(labs, "PCT")

    if anc is not None and anc < 0.5:
        add_risk("high", "中性粒细胞显著降低风险", [f"ANC/NEUT# {anc}"], "可核对升白支持、感染筛查和保护性隔离等适应证。")
    elif wbc is not None and wbc < 1:
        add_risk("high", "白细胞显著降低风险", [f"WBC {wbc}"], "可核对升白支持、感染筛查和保护性隔离等适应证。")
    if plt is not None and plt < 20:
        add_risk("high", "重度血小板减少风险", [f"PLT {plt}"], "可核对出血表现、输注阈值和侵入操作风险。")
    if hgb is not None and hgb < 70:
        add_risk("medium", "贫血需关注", [f"HGB {hgb}"], "可核对症状、输血指征和近期出血/溶血线索。")
    infection_evidence = []
    if crp is not None and crp >= 100:
        infection_evidence.append(f"CRP {crp}")
    if pct is not None and pct >= 0.5:
        infection_evidence.append(f"PCT {pct}")
    if context.get("recent_fever_events"):
        infection_evidence.append(f"近7天发热 {len(context['recent_fever_events'])} 次")
    if infection_evidence:
        add_risk("high", "感染或炎症活动需核对", infection_evidence, "可核对培养结果、感染灶、当前抗感染覆盖和降阶梯/升级依据。")
    if context.get("active_or_recent_antibiotics"):
        suggestions.append(
            {
                "area": "抗感染复盘",
                "priority": "medium",
                "suggestion": "复核抗感染药物起止日期、疗程目标、培养/药敏结果和肝肾功能调整需求。",
                "evidence": [item.get("drug_name", "抗感染药物") for item in context["active_or_recent_antibiotics"][:5]],
                "doctor_action": "仅提示复核，不替代抗感染会诊或医嘱。",
            }
        )

    return {
        "mode": "rule_based_review",
        "assessment_date": context["assessment_date"],
        "safety_note": "AI辅助评估仅用于整理资料和提示需核对方向，不构成诊断或医嘱；所有处理必须由医生确认。",
        "summary": "已根据最近检验、发热、治疗和抗感染记录生成辅助核对清单。",
        "risks": risks,
        "suggestions": suggestions,
        "evidence": context,
        "warnings": [] if risks or suggestions else ["近期结构化数据不足，建议先补充检验、治疗、发热和抗感染记录。"],
    }


def _llm_assessment(context: dict) -> dict:
    prompt = {
        "task": "请基于血液科患者结构化数据做当日辅助评估。必须保持临床安全边界：只输出风险提示、依据、需医生核对项，不输出确定性医嘱。",
        "required_json_fields": ["summary", "risks", "suggestions", "evidence_notes", "warnings", "safety_note"],
        "risk_schema": {"level": "low|medium|high", "title": "string", "evidence": ["string"]},
        "suggestion_schema": {"area": "string", "priority": "low|medium|high", "suggestion": "string", "evidence": ["string"], "doctor_action": "string"},
        "context": context,
    }
    response = httpx.post(
        settings.llm_endpoint,
        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
        json={
            "model": settings.llm_model,
            "messages": [
                {"role": "system", "content": "你是血液科临床资料整理助手。只能输出JSON。不得替代医生决策，不得输出强制医嘱。"},
                {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        },
        timeout=60,
    )
    response.raise_for_status()
    content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
    return _json_from_text(content)


def _json_from_text(content: str) -> dict:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json\n", "", 1)
    return json.loads(cleaned)


def _lab_value(labs: dict, name: str) -> float | None:
    value = labs.get(name, {}).get("value")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _latest_labs_by_name(labs: list[dict], assessment_date: str) -> list[dict]:
    latest = {}
    assessment_time = _date_to_ms(assessment_date)
    for lab in labs:
        name = lab.get("item_name")
        measured_at = lab.get("measured_at")
        measured_time = _date_to_ms(measured_at)
        if not name or measured_time is None:
            continue
        if assessment_time is not None and measured_time > assessment_time:
            continue
        current = latest.get(name)
        if not current or measured_time > _date_to_ms(current.get("measured_at")):
            latest[name] = lab
    return list(latest.values())


def _recent_by_date(items: list[dict], key: str, assessment_date: str, days: int) -> list[dict]:
    end = _date_to_ms(assessment_date)
    if end is None:
        return []
    start = end - days * 24 * 60 * 60 * 1000
    return [item for item in items if (value := _date_to_ms(item.get(key))) is not None and start <= value <= end]


def _active_or_recent(items: list[dict], assessment_date: str, days: int) -> list[dict]:
    end = _date_to_ms(assessment_date)
    if end is None:
        return []
    start_window = end - days * 24 * 60 * 60 * 1000
    result = []
    for item in items:
        start = _date_to_ms(item.get("start_date"))
        stop = _date_to_ms(item.get("actual_end_date")) or _date_to_ms(item.get("end_date")) or _date_to_ms(item.get("planned_end_date")) or end
        if start is None:
            continue
        if stop >= start_window and start <= end:
            result.append(item)
    return result


def _date_to_ms(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(datetime.fromisoformat(str(value)[:10]).timestamp() * 1000)
    except ValueError:
        return None


def _delete_document_files(documents: list[Document]) -> int:
    deleted = 0
    for document in documents:
        if not document.storage_path or document.storage_path.startswith(("manual://", "deleted://")):
            continue
        path = Path(document.storage_path)
        try:
            if path.is_file():
                path.unlink()
                deleted += 1
        except OSError:
            continue
    return deleted


def _delete_lab_original_after_confirm(db: Session, draft: ExtractionDraft) -> None:
    document = draft.document
    if not settings.delete_lab_original_after_confirm or not document or document.document_type != "lab_report":
        return
    if not document.content_type or not document.content_type.startswith("image/"):
        return
    documents = (
        db.query(Document)
        .filter(Document.batch_id == draft.batch_id)
        .all()
        if draft.batch_id
        else [document]
    )
    deleted = _delete_document_files(documents)
    if deleted:
        for item in documents:
            item.storage_path = f"deleted://confirmed-lab/{item.id}"
        db.commit()


def _get_or_create_patient(db: Session, patient_id: str | None, display_label: str | None, current_user: User | None) -> Patient:
    if patient_id:
        return _require_patient_owner(db, patient_id, current_user)
    patient = Patient(display_label=display_label, owner_user_id=current_user.id if current_user else None)
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


def _safe_parse_document(document_type: str, text: str) -> tuple[str, dict]:
    try:
        return parse_document(document_type, text)
    except Exception as exc:
        return (
            "parser_failed_v1",
            {
                "labs": [],
                "timeline_events": [],
                "treatments": [],
                "fever_events": [],
                "antibiotics": [],
                "microbiology_results": [],
                "warnings": [f"Parser failed: {exc}. Review OCR text and enter structured data manually."],
            },
        )


async def _save_original(file: UploadFile) -> tuple[Path, str, str]:
    content_type = (file.content_type or "").split(";")[0].lower()
    allowed_types = settings.allowed_upload_content_type_list
    if content_type not in allowed_types:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {file.content_type or 'unknown'}. Allowed: {', '.join(allowed_types)}")

    suffix = Path(file.filename or "").suffix.lower() or ".jpg"
    filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex}{suffix}"
    target = Path(settings.storage_dir, "originals", filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File too large. Max upload size is {settings.max_upload_mb}MB.")
    file_hash = hashlib.sha256(content).hexdigest()
    target.write_bytes(content)
    return target, content_type, file_hash


def _text_hash(text: str | None) -> str | None:
    normalized = "".join(str(text or "").split()).lower()
    if not normalized:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _annotate_duplicate_document_payload(
    db: Session,
    payload: dict,
    patient_id: str,
    document_type: str,
    file_hash: str | None,
    text_hash: str | None,
    document_id: int,
) -> dict:
    warnings = list(payload.get("warnings") or [])
    if file_hash:
        duplicate_image = (
            db.query(Document)
            .filter(
                Document.patient_id == patient_id,
                Document.document_type == document_type,
                Document.file_hash == file_hash,
                Document.id != document_id,
            )
            .first()
        )
        if duplicate_image:
            warnings.append(f"疑似重复图片：患者已有同类型资料 #{duplicate_image.id} 使用相同图片，确认前请核对。")
    if text_hash:
        duplicate_text = (
            db.query(OCRResult)
            .join(Document, OCRResult.document_id == Document.id)
            .filter(
                Document.patient_id == patient_id,
                Document.document_type == document_type,
                OCRResult.text_hash == text_hash,
                OCRResult.document_id != document_id,
            )
            .first()
        )
        if duplicate_text:
            warnings.append(f"疑似重复 OCR 文本：患者已有同类型资料 #{duplicate_text.document_id} 的识别文本高度一致。")
    if warnings:
        payload = {**payload, "warnings": _dedupe_warning_list(warnings)}
    return payload


def _annotate_batch_duplicate_payload(
    db: Session,
    payload: dict,
    patient_id: str,
    document_type: str,
    documents: list[Document],
    ocr_results: list[OCRResult],
) -> dict:
    current = payload
    by_document_id = {ocr.document_id: ocr for ocr in ocr_results}
    for document in documents:
        ocr = by_document_id.get(document.id)
        current = _annotate_duplicate_document_payload(
            db,
            current,
            patient_id,
            document_type,
            document.file_hash,
            ocr.text_hash if ocr else None,
            document.id,
        )
    return current


def _combined_ocr_status(ocr_results: list[OCRResult]) -> str:
    statuses = {item.status for item in ocr_results}
    if not statuses:
        return "empty"
    if statuses == {"completed"}:
        return "completed"
    if "completed" in statuses:
        return "partial"
    return ",".join(sorted(statuses))


def _dedupe_warning_list(warnings: list[str]) -> list[str]:
    seen = set()
    result = []
    for warning in warnings:
        if not warning or warning in seen:
            continue
        seen.add(warning)
        result.append(warning)
    return result


def _draft_out(draft: ExtractionDraft) -> DraftOut:
    ocr_result = draft.document.ocr_result if draft.document else None
    return DraftOut(
        id=draft.id,
        patient_id=draft.patient_id,
        admission_episode_id=draft.admission_episode_id,
        document_id=draft.document_id,
        batch_id=draft.batch_id,
        document_type=draft.document_type,
        parser_name=draft.parser_name,
        payload=draft.payload,
        status=draft.status,
        document=_to_dict(draft.document, ["id", "admission_episode_id", "document_type", "original_filename", "file_hash", "content_type", "status", "created_at"])
        if draft.document
        else None,
        ocr_result=_to_dict(ocr_result, ["id", "engine", "raw_text", "text_hash", "status", "error_message", "created_at"]) if ocr_result else None,
        ocr_job=_to_dict(draft.ocr_job, ["id", "status", "attempts", "max_attempts", "error_message", "queued_at", "started_at", "finished_at"]) if draft.ocr_job else None,
    )


def _write_confirmed_payload(db: Session, draft: ExtractionDraft, payload: dict) -> None:
    if draft.document_type in {"admission_note", "progress_note", "discharge_summary"}:
        payload = _timeline_only_confirm_payload(payload)
    episode_id = draft.admission_episode_id

    for lab in _unique_payload_items(payload.get("labs", []), ["item_name", "value", "unit", "measured_at"]):
        data = _pick(lab, ["item_name", "value", "unit", "reference_range", "abnormal_flag", "measured_at"])
        if not data.get("item_name"):
            continue
        term = normalize_lab(data["item_name"])
        data["item_name"] = term["name"]
        data["standard_code"] = term["code"]
        data["standard_name"] = term["display_name"]
        data["unit"] = data.get("unit") or term["default_unit"]
        data["abnormal_flag"] = data.get("abnormal_flag") or _lab_abnormal_flag(data.get("item_name"), data.get("value"))
        if not _exists(db, Lab, draft.patient_id, ["item_name", "value", "unit", "measured_at"], data, episode_id):
            db.add(Lab(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))

    for event in _unique_payload_items(payload.get("timeline_events", []), ["event_type", "event_date", "title"]):
        data = _pick(event, ["event_type", "event_date", "title", "details"])
        data["event_type"] = data.get("event_type") or draft.document_type or "event"
        data["title"] = data.get("title") or data["event_type"]
        if not _exists(db, TimelineEvent, draft.patient_id, ["event_type", "event_date", "title"], data, episode_id):
            db.add(TimelineEvent(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))

    for treatment in _unique_payload_items(payload.get("treatments", []), ["drug_name", "regimen_name", "dose", "frequency", "start_date", "category", "order_status"]):
        data = _pick(
            treatment,
            [
                "drug_name",
                "regimen_name",
                "components",
                "dose",
                "route",
                "frequency",
                "start_date",
                "end_date",
                "planned_end_date",
                "actual_end_date",
                "stop_reason",
                "order_time",
                "order_type",
                "order_status",
                "category",
                "support_type",
                "note",
            ],
        )
        if _is_antibiotic_treatment(data):
            antibiotic_data = _antibiotic_data_from_treatment(treatment)
            if not _exists(db, Antibiotic, draft.patient_id, ["drug_name", "dose", "route", "frequency", "start_date", "indication"], antibiotic_data, episode_id):
                db.add(Antibiotic(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **antibiotic_data))
            continue
        if data.get("end_date") and not data.get("actual_end_date"):
            data["actual_end_date"] = data["end_date"]
        if data.get("regimen_name") and not data.get("drug_name"):
            data["drug_name"] = data["regimen_name"]
        if not data.get("drug_name"):
            continue
        term = normalize_drug(data["drug_name"])
        data["drug_name"] = term["name"]
        data["standard_code"] = term["code"]
        data["standard_name"] = term["name"] if term["code"] else None
        data["category"] = data.get("category") or term["category"]
        data["support_type"] = data.get("support_type") or term["support_type"]
        if not _exists(db, Treatment, draft.patient_id, ["drug_name", "regimen_name", "start_date", "category"], data, episode_id):
            db.add(Treatment(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))

    for fever in _unique_payload_items(payload.get("fever_events", []), ["occurred_at", "temperature_c"]):
        data = _pick(fever, ["occurred_at", "temperature_c", "context"])
        if not _exists(db, FeverEvent, draft.patient_id, ["occurred_at", "temperature_c"], data, episode_id):
            db.add(FeverEvent(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))

    for antibiotic in _unique_payload_items(payload.get("antibiotics", []), ["drug_name", "dose", "route", "frequency", "start_date", "indication", "order_status"]):
        data = _pick(antibiotic, ["drug_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "stop_reason", "order_time", "order_type", "order_status", "indication"])
        if not data.get("drug_name"):
            continue
        term = normalize_drug(data["drug_name"])
        data["drug_name"] = term["name"]
        data["standard_code"] = term["code"]
        data["standard_name"] = term["name"] if term["code"] else None
        if data.get("end_date") and not data.get("actual_end_date"):
            data["actual_end_date"] = data["end_date"]
        if not _exists(db, Antibiotic, draft.patient_id, ["drug_name", "dose", "route", "frequency", "start_date", "indication"], data, episode_id):
            db.add(Antibiotic(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))

    for micro in _unique_payload_items(payload.get("microbiology_results", []), ["specimen", "organism", "collected_at"]):
        data = _pick(micro, ["specimen", "organism", "susceptibility", "collected_at"])
        if not any(data.get(key) for key in ["specimen", "organism", "susceptibility"]):
            continue
        if not _exists(db, MicrobiologyResult, draft.patient_id, ["specimen", "organism", "collected_at"], data, episode_id):
            db.add(MicrobiologyResult(patient_id=draft.patient_id, admission_episode_id=episode_id, source_document_id=draft.document_id, **data))


def _timeline_only_confirm_payload(payload: dict) -> dict:
    return {
        "timeline_events": payload.get("timeline_events", []),
        "warnings": payload.get("warnings", []),
        "labs": [],
        "treatments": [],
        "fever_events": [],
        "antibiotics": [],
        "microbiology_results": [],
    }


def _unique_payload_items(items: list[dict] | None, keys: list[str]) -> list[dict]:
    seen = set()
    result = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        fingerprint = tuple(_normalize_fingerprint_value(item.get(key)) for key in keys)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        result.append(item)
    return result


def _normalize_fingerprint_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return " ".join(str(value).strip().lower().split())


def _is_antibiotic_treatment(data: dict) -> bool:
    category = str(data.get("category") or "").lower()
    return category in {"antibiotic", "antiinfective", "anti-infective", "anti_infective", "抗感染药物"}


def _antibiotic_data_from_treatment(treatment: dict) -> dict:
    data = _pick(treatment, ["drug_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "stop_reason", "order_time", "order_type", "order_status", "indication"])
    term = normalize_drug(data.get("drug_name"))
    data["drug_name"] = term["name"]
    data["standard_code"] = term["code"]
    data["standard_name"] = term["name"] if term["code"] else None
    if data.get("end_date") and not data.get("actual_end_date"):
        data["actual_end_date"] = data["end_date"]
    return data


def _pick(data: dict, keys: list[str]) -> dict:
    return {key: data.get(key) for key in keys if key in data}


def _record_model_map() -> dict:
    return {
        "labs": Lab,
        "timeline_events": TimelineEvent,
        "treatments": Treatment,
        "fever_events": FeverEvent,
        "antibiotics": Antibiotic,
        "microbiology_results": MicrobiologyResult,
        "calendar_todos": CalendarTodo,
    }


def _store_deleted_record(db: Session, user: User | None, patient_id: str, record_type: str, record_id: int, snapshot: dict) -> DeletedRecord:
    row = DeletedRecord(
        patient_id=patient_id,
        deleted_by_user_id=user.id if user else None,
        record_type=record_type,
        original_record_id=record_id,
        snapshot=_json_safe(snapshot),
    )
    db.add(row)
    db.flush()
    return row


def _deleted_record_out(row: DeletedRecord) -> dict:
    snapshot = row.snapshot or {}
    preview_keys = {
        "item_name",
        "title",
        "drug_name",
        "organism",
        "original_filename",
        "episode_no",
        "measured_at",
        "event_date",
        "start_date",
        "occurred_at",
        "collected_at",
        "due_date",
    }
    return {
        "id": row.id,
        "record_type": row.record_type,
        "original_record_id": row.original_record_id,
        "snapshot": {key: snapshot.get(key) for key in preview_keys if snapshot.get(key) is not None},
        "deleted_at": row.deleted_at.isoformat() if row.deleted_at else None,
    }


def _restore_deleted_record(db: Session, deleted: DeletedRecord) -> int:
    snapshot = dict(deleted.snapshot or {})
    if deleted.record_type == "documents":
        document = db.query(Document).filter(Document.id == deleted.original_record_id, Document.patient_id == deleted.patient_id).first()
        if not document:
            raise HTTPException(status_code=409, detail="Document metadata no longer exists and cannot be restored")
        document.status = snapshot.get("status") or "confirmed"
        db.flush()
        return document.id
    if deleted.record_type == "admission_episodes":
        episode = db.query(AdmissionEpisode).filter(AdmissionEpisode.id == deleted.original_record_id, AdmissionEpisode.patient_id == deleted.patient_id).first()
        if not episode:
            raise HTTPException(status_code=409, detail="Admission episode no longer exists and cannot be restored")
        episode.status = snapshot.get("status") or "inpatient"
        db.flush()
        return episode.id
    model = _record_model_map().get(deleted.record_type)
    if not model:
        raise HTTPException(status_code=400, detail="Unsupported deleted record type")
    allowed_columns = {column.name for column in model.__table__.columns} - {"id", "created_at"}
    data = {key: value for key, value in snapshot.items() if key in allowed_columns}
    data["patient_id"] = deleted.patient_id
    if "admission_episode_id" in data and data["admission_episode_id"] is not None:
        _validate_episode_id(db, deleted.patient_id, data["admission_episode_id"])
    record = model(**data)
    db.add(record)
    db.flush()
    return record.id


def _record_update_fields() -> dict[str, list[str]]:
    return {
        "documents": ["admission_episode_id", "document_type", "original_filename", "status"],
        "labs": ["admission_episode_id", "item_name", "standard_code", "standard_name", "value", "unit", "reference_range", "abnormal_flag", "measured_at"],
        "timeline_events": ["admission_episode_id", "event_type", "event_date", "title", "details"],
        "treatments": [
            "admission_episode_id",
            "drug_name",
            "standard_code",
            "standard_name",
            "regimen_name",
            "components",
            "dose",
            "route",
            "frequency",
            "start_date",
            "end_date",
            "planned_end_date",
            "actual_end_date",
            "stop_reason",
            "order_time",
            "order_type",
            "order_status",
            "category",
            "support_type",
            "note",
        ],
        "fever_events": ["admission_episode_id", "occurred_at", "temperature_c", "context"],
        "antibiotics": ["admission_episode_id", "drug_name", "standard_code", "standard_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "stop_reason", "order_time", "order_type", "order_status", "indication"],
        "microbiology_results": ["admission_episode_id", "specimen", "organism", "susceptibility", "collected_at"],
        "calendar_todos": ["admission_episode_id", "due_date", "title", "details", "status"],
    }


def _exists(db: Session, model, patient_id: str, keys: list[str], data: dict, admission_episode_id: int | None = None) -> bool:
    query = db.query(model).filter(model.patient_id == patient_id)
    if hasattr(model, "admission_episode_id"):
        query = query.filter(model.admission_episode_id == admission_episode_id)
    for key in keys:
        if key in data:
            query = query.filter(getattr(model, key) == data.get(key))
    return db.query(query.exists()).scalar()


def _lab_abnormal_flag(item_name: str | None, value) -> str | None:
    if item_name is None or value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None

    plausible_ranges = {
        "WBC": (0, 300),
        "HGB": (0, 250),
        "PLT": (0, 2000),
        "NEUT#": (0, 300),
        "ANC": (0, 300),
        "NEUT%": (0, 100),
        "CRP": (0, 500),
        "PCT": (0, 200),
        "ALT": (0, 5000),
        "AST": (0, 5000),
        "TBIL": (0, 1000),
        "CREA": (0, 3000),
    }
    low, high = plausible_ranges.get(item_name.upper(), (None, None))
    if low is not None and (numeric < low or numeric > high):
        return "suspicious"
    return None


def _to_dict(item, keys: list[str]) -> dict:
    data = {}
    for key in keys:
        value = getattr(item, key)
        if isinstance(value, datetime):
            value = value.isoformat()
        data[key] = value
    return data
