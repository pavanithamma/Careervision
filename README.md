# CareerVision — AI Career Intelligence & Technical Assessment Platform

CareerVision is a unified final-year project built with **React 19 + Tailwind CSS + Monaco Editor** and a **Python FastAPI + SQLite + NetworkX** backend. *(Note: `app.py` at the root is preserved only as the legacy Phase-1 Streamlit prototype; `backend/main.py` + `frontend/` is the primary platform.)*

## Implemented Capabilities (Including Phase 1 & Phase 2)

- **Multi-User Auth & Security**: PBKDF2-HMAC-SHA256 password hashing, 7-day bearer tokens, login rate limiting, email verification & password reset codes, explicit CORS origin allowlist, and 5 MB + magic-byte resume upload validation.
- **Onboarding Survey**: 2-path onboarding supporting both resume uploaders and 1st/2nd-year students without a resume.
- **01 · Career Intelligence**: PDF/DOCX parsing, 12-item CS Engineering Work-Style Profiler, explainable feature attribution, role comparison, and counterfactual skill uplift simulator.
- **02 · Skill Intelligence**: Claimed vs. Demonstrated ledger, adaptive quizzes, NetworkX Skill–Career Knowledge Graph, and prioritized skill gaps.
- **03 · Learning Intelligence**: Beginner/Intermediate/Advanced roadmap with prerequisite tracking, 4-week study plan, and persistent completion checkboxes.
- **04 · Live Voice & Text AI Interviewer**: Text-to-Speech + Speech-to-Text + Hands-Free Call mode, Practice / 12-min Timed Exam / Live Adaptive modes, cross-session non-repeating memory, BKT skill confidence updates, and optional OpenAI / Ollama integration.
- **05 · AI Proctoring**: Fullscreen distraction-free exam shell (`LiveExamShell`) with pre-flight camera check, focus/tab/fullscreen/clipboard logging, local `FaceDetector` / YCbCr face-missing warnings, and grouped post-exam summaries.
- **06 · DSA Coding Arena**: Monaco Editor with Python 3 & Java execution, hidden test cases, AST complexity + anti-hardcoding checks.
- **07 · Combined Technical Interview & 08 · Performance Analytics**: Separated scorecards, attempt-over-time trend charts, JSON export, and downloadable **PDF Career-Readiness Report** (`PyMuPDF`).
- **09 · Admin Console**: Role-protected (`admin`) user role management, cross-student proctoring logs, question bank additions, and runtime AI API key / Ollama configuration.

## Deferred for Production Deployment (Phase 3)

- **Docker / Judge0 / C++17 execution sandbox**: Local `docker` and `g++` are not installed on this machine; Python 3 and Java execute in timeout-protected (`5s`) local subprocesses for academic demos.
- **PostgreSQL, Nginx HTTPS/TLS & Automated Cloud Backups**.

## Running Locally

1. *(Optional)* Copy `.env.example` to `.env` and add `OPENAI_API_KEY` or `OLLAMA_MODEL` (or configure at runtime inside **09 · Admin Console**). Leave blank to run 100% offline.
2. Build the React frontend:
   ```powershell
   cd frontend
   npm run build
   cd ..
   ```
3. Start FastAPI:
   ```powershell
   C:\Users\pavan\anaconda3\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
4. Run automated tests:
   ```powershell
   C:\Users\pavan\anaconda3\python.exe -m pytest -v
   ```
