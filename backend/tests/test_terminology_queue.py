import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Document, ExtractionDraft, OCRJob, OCRResult, Patient
from app.services.parsers import normalize_payload_terminology
from app.services.terminology import normalize_diagnosis, normalize_drug, normalize_lab


class TerminologyQueueTests(unittest.TestCase):
    def test_lab_alias_maps_to_standard_code(self):
        self.assertEqual(normalize_lab("中性粒细胞计数")["code"], "NEUT#")
        self.assertEqual(normalize_lab("血红蛋白")["code"], "HGB")

    def test_drug_trade_name_maps_without_losing_category(self):
        result = normalize_drug("瑞白")
        self.assertEqual(result["code"], "FILGRASTIM")
        self.assertEqual(result["name"], "非格司亭")
        self.assertEqual(result["support_type"], "升白细胞")

    def test_diagnosis_uses_internal_code(self):
        self.assertEqual(normalize_diagnosis("Ph+ B-ALL")["code"], "HEM-BALL")

    def test_payload_normalization_preserves_custom_lab(self):
        payload = {"labs": [{"item_name": "Ferritin", "value": 1000}]}
        normalized = normalize_payload_terminology(payload)
        self.assertEqual(normalized["labs"][0]["item_name"], "Ferritin")
        self.assertIsNone(normalized["labs"][0]["standard_code"])

    def test_ocr_job_is_persisted_with_processing_draft(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            patient = Patient(patient_id="PT-QUEUE")
            db.add(patient)
            db.flush()
            document = Document(
                patient_id=patient.patient_id,
                document_type="lab_report",
                original_filename="lab.jpg",
                storage_path="storage/lab.jpg",
                status="ocr_queued",
            )
            db.add(document)
            db.flush()
            ocr = OCRResult(document_id=document.id, status="queued")
            draft = ExtractionDraft(
                document_id=document.id,
                patient_id=patient.patient_id,
                document_type="lab_report",
                parser_name="ocr_queue_v1",
                payload={},
                status="processing",
            )
            db.add_all([ocr, draft])
            db.flush()
            job = OCRJob(patient_id=patient.patient_id, document_id=document.id, draft_id=draft.id)
            db.add(job)
            db.commit()
            self.assertEqual(db.get(OCRJob, job.id).status, "queued")
            self.assertEqual(db.get(ExtractionDraft, draft.id).status, "processing")
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
