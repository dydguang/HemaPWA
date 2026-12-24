import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.main import (
    _deidentified_external_context,
    _require_patient_owner,
    _restore_deleted_record,
    _store_deleted_record,
    _summary_for_episode,
    _validate_security_settings,
    _visible_patient_query,
    settings,
)
from app.models import Lab, Patient, User


class SecurityPrivacyTests(unittest.TestCase):
    def test_production_security_rejects_missing_secrets(self):
        with (
            patch.object(settings, "app_env", "production"),
            patch.object(settings, "app_password", "short"),
            patch.object(settings, "auth_secret", "change-this-secret"),
            patch.object(settings, "allow_external_ocr", False),
            patch.object(settings, "llm_endpoint", None),
            patch.object(settings, "external_data_transfer_acknowledged", False),
        ):
            with self.assertRaises(RuntimeError):
                _validate_security_settings()

    def test_external_ai_context_removes_identifiers_and_relativizes_dates(self):
        context = {
            "patient_id": "PT-SECRET",
            "display_label": "C24",
            "assessment_date": "2026-07-10",
            "latest_labs": [
                {
                    "id": 9,
                    "patient_id": "PT-SECRET",
                    "source_document_id": 3,
                    "item_name": "WBC",
                    "value": 1.2,
                    "measured_at": "2026-07-09",
                }
            ],
        }
        cleaned = _deidentified_external_context(context, "2026-07-10")
        serialized = str(cleaned)
        self.assertNotIn("PT-SECRET", serialized)
        self.assertNotIn("C24", serialized)
        self.assertNotIn("source_document_id", serialized)
        self.assertEqual(cleaned["latest_labs"][0]["measured_at"], "D-1")

    def test_summary_is_scoped_to_admission_episode(self):
        summary = {
            "labs": [{"id": 1, "admission_episode_id": 10}, {"id": 2, "admission_episode_id": 11}],
            "treatments": [{"id": 3, "admission_episode_id": 10}],
        }
        scoped = _summary_for_episode(summary, 10)
        self.assertEqual([item["id"] for item in scoped["labs"]], [1])
        self.assertEqual([item["id"] for item in scoped["treatments"]], [3])

    def test_shared_patient_is_read_only_for_non_owner(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            owner = User(username="owner", password_hash="x", is_active=True)
            viewer = User(username="viewer", password_hash="x", is_active=True)
            db.add_all([owner, viewer])
            db.flush()
            patient = Patient(patient_id="PT-READONLY", owner_user_id=owner.id, shared_with_all=True)
            db.add(patient)
            db.commit()
            with self.assertRaises(HTTPException) as exc:
                _require_patient_owner(db, patient.patient_id, viewer)
            self.assertEqual(exc.exception.status_code, 403)
        engine.dispose()

    def test_soft_deleted_patient_is_hidden_from_normal_query(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            user = User(username="doctor2", password_hash="x", is_active=True)
            db.add(user)
            db.flush()
            db.add(Patient(patient_id="PT-DELETED", owner_user_id=user.id, deleted_at=datetime.now(timezone.utc).replace(tzinfo=None)))
            db.commit()
            self.assertEqual(_visible_patient_query(db, user).count(), 0)
        engine.dispose()

    def test_deleted_lab_can_be_restored_from_snapshot(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            patient = Patient(patient_id="PT-RECYCLE")
            db.add(patient)
            db.flush()
            lab = Lab(patient_id=patient.patient_id, item_name="WBC", value=1.2, measured_at="2026-07-10")
            db.add(lab)
            db.flush()
            snapshot = {column.name: getattr(lab, column.name) for column in lab.__table__.columns}
            deleted = _store_deleted_record(db, None, patient.patient_id, "labs", lab.id, snapshot)
            db.delete(lab)
            db.flush()
            restored_id = _restore_deleted_record(db, deleted)
            db.commit()
            restored = db.get(Lab, restored_id)
            self.assertEqual(restored.item_name, "WBC")
            self.assertEqual(restored.value, 1.2)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
