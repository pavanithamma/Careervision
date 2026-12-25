# CareerVision — AI Career Intelligence & Technical Readiness Platform

CareerVision is a full-stack final-year Computer Science & Engineering project built with **React 19 + Tailwind CSS + Monaco Editor** (frosted glassmorphism with Light & Dark modes) and a **Python FastAPI + PostgreSQL / SQLite (WAL) + NetworkX** backend.

- **Live Deployment:** https://careervision-wyvy.onrender.com (Render Docker Web Service + Managed PostgreSQL)
- **Health Endpoint:** https://careervision-wyvy.onrender.com/api/health
- **Repository:** https://github.com/pavanithamma/Careervision

> *(Note: `app.py` at the root is preserved only as the legacy Phase-1 Streamlit prototype; `backend/main.py` + `frontend/` is the primary production platform.)*

---

## Implemented Capabilities

- **Multi-User Auth & Security**: PBKDF2-HMAC-SHA256 password hashing (120,000 iterations), 7-day bearer tokens, strict Student/Admin portal separation, sliding-window login rate limiting, email verification & passwordless OTP / OAuth 2.0 (Google, GitHub, LinkedIn when configured), explicit CORS allowlist, and 5 MB + magic-byte resume upload validation.
- **2-Path Onboarding Survey**: Supports both resume uploaders and 1st/2nd-year cold-start students without a resume.
- **01 · Career Intelligence**: PDF/DOCX parsing (`PyMuPDF` / `python-docx`), 75-skill canonical taxonomy, 12-item CS Work-Style Profiler, explainable 6-feature career matching across 10 computing roles, side-by-side comparison, and counterfactual `+1 / +2 / +3` skill uplift simulator.
- **02 · Skill Intelligence**: Claimed vs. In-Progress vs. Demonstrated skill ledger, adaptive verification quizzes (33 curated items across 11 skills + optional LLM question generation), Bayesian-style confidence updates (`update_skill_evidence_bkt`), NetworkX tripartite Skill–Career Knowledge Graph, and prioritized skill gaps.
- **03 · Learning Intelligence**: Beginner/Intermediate/Advanced roadmap with prerequisite tracking, 4-week study schedule, and persistent completion checkboxes.
- **04 · Live Voice & Text AI Interviewer**: Browser Web Speech TTS + STT + Hands-Free Call mode, Practice / 12-min Timed Exam / Live Adaptive modes, 25-session cross-session non-repeating memory, offline 5-metric hybrid rubric evaluator, and optional multi-provider LLM routing (Google Gemini, Groq, OpenAI, or local Ollama).
- **05 · AI Proctoring (`LiveExamShell`)**: Fullscreen distraction-free 20-minute exam shell with pre-flight webcam check, tab/focus/fullscreen/clipboard logging, local `FaceDetector` / YCbCr face-presence warnings, and grouped post-exam telemetry reports.
- **06 · DSA Coding Arena**: 26 curated Easy/Medium/Hard challenges + AI problem generator (self-verified in sandbox), Monaco Editor (`Python 3` & `Java`), hidden test cases, AST complexity + anti-hardcoding checks, and static AST/regex security filtering.
- **07 · Combined Technical Interview & 08 · Performance Analytics**: Separated 6-dimension scorecards, attempt-over-time trend charts, JSON export, and downloadable **PDF Career-Readiness Report** (`PyMuPDF`).
- **09 · Admin Console**: Role-protected (`admin`) user management, cross-student proctoring audit, database backup export, and custom quiz/DSA bank additions.

---

## Architecture & Project Structure

```text
Careervision/
├── backend/main.py                  # FastAPI REST API, auth, rate limiter, SPA static server
├── modules/
│   ├── career_recommender.py        # Base weighted skill + TF-IDF role recommender
│   ├── career_intelligence.py       # CS Work-Style Profiler, explainable matching, counterfactuals
│   ├── skill_intelligence.py        # Quizzes, skill ledger, NetworkX Knowledge Graph
│   ├── learning_roadmap.py          # Staged roadmap, prerequisites, 4-week study plan
│   ├── interview.py                 # Cross-session adaptive interviewer & offline/LLM rubric
│   ├── coding_arena.py              # Python/Java DSA runner, AST/regex safety & complexity checks
│   ├── resume_analyzer.py           # 5 MB / magic-byte guard & section segmentation
│   ├── analytics.py                 # Unconflated competency scorecards & trends
│   ├── pdf_report.py                # PyMuPDF A4 Career-Readiness PDF generator
│   └── research_eval.py             # Live ablation & calibration helper
├── database/db.py                   # Dual SQLite (WAL) / PostgreSQL adapter
├── utils/                           # PDF/DOCX parsers, 75-skill extractor, LLM client
├── data/                            # Curated roles (10), DSA problems (26), skill quizzes (11)
├── frontend/                        # React 19 + Tailwind CSS v4 + Recharts + Monaco Editor
├── scripts/
│   ├── run_ieee_benchmark.py        # Reproducible IEEE evaluation suite (Experiments A–D)
│   └── start_careervision.ps1       # Local PostgreSQL 17 + FastAPI startup script
├── tests/test_careervision.py       # End-to-end pytest integration suite (8 tests)
├── Dockerfile                       # Multi-stage Node 20 + Python 3.12 + OpenJDK 17 image
├── docker-compose.yml               # PostgreSQL + FastAPI + Nginx TLS reverse proxy
└── render.yaml                      # Render Blueprint (PostgreSQL + Docker Web Service)
```

---

## Running Locally

1. **Configure environment (optional):** Copy `.env.example` to `.env` and set `CAREERVISION_ADMIN_EMAIL`, `CAREERVISION_ADMIN_PASSWORD`, and optionally `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` / `OLLAMA_MODEL` (or leave LLM keys blank to run 100% offline).
2. **Build the React frontend:**
   ```powershell
   cd frontend
   npm install
   npm run build
   cd ..
   ```
3. **Start the server:**
   - **With local PostgreSQL 17 + FastAPI:**
     ```powershell
     .\scripts\start_careervision.ps1
     ```
   - **Or directly with SQLite WAL (zero DB setup):**
     ```powershell
     python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
     ```
   Open **http://localhost:8000**.

---

## Cloud Deployment (Render)

1. Push to GitHub and open the Render Blueprint flow using `render.yaml`:
   ```text
   https://render.com/deploy?repo=https://github.com/pavanithamma/Careervision
   ```
2. Provide `CAREERVISION_ADMIN_PASSWORD` (and optionally `GROQ_API_KEY` / `GEMINI_API_KEY`) when prompted.
3. Render automatically provisions `careervision-db` (PostgreSQL), builds `Dockerfile` (React + Python + OpenJDK), and serves the app with health checks at `/api/health`.

---

## Testing & Reproducible IEEE Benchmarks

- **Automated Integration Tests (`8/8` passing):**
  ```powershell
  python -m pytest tests/test_careervision.py -v
  ```
- **Reproducible IEEE Benchmark Suite (outputs to `docs/ieee_benchmark_results.json`):**
  ```powershell
  python scripts/run_ieee_benchmark.py
  ```

---

## Scope & Known Limitations

- **Sandbox Isolation:** Docker and Judge0 drivers are implemented in `modules/coding_arena.py`, while Render/local hosts without a Docker daemon run the hardened restricted subprocess mode (AST/regex filtering, isolated `python -I`, stripped environment, 5s timeout). C++17 execution and Whisper/Librosa acoustic spectrogram models remain deferred future extensions.
