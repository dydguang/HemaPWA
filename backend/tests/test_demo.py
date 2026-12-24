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
            confirm = f"/api/drafts/{draft}/confirm"
            self.assertEqual(client.post(confirm, json={}).status_code, 200)
            self.assertEqual(client.post(confirm, json={}).status_code, 409)
            self.assertEqual(len(client.get(path).json()["labs"]), 3)
