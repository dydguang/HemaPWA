import secrets
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from app import database
from app.main import app, settings
from demo import seed


class ReviewTest(unittest.TestCase):
    def test_pending_confirm_and_duplicate(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                               poolclass=StaticPool)
        password = secrets.token_hex(16)
        with patch.object(database, "engine", engine), \
             patch.object(database, "SessionLocal", database.sessionmaker(bind=engine)), \
             patch.object(settings, "app_password", password), \
             patch.object(settings, "auth_secret", secrets.token_hex(32)), TestClient(app) as client:
            self.assertEqual(client.get("/api/patients").status_code, 401)
            pid, draft = seed(client, password)
            status = client.get("/api/ocr/status").json()
            self.assertIn("image/png", status["allowed_content_types"])
            path = f"/api/patients/{pid}/summary"
            self.assertEqual(len(client.get(path).json()["labs"]), 2)
            export = f"/api/patients/{pid}/export.fhir.json"
            bundle = client.get(export)
            self.assertEqual(bundle.headers["content-type"], "application/fhir+json")
            self.assertEqual(bundle.headers["cache-control"], "no-store")
            self.assertNotIn(pid, bundle.text)
            self.assertNotIn("DEMO-001", bundle.text)
            self.assertEqual(len(bundle.json()["entry"]), 3)
            confirm = f"/api/drafts/{draft}/confirm"
            self.assertEqual(client.post(confirm, json={}).status_code, 200)
            self.assertEqual(client.post(confirm, json={}).status_code, 409)
            self.assertEqual(len(client.get(path).json()["labs"]), 3)
            self.assertEqual(len(client.get(export).json()["entry"]), 4)
            other = {"username": "reader", "password": secrets.token_hex(16)}
            client.post("/api/users", json=other).raise_for_status()
            del client.headers["Authorization"]
            self.assertEqual(client.get(export).status_code, 401)
            token = client.post("/api/auth/login", json=other).json()["access_token"]
            client.headers["Authorization"] = "Bearer " + token
            self.assertEqual(client.get(export).status_code, 403)
