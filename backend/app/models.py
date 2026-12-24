from datetime import datetime
from datetime import timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=lambda: f"PT-{uuid4().hex[:10].upper()}")
    owner_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    shared_with_all: Mapped[bool] = mapped_column(Integer, default=False, index=True)
    display_label: Mapped[str] = mapped_column(String(120), nullable=True)
    sex: Mapped[str] = mapped_column(String(20), nullable=True)
    birth_date: Mapped[str] = mapped_column(String(40), nullable=True)
    diagnosis: Mapped[str] = mapped_column(String(255), nullable=True)
    diagnosis_code: Mapped[str] = mapped_column(String(80), nullable=True, index=True)
    diagnosis_detail: Mapped[str] = mapped_column(Text, nullable=True)
    disease_status: Mapped[str] = mapped_column(String(120), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True, index=True)
    deleted_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    documents: Mapped[list["Document"]] = relationship(back_populates="patient")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Integer, default=False, index=True)
    is_active: Mapped[bool] = mapped_column(Integer, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), ForeignKey("patients.patient_id"), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    batch_id: Mapped[int] = mapped_column(Integer, ForeignKey("upload_batches.id"), nullable=True, index=True)
    document_type: Mapped[str] = mapped_column(String(40), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(500))
    file_hash: Mapped[str] = mapped_column(String(64), nullable=True, index=True)
    content_type: Mapped[str] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="draft_pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    patient: Mapped[Patient] = relationship(back_populates="documents")
    ocr_result: Mapped["OCRResult"] = relationship(back_populates="document", uselist=False)
    drafts: Mapped[list["ExtractionDraft"]] = relationship(back_populates="document")


class UploadBatch(Base):
    __tablename__ = "upload_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), ForeignKey("patients.patient_id"), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    document_type: Mapped[str] = mapped_column(String(40), index=True)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(40), default="draft_pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OCRJob(Base):
    __tablename__ = "ocr_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), ForeignKey("patients.patient_id"), index=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True, unique=True, index=True)
    batch_id: Mapped[int] = mapped_column(Integer, ForeignKey("upload_batches.id"), nullable=True, unique=True, index=True)
    draft_id: Mapped[int] = mapped_column(Integer, ForeignKey("extraction_drafts.id"), index=True)
    status: Mapped[str] = mapped_column(String(40), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    queued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    draft: Mapped["ExtractionDraft"] = relationship(back_populates="ocr_job")


class OCRResult(Base):
    __tablename__ = "ocr_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), index=True)
    engine: Mapped[str] = mapped_column(String(80), default="paddleocr")
    raw_text: Mapped[str] = mapped_column(Text, default="")
    text_hash: Mapped[str] = mapped_column(String(64), nullable=True, index=True)
    raw_blocks: Mapped[Any] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="completed")
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    document: Mapped[Document] = relationship(back_populates="ocr_result")


