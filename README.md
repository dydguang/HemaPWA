# HemaPWA · 血液科患者管理

A Chinese-language, mobile-first workspace for reviewing hematology records across admissions. FastAPI and React run locally with SQLite. PostgreSQL and OCR are optional.

## Review workflow

1. Create a synthetic patient (e.g. DEMO-001) and an admission.
2. Enter a fictional note or queue a synthetic report for OCR. Review the pending draft against the source.
3. Correct terminology, dates, values and units before confirmation. Inspect the timeline and audit history.

本项目供开发和模拟演示。请仅用自行编写的虚构病例。识别和术语归一化可能出错，需逐项核对。未经独立安全、隐私与临床评估，请勿用于真实诊疗或开放公网。

## Local demo

Use Python 3.11 and Node 24. In a fresh checkout run these commands from the repository root. The setup helper creates a local password and signing secret once. Keep the printed password private.

~~~sh
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# On Linux or macOS instead use source .venv/bin/activate
python -m pip install -r requirements.txt
python setup_demo.py
python -m unittest discover -s tests
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In a second terminal from the repository root:

~~~sh
cd frontend
npm ci
npm run dev
~~~

Open http://localhost:5173 and sign in as **doctor** with the generated password. On Windows use npm.cmd if PowerShell blocks npm.ps1. Start with text input. For optional local OCR install backend/requirements-ocr.txt in the same environment and run python -m app.worker from backend. Model downloads may be required. External OCR and LLM services are unconfigured by default. Keep them disabled for this demo.

## Privacy and contributions

Local records and uploads persist under backend/data and backend/storage. Treat these folders, .env, browser storage and backups as sensitive. Never submit real records, screenshots, credentials or deployment details in issues, pull requests or AI prompts. Report security concerns privately to the maintainer. Use invented examples for bug reports, include steps and expected results, and run the tests and npm run build before submitting changes.

Contributions welcome for terminology aliases, OCR queue recovery and mobile accessibility. Include regression tests for changes to normalization or review behavior.

MIT · See LICENSE.
