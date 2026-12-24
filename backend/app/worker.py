import signal
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, engine, init_db
from app.models import Document, ExtractionDraft, OCRJob, OCRResult, Patient, UploadBatch, utcnow
from app.services.ocr import create_ocr_service
from app.services.parsers import parse_document


settings = get_settings()
ocr_service = create_ocr_service()
running = True


def _stop(*_args) -> None:
    global running
    running = False


def _claim_job(db: Session) -> OCRJob | None:
    query = db.query(OCRJob).filter(OCRJob.status == "queued").order_by(OCRJob.queued_at, OCRJob.id)
    if engine.dialect.name == "postgresql":
        query = query.with_for_update(skip_locked=True)
    job = query.first()
    if not job:
        return None
    job.status = "processing"
    job.attempts += 1
    job.started_at = utcnow()
    job.error_message = None
    db.commit()
    db.refresh(job)
    return job


def _recover_stale_jobs(db: Session) -> int:
    cutoff = utcnow() - timedelta(minutes=max(settings.ocr_job_stale_minutes, 1))
    stale = db.query(OCRJob).filter(OCRJob.status == "processing", OCRJob.started_at < cutoff).all()
    for job in stale:
        job.status = "queued" if job.attempts < job.max_attempts else "failed"
        job.error_message = "Recovered after worker interruption"
        job.started_at = None
    db.commit()
    return len(stale)


def _ocr_document(db: Session, document: Document) -> tuple[str, str]:
    result = ocr_service.recognize(Path(document.storage_path))
    ocr_result = db.query(OCRResult).filter(OCRResult.document_id == document.id).first()
    if not ocr_result:
        ocr_result = OCRResult(document_id=document.id)
        db.add(ocr_result)
    ocr_result.engine = result.get("engine", settings.ocr_provider)
    ocr_result.raw_text = result.text
    ocr_result.text_hash = _text_hash(result.text)
    ocr_result.raw_blocks = result.get("blocks", [])
    ocr_result.status = result.get("status", "completed")
    ocr_result.error_message = result.get("error")
    document.status = "draft_pending" if ocr_result.status == "completed" else "ocr_failed"
    return result.text, ocr_result.status


def _text_hash(value: str) -> str | None:
    import hashlib

    normalized = "".join(str(value or "").split()).lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else None


def _process_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.get(OCRJob, job_id)
        if not job or job.status != "processing":
            return
        draft = db.get(ExtractionDraft, job.draft_id)
        if not draft:
            raise RuntimeError("Extraction draft no longer exists")
        patient = db.query(Patient).filter(Patient.patient_id == job.patient_id).first()
        if not patient or patient.deleted_at is not None:
            job.status = "cancelled"
            job.error_message = "Patient is deleted or unavailable"
            job.finished_at = utcnow()
            draft.status = "rejected"
            draft.payload = {"warnings": ["患者已进入回收站，OCR 任务已取消。"]}
            db.commit()
            return

        if job.batch_id:
            documents = db.query(Document).filter(Document.batch_id == job.batch_id).order_by(Document.id).all()
        else:
            document = db.get(Document, job.document_id)
            documents = [document] if document else []
        if not documents:
            raise RuntimeError("OCR job has no source documents")
        if any(document.status == "deleted" for document in documents):
            job.status = "cancelled"
            job.error_message = "Source document is in recycle bin"
            job.finished_at = utcnow()
            draft.status = "rejected"
            draft.payload = {"warnings": ["源资料已进入回收站，OCR 任务已取消。"]}
            db.commit()
            return

        text_parts = []
        statuses = []
        for index, document in enumerate(documents, start=1):
            text, status = _ocr_document(db, document)
            statuses.append(status)
            text_parts.append(f"【第{index}张：{document.original_filename}】\n{text}" if len(documents) > 1 else text)
            db.commit()

        combined_text = "\n\n".join(text_parts)
        parser_name, payload = parse_document(draft.document_type, combined_text)
        # Keep duplicate warnings identical to synchronous/manual review paths.
        from app.main import _annotate_batch_duplicate_payload, _annotate_duplicate_document_payload

        if job.batch_id:
            ocr_results = db.query(OCRResult).filter(OCRResult.document_id.in_([item.id for item in documents])).all()
            payload = _annotate_batch_duplicate_payload(db, payload, job.patient_id, draft.document_type, documents, ocr_results)
            payload["batch_info"] = {
                "batch_id": job.batch_id,
                "image_count": len(documents),
                "document_ids": [item.id for item in documents],
                "filenames": [item.original_filename for item in documents],
            }
            parser_name = f"batch_{parser_name}"
        else:
            ocr_result = db.query(OCRResult).filter(OCRResult.document_id == documents[0].id).first()
            payload = _annotate_duplicate_document_payload(
                db,
                payload,
                job.patient_id,
                draft.document_type,
                documents[0].file_hash,
                ocr_result.text_hash if ocr_result else None,
                documents[0].id,
            )

        failed = [status for status in statuses if status != "completed"]
        if failed:
            payload.setdefault("warnings", []).append("部分或全部图片 OCR 未完成，请检查 OCR 配置或在草稿中手动补录。")
        draft.parser_name = parser_name
        draft.payload = payload
        draft.status = "pending"
        job.status = "completed" if not failed else "failed"
        job.error_message = None if not failed else f"OCR statuses: {', '.join(statuses)}"
        job.finished_at = utcnow()
        if job.batch_id:
            batch = db.get(UploadBatch, job.batch_id)
            if batch:
                batch.status = "draft_pending" if not failed else "ocr_failed"
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.get(OCRJob, job_id)
        if job:
            job.error_message = str(exc)[:4000]
            job.finished_at = utcnow()
            if job.attempts < job.max_attempts:
                job.status = "queued"
                job.started_at = None
            else:
                job.status = "failed"
                draft = db.get(ExtractionDraft, job.draft_id)
                if draft:
                    draft.status = "pending"
                    draft.parser_name = "ocr_worker_failed_v1"
                    draft.payload = {"warnings": [f"OCR 后台任务失败：{str(exc)[:500]}。可重试或手动补录。"]}
            db.commit()
    finally:
        db.close()


def main() -> None:
    if not settings.ocr_queue_enabled:
        raise RuntimeError("OCR_QUEUE_ENABLED=false; refusing to start OCR worker")
    init_db()
    with SessionLocal() as db:
        _recover_stale_jobs(db)
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    while running:
        db = SessionLocal()
        try:
            job = _claim_job(db)
        finally:
            db.close()
        if job:
            _process_job(job.id)
        else:
            time.sleep(max(settings.ocr_worker_poll_seconds, 0.2))


if __name__ == "__main__":
    main()