class ExtractionDraft(Base):
    __tablename__ = "extraction_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), index=True)
    batch_id: Mapped[int] = mapped_column(Integer, ForeignKey("upload_batches.id"), nullable=True, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    document_type: Mapped[str] = mapped_column(String(40), index=True)
    parser_name: Mapped[str] = mapped_column(String(120))
    payload: Mapped[Any] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    reviewer_note: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    document: Mapped[Document] = relationship(back_populates="drafts")
    ocr_job: Mapped["OCRJob"] = relationship(back_populates="draft", uselist=False)


class Lab(Base):
    __tablename__ = "labs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    item_name: Mapped[str] = mapped_column(String(120), index=True)
    standard_code: Mapped[str] = mapped_column(String(80), nullable=True, index=True)
    standard_name: Mapped[str] = mapped_column(String(160), nullable=True)
    value: Mapped[float] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(60), nullable=True)
    reference_range: Mapped[str] = mapped_column(String(120), nullable=True)
    abnormal_flag: Mapped[str] = mapped_column(String(40), nullable=True)
    measured_at: Mapped[str] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    event_date: Mapped[str] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    details: Mapped[Any] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Treatment(Base):
    __tablename__ = "treatments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    drug_name: Mapped[str] = mapped_column(String(160), index=True)
    standard_code: Mapped[str] = mapped_column(String(80), nullable=True, index=True)
    standard_name: Mapped[str] = mapped_column(String(160), nullable=True)
    regimen_name: Mapped[str] = mapped_column(String(160), nullable=True)
    components: Mapped[Any] = mapped_column(JSON, nullable=True)
    dose: Mapped[str] = mapped_column(String(120), nullable=True)
    route: Mapped[str] = mapped_column(String(80), nullable=True)
    frequency: Mapped[str] = mapped_column(String(80), nullable=True)
    start_date: Mapped[str] = mapped_column(String(40), nullable=True)
    end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    planned_end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    actual_end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    stop_reason: Mapped[str] = mapped_column(String(255), nullable=True)
    order_time: Mapped[str] = mapped_column(String(40), nullable=True)
    order_type: Mapped[str] = mapped_column(String(40), nullable=True)
    order_status: Mapped[str] = mapped_column(String(40), nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=True)
    support_type: Mapped[str] = mapped_column(String(80), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class FeverEvent(Base):
    __tablename__ = "fever_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    occurred_at: Mapped[str] = mapped_column(String(40), nullable=True)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=True)
    context: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Antibiotic(Base):
    __tablename__ = "antibiotics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    drug_name: Mapped[str] = mapped_column(String(160), index=True)
    standard_code: Mapped[str] = mapped_column(String(80), nullable=True, index=True)
    standard_name: Mapped[str] = mapped_column(String(160), nullable=True)
    dose: Mapped[str] = mapped_column(String(120), nullable=True)
    route: Mapped[str] = mapped_column(String(80), nullable=True)
    frequency: Mapped[str] = mapped_column(String(80), nullable=True)
    start_date: Mapped[str] = mapped_column(String(40), nullable=True)
    end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    planned_end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    actual_end_date: Mapped[str] = mapped_column(String(40), nullable=True)
    stop_reason: Mapped[str] = mapped_column(String(255), nullable=True)
    order_time: Mapped[str] = mapped_column(String(40), nullable=True)
    order_type: Mapped[str] = mapped_column(String(40), nullable=True)
    order_status: Mapped[str] = mapped_column(String(40), nullable=True)
    indication: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MicrobiologyResult(Base):
    __tablename__ = "microbiology_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    source_document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=True)
    specimen: Mapped[str] = mapped_column(String(120), nullable=True)
    organism: Mapped[str] = mapped_column(String(160), nullable=True)
    susceptibility: Mapped[Any] = mapped_column(JSON, nullable=True)
    collected_at: Mapped[str] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CalendarTodo(Base):
    __tablename__ = "calendar_todos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    admission_episode_id: Mapped[int] = mapped_column(Integer, ForeignKey("admission_episodes.id"), nullable=True, index=True)
    due_date: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(255))
    details: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ReminderAction(Base):
    __tablename__ = "reminder_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    reminder_key: Mapped[str] = mapped_column(String(255), index=True)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    note: Mapped[str] = mapped_column(Text, nullable=True)
    handled_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AdmissionEpisode(Base):
    __tablename__ = "admission_episodes"
    __table_args__ = (UniqueConstraint("patient_id", "episode_no", name="uq_admission_episode_patient_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), ForeignKey("patients.patient_id"), index=True)
    episode_no: Mapped[int] = mapped_column(Integer, index=True)
    admission_date: Mapped[str] = mapped_column(String(40), nullable=True, index=True)
    discharge_date: Mapped[str] = mapped_column(String(40), nullable=True, index=True)
    department: Mapped[str] = mapped_column(String(120), nullable=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=True)
    diagnosis_snapshot: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="inpatient", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(80), index=True)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=True, index=True)
    before_data: Mapped[Any] = mapped_column(JSON, nullable=True)
    after_data: Mapped[Any] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class DeletedRecord(Base):
    __tablename__ = "deleted_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    deleted_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    record_type: Mapped[str] = mapped_column(String(80), index=True)
    original_record_id: Mapped[int] = mapped_column(Integer, nullable=True)
    snapshot: Mapped[Any] = mapped_column(JSON)
    deleted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    restored_at: Mapped[datetime] = mapped_column(DateTime, nullable=True, index=True)
    restored_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

