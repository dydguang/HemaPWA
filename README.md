# HemaPWA · 血液科患者管理

[![Verify](https://github.com/dydguang/HemaPWA/actions/workflows/verify.yml/badge.svg)](https://github.com/dydguang/HemaPWA/actions/workflows/verify.yml) · [MIT](LICENSE) · [Release notes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

[中文使用指南](docs/zh-CN.md) · [FHIR R4 export and Python terminology package](docs/exchange.md)

**Review a lab result before it joins a patient's timeline.** HemaPWA is a mobile-first, Chinese and English workspace for organizing hematology records across admissions. Each structured draft has a source, an admission context and a review decision. Built with FastAPI, SQLAlchemy and React.

在手机上核对检验项目、日期、数值和单位，再决定修改、拒绝或确认。以下截图全部来自程序生成的虚构病例。[查看桌面版](docs/desktop.png)

<p align="center">
  <img src="docs/review-en.png" width="37%" alt="English lab review using synthetic data">
  <img src="docs/review.png" width="37%" alt="Review an unconfirmed synthetic HGB result">
</p>

## Try it locally · 一键体验

With Docker Compose v2 installed, run from a fresh clone:

~~~sh
git clone https://github.com/dydguang/HemaPWA.git
cd HemaPWA
docker compose up --build
~~~

Choose **English** or **中文** on the sign-in page or above the patient list. The first visit follows the browser language for English and otherwise uses Chinese. Your preference stays in this browser. Notes, OCR output, clinical vocabulary, parser templates and some server messages retain their source language. No online translation service is used.

Open [127.0.0.1:18763](http://127.0.0.1:18763). Use **doctor** and the temporary password printed after **Synthetic demo only | doctor |**. Keep terminal logs private. A restart generates a new password and resets the server data. Stop with Ctrl+C and run `docker compose down`. Use a private browser window and close it afterwards to discard browser state.

| Step | 操作 | What to verify |
| --- | --- | --- |
| 1 | DEMO-001 → Labs / 检验 | Two confirmed HGB results, 106 and 110 g/L |
| 2 | Review → All source fields / 待确认 | The third value, 112 g/L on Jan 9, is pending |
| 3 | Confirm → Labs / 确认入库 | The third record now appears. Check 「审计」 for the decision |

**仅限虚构资料。** 演示服务只绑定本机，使用临时 SQLite，无宿主数据卷。重启后重置。演示未配置外部模型或 OCR 工作进程，请直接使用预置草稿。实际部署前须单独评估隐私、访问控制、备份及临床适用性。患者代号不能保证匿名。

The demo is a review sandbox. Do not enter real patient information or expose it to the internet. See [security and data handling](SECURITY.md).

## Reuse the components

- **Export**: after confirming the draft, choose Records → FHIR R4. The file contains one temporary Patient and three Observations for this demo. Treat exports as sensitive.
- **Python**: install with `python -m pip install ./backend` in a clean environment. Import `normalize_lab` from `hema_terms` without starting the web app. See [examples and limitations](docs/exchange.md).

## Developer setup · 独立开发环境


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
