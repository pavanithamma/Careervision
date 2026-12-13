# CareerVision — AI Career Intelligence & Technical Assessment Platform

CareerVision is a unified final-year project combining **React + Tailwind CSS + Monaco Editor** with a **Python FastAPI + SQLite + NetworkX** backend.

## Included Capabilities

- **01 · Career Intelligence**: PDF/DOCX resume parsing, 12-item RIASEC assessment, explainable feature-attribution career recommendations, side-by-side comparison, and counterfactual "what-if" skill uplift simulation.
- **02 · Skill Intelligence**: Claimed vs. Demonstrated skill evidence tracking, interactive technical verification quizzes, NetworkX Skill–Career Knowledge Graph, and prioritized gap tables.
- **03 · Learning Intelligence**: Beginner/Intermediate/Advanced roadmaps, 4-week study plan, and persistent completion tracking.
- **04 · Conversational AI Interviewer**: Practice, Assessment, and Live Adaptive multi-turn interviews with 6-metric rubric evaluation.
- **05 · AI Proctoring & Integrity**: Consent-first browser focus, tab-switch, fullscreen, copy/paste logging, and local webcam presence preview.
- **06 · DSA Coding Arena**: Monaco Editor with **Python 3** and **Java** test execution, hidden test cases, runtime measurement, and AI complexity feedback.
- **07 · Combined Technical Interview**: Guided multi-stage flow combining Resume/Technical Q&A, Live DSA coding, and unified reporting.
- **08 · Performance Analytics**: Separated competency scorecards and exportable JSON evidence reports.

## Excluded / Deferred for Future Iterations

- **Docker / Judge0 / C++17 execution sandbox**: Local `docker` and `g++` are not installed on this machine; Python 3 and Java run in local timeout-protected subprocesses for academic demo.
- **PostgreSQL, Neo4j, Celery/Redis**: Replaced cleanly by SQLite and in-process NetworkX graphs.
- **Continuous Whisper voice streaming & MediaPipe/OpenCV face mesh**: Deferred to avoid microphone/GPU driver fragility.

## Running Locally

### Option 1: Single Command (Production Build Served by FastAPI)

1. Build the React frontend (already built if `frontend/dist` exists):
   ```powershell
   cd frontend
   npm run build
   cd ..
   ```
2. Start the FastAPI server:
   ```powershell
   C:\Users\pavan\anaconda3\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
3. Open `http://127.0.0.1:8000` in your browser.

### Option 2: Frontend Dev Mode (Hot Reload)

- Terminal 1 (Backend): `C:\Users\pavan\anaconda3\python.exe -m uvicorn backend.main:app --reload --port 8000`
- Terminal 2 (Frontend): `cd frontend; npm run dev` → open `http://localhost:5173`.
