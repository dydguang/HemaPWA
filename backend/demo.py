"""Disposable demo. No connection to an existing database or model provider."""
import os
import secrets
import tempfile
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient


def seed(client, password):
    def post(path, **data):
        response = client.post("/api/" + path, json=data)
        response.raise_for_status()
        return response.json()

    token = post("auth/login", username="doctor", password=password)["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    patient = post("patients", display_label="DEMO-001 · 模拟病例", diagnosis="多发性骨髓瘤")
    pid = patient["patient_id"]
    episode = post(f"patients/{pid}/admission-episodes", admission_date="2026-01-05",
                   reason="模拟随访", department="演示病区")
    for day, value in [(5, 106), (7, 110), (9, 112)]:
        draft = post("manual-inputs/draft", patient_id=pid, document_type="lab_report",
                     admission_episode_id=episode["id"], payload={"labs": [
                         {"item_name": "HGB", "value": str(value), "unit": "g/L",
                          "measured_at": f"2026-01-{day:02d}"}]})
        if day != 9:
            post(f"drafts/{draft['draft_id']}/confirm")
    return pid, draft["draft_id"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        password = secrets.token_urlsafe(15)
        os.environ.update(DATABASE_URL="sqlite:///./demo.db", STORAGE_DIR="uploads",
                          APP_PASSWORD=password, AUTH_SECRET=secrets.token_urlsafe(40),
                          ALLOW_EXTERNAL_OCR="false", EXTERNAL_DATA_TRANSFER_ACKNOWLEDGED="false",
                          LLM_ENDPOINT="", LLM_API_KEY="", OCR_API_ENDPOINT="", OCR_API_KEY="")
        from app.main import app

        static = Path(__file__).resolve().parents[1] / "frontend" / "dist"
        app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
        with TestClient(app) as client:
            seed(client, password)
        print("Synthetic demo only | doctor |", password, flush=True)
        uvicorn.run(app, host="0.0.0.0" if os.getenv("HEMA_CONTAINER") == "1" else "127.0.0.1",
                    port=18763)
