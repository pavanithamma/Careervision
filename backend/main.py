"""
CareerVision FastAPI Backend.

Multi-user authenticated REST API serving all 8 adaptive CareerVision modules
and the compiled React SPA (`frontend/dist`).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.db import (
    authenticate_user,
    clear_proctoring_events,
    create_interview_session,
    get_all_skill_evidence,
    get_coding_submissions,
    get_interview_history,
    get_interview_session,
    get_interview_sessions_history,
    get_latest_resume_analysis,
    get_learning_progress,
    get_proctoring_events,
    get_recent_activity,
    get_resume_history,
    get_student_profile,
    get_user_by_token,
    init_db,
    log_proctoring_event,
    mark_onboarding_complete,
    register_user,
    revoke_session_token,
    save_coding_submission,
    save_onboarding_survey,
    save_resume_analysis,
    save_riasec_scores,
    save_student_profile,
    set_learning_item_completed,
    update_interview_session,
    update_skill_evidence_bkt,
    upsert_skill_evidence,
)
from modules.analytics import compute_unified_analytics
from modules.career_intelligence import (
    RIASEC_QUESTIONS,
    compare_careers,
    compute_counterfactuals,
    recommend_careers_explainable,
    score_riasec_responses,
)
from modules.career_recommender import load_career_roles
from modules.coding_arena import execute_dsa_code, load_dsa_problems, recommend_next_dsa_problem
from modules.interview import (
    build_adaptive_followup,
    evaluate_interview_answer,
    get_questions_for_role,
    summarize_interview_session,
)
from modules.learning_roadmap import generate_learning_roadmap
from modules.research_eval import run_ieee_experiments
from modules.resume_analyzer import UnsupportedFileError, analyze_resume
from modules.skill_gap import analyze_skill_gap
from modules.skill_intelligence import (
    build_knowledge_graph,
    build_skill_ledger,
    get_available_quiz_topics,
    grade_skill_quiz,
)
from utils.docx_parser import DOCXParseError
from utils.pdf_parser import PDFParseError
from utils.skill_extractor import get_all_canonical_skills


app = FastAPI(title="CareerVision AI Platform API", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()


# --- Schemas ---


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    degree: str = ""
    graduation_year: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class OnboardingSurveyRequest(BaseModel):
    degree: str = ""
    graduation_year: str = ""
    interests: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    target_role: str = ""


class ProfileUpdateRequest(BaseModel):
    full_name: str
    degree: str
    graduation_year: str
    interests: List[str] = Field(default_factory=list)
    target_role: str = ""


class RiasecSubmitRequest(BaseModel):
    answers: Dict[str, int]


class CompareRolesRequest(BaseModel):
    role_ids: List[str]


class QuizSubmitRequest(BaseModel):
    skill: str
    selected_indices: List[int]


class RoadmapToggleRequest(BaseModel):
    role_id: str
    item_title: str
    completed: bool


class InterviewStartRequest(BaseModel):
    role_id: str
    interview_type: str = "Technical"
    mode: str = "Practice"
    exclude_prompts: List[str] = Field(default_factory=list)
    rotate_offset: int = 0
    previous_session_id: Optional[int] = None


class InterviewTurnRequest(BaseModel):
    session_id: int
    answer: str


class InterviewFinishRequest(BaseModel):
    session_id: int


class CodingExecRequest(BaseModel):
    problem_id: str
    language: str = "python"
    code: str
    mode: str = "run"
    assessment_mode: bool = False


class ProctoringEventRequest(BaseModel):
    session_key: str = "active_session"
    event_type: str
    severity: str = "info"
    details: str = ""


# --- Auth Dependency ---


def _extract_bearer(authorization: Optional[str]) -> str:
    if not authorization:
        return ""
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    token = _extract_bearer(authorization)
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")
    return user


# --- Helpers ---


def _get_student_skill_context(user_id: int) -> Dict[str, Any]:
    profile = get_student_profile(user_id)
    latest_resume = get_latest_resume_analysis(user_id)
    evidence = get_all_skill_evidence(user_id)
    resume_skills = latest_resume["extracted"].get("skills", []) if latest_resume else []
    ledger = build_skill_ledger(resume_skills, evidence)
    all_skills = [item["skill"] for item in ledger]
    demonstrated = [item["skill"] for item in ledger if item["status"] == "Demonstrated"]
    claimed = [item["skill"] for item in ledger if item["status"] == "Claimed"]
    return {
        "profile": profile,
        "latest_resume": latest_resume,
        "ledger": ledger,
        "all_skills": all_skills,
        "demonstrated_skills": demonstrated,
        "claimed_skills": claimed,
    }


def _resolve_role(role_id: Optional[str] = None, target_title: Optional[str] = None) -> Dict[str, Any]:
    roles = load_career_roles()
    if role_id:
        for r in roles:
            if r["id"] == role_id:
                return r
    if target_title:
        for r in roles:
            if r["title"] == target_title:
                return r
    return roles[0]


# --- Auth Endpoints ---


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "CareerVision API"}


@app.post("/api/auth/register")
def auth_register(req: RegisterRequest) -> Dict[str, Any]:
    try:
        return register_user(
            email=req.email,
            password=req.password,
            full_name=req.full_name,
            degree=req.degree,
            graduation_year=req.graduation_year,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/auth/login")
def auth_login(req: LoginRequest) -> Dict[str, Any]:
    try:
        return authenticate_user(email=req.email, password=req.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/auth/logout")
def auth_logout(authorization: Optional[str] = Header(default=None)) -> Dict[str, bool]:
    token = _extract_bearer(authorization)
    revoke_session_token(token)
    return {"ok": True}


@app.get("/api/auth/me")
def auth_me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {"user": user}


# --- Protected Platform Endpoints ---


@app.get("/api/bootstrap")
def bootstrap_state(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    roles = load_career_roles()
    recs = recommend_careers_explainable(
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        ctx["profile"].get("riasec", {}),
        top_n=5,
    )
    target_role = _resolve_role(target_title=ctx["profile"].get("target_role") or (recs[0]["title"] if recs else None))
    gap = analyze_skill_gap(ctx["all_skills"], target_role)
    return {
        "user": user,
        "profile": ctx["profile"],
        "latest_resume": ctx["latest_resume"],
        "resume_history": get_resume_history(uid, limit=8),
        "skill_ledger": ctx["ledger"],
        "roles": [{"id": r["id"], "title": r["title"], "domain": r["domain"], "description": r["description"]} for r in roles],
        "recommendations": recs,
        "target_gap": gap,
        "recent_activity": get_recent_activity(uid, limit=10),
        "canonical_skills": get_all_canonical_skills(),
        "riasec_questions": RIASEC_QUESTIONS,
    }


@app.post("/api/onboarding/survey")
def submit_onboarding_survey(req: OnboardingSurveyRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    save_onboarding_survey(
        user_id=uid,
        degree=req.degree,
        graduation_year=req.graduation_year,
        interests=req.interests,
        skills=req.skills,
        target_role=req.target_role,
    )
    return {"profile": get_student_profile(uid)}


@app.put("/api/profile")
def update_profile(req: ProfileUpdateRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    save_student_profile(
        user_id=uid,
        full_name=req.full_name,
        degree=req.degree,
        graduation_year=req.graduation_year,
        interests=req.interests,
        target_role=req.target_role,
    )
    return {"profile": get_student_profile(uid)}


@app.post("/api/riasec")
def submit_riasec(req: RiasecSubmitRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    result = score_riasec_responses(req.answers)
    save_riasec_scores(user["id"], result["scores"])
    return result


@app.post("/api/resume/upload")
async def upload_resume(file: UploadFile = File(...), user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    raw_bytes = await file.read()
    try:
        parsed = analyze_resume(file.filename, raw_bytes)
    except (UnsupportedFileError, PDFParseError, DOCXParseError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to parse resume: {exc}") from exc

    uid = user["id"]
    analysis_id = save_resume_analysis(
        user_id=uid,
        filename=parsed["filename"],
        file_type=parsed["file_type"],
        word_count=parsed["word_count"],
        raw_text=parsed["raw_text"],
        extracted_data=parsed["extracted"],
    )
    mark_onboarding_complete(uid)

    # Adaptively suggest target_role if student hasn't picked one yet
    prof = get_student_profile(uid)
    if not prof.get("target_role") and parsed["extracted"].get("skills"):
        ctx = _get_student_skill_context(uid)
        recs = recommend_careers_explainable(ctx["all_skills"], ctx["demonstrated_skills"], prof.get("interests", []), prof.get("riasec", {}), top_n=1)
        if recs:
            save_student_profile(
                uid,
                prof["full_name"],
                prof["degree"],
                prof["graduation_year"],
                prof["interests"],
                recs[0]["title"],
            )

    return {"id": analysis_id, **parsed}


@app.get("/api/careers/recommend")
def get_recommendations(top_n: int = 5, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    recs = recommend_careers_explainable(
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        ctx["profile"].get("riasec", {}),
        top_n=top_n,
    )
    return {"recommendations": recs}


@app.post("/api/careers/compare")
def compare_role_list(req: CompareRolesRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    items = compare_careers(
        req.role_ids,
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        ctx["profile"].get("riasec", {}),
    )
    return {"comparison": items}


@app.get("/api/careers/counterfactual/{role_id}")
def role_counterfactual(role_id: str, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    return compute_counterfactuals(
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        role_id,
        ctx["profile"].get("riasec", {}),
    )


@app.get("/api/skills/intelligence")
def skill_intelligence(role_id: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    target_role = _resolve_role(role_id=role_id, target_title=ctx["profile"].get("target_role"))
    gap = analyze_skill_gap(ctx["all_skills"], target_role)
    graph = build_knowledge_graph(
        ctx["profile"].get("full_name") or user["full_name"],
        ctx["ledger"],
        focus_role_ids=[target_role["id"]] + [r["id"] for r in load_career_roles()[:4]],
    )
    return {
        "ledger": ctx["ledger"],
        "gap": gap,
        "graph": graph,
        "quizzes": get_available_quiz_topics(ctx["claimed_skills"], ctx["demonstrated_skills"]),
    }


@app.post("/api/skills/quiz")
def submit_skill_quiz(req: QuizSubmitRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    try:
        result = grade_skill_quiz(req.skill, req.selected_indices)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    upsert_skill_evidence(
        user_id=user["id"],
        skill_name=req.skill,
        status=result["status"],
        proficiency=result["proficiency"],
        confidence=result["confidence"],
        source=f"Quiz ({result['score_pct']}%)",
    )
    return result


@app.get("/api/roadmap")
def get_roadmap(role_id: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    target_role = _resolve_role(role_id=role_id, target_title=ctx["profile"].get("target_role"))
    progress = get_learning_progress(uid, target_role["id"])
    roadmap = generate_learning_roadmap(ctx["all_skills"], target_role, progress_map=progress)
    return {
        "role": {"id": target_role["id"], "title": target_role["title"], "domain": target_role["domain"]},
        "roadmap": roadmap,
    }


@app.post("/api/roadmap/toggle")
def toggle_roadmap_item(req: RoadmapToggleRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    set_learning_item_completed(uid, req.role_id, req.item_title, req.completed)
    return {"ok": True, "progress": get_learning_progress(uid, req.role_id)}


@app.post("/api/interview/start")
def start_interview(req: InterviewStartRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    if req.previous_session_id:
        prev = get_interview_session(uid, req.previous_session_id)
        if prev and prev["status"] == "active":
            update_interview_session(
                uid,
                req.previous_session_id,
                prev["transcript"],
                status="restarted",
                summary=prev["summary"],
                overall_score=prev["overall_score"],
            )

    # Read past sessions from SQLite so every new session avoids repeating questions
    # and targets concepts the student previously missed!
    past_sessions = get_interview_sessions_history(uid, limit=12)
    history_prompts: List[str] = list(req.exclude_prompts)
    missed_concepts: List[str] = []
    for ps in past_sessions:
        full_sess = get_interview_session(uid, ps["id"])
        if not full_sess:
            continue
        for turn in full_sess.get("transcript", []):
            if turn.get("sender") == "interviewer" and turn.get("text"):
                history_prompts.append(turn["text"])
            if turn.get("sender") == "candidate" and turn.get("evaluation"):
                missed_concepts.extend(turn["evaluation"].get("missed_concepts", []))

    effective_offset = req.rotate_offset if req.rotate_offset else len(past_sessions)

    ctx = _get_student_skill_context(uid)
    role = _resolve_role(role_id=req.role_id)
    resume_projects = ctx["latest_resume"]["extracted"].get("projects", []) if ctx["latest_resume"] else []
    questions = get_questions_for_role(
        role,
        resume_projects=resume_projects,
        interview_type=req.interview_type,
        student_skills=ctx["all_skills"],
        claimed_skills=ctx["claimed_skills"],
        past_missed_concepts=missed_concepts,
        exclude_prompts=history_prompts,
        rotate_offset=effective_offset,
    )
    if not questions:
        raise HTTPException(status_code=400, detail="No questions configured for this role/type.")

    total_planned = min(4, len(questions)) if req.mode != "Live Adaptive" else 4
    first_q = questions[0]
    transcript = [
        {
            "sender": "interviewer",
            "turn": 1,
            "question_obj": first_q,
            "text": first_q["question"],
            "focus_guide": first_q.get("focus_guide", ""),
            "difficulty": first_q.get("difficulty", "Standard"),
            "planned_queue": questions[1:],
        }
    ]
    sid = create_interview_session(uid, role["title"], req.interview_type, req.mode, transcript)
    return {
        "session_id": sid,
        "role_title": role["title"],
        "mode": req.mode,
        "interview_type": req.interview_type,
        "transcript": transcript,
        "status": "active",
        "total_questions": total_planned,
    }


def _mask_transcript_for_active_exam(transcript: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    masked: List[Dict[str, Any]] = []
    for t in transcript:
        if t.get("sender") == "candidate" and t.get("evaluation"):
            masked.append(
                {
                    **t,
                    "evaluation": {
                        "mode": "Exam Mode (Locked)",
                        "overall_score": None,
                        "feedback": ["Answer recorded. Detailed rubric scores unlock after exam submission."],
                    },
                }
            )
        else:
            masked.append(t)
    return masked


@app.post("/api/interview/turn")
def answer_interview_turn(req: InterviewTurnRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    session = get_interview_session(uid, req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Interview session is already completed.")

    transcript = session["transcript"]
    last_interviewer = next((t for t in reversed(transcript) if t["sender"] == "interviewer"), None)
    if not last_interviewer:
        raise HTTPException(status_code=400, detail="No active question found in session.")

    q_obj = last_interviewer["question_obj"]
    evaluation = evaluate_interview_answer(q_obj, req.answer, session["role_title"])

    # Closed-loop BKT feedback: upgrade Demonstrated skills OR trigger Remediation on weak answers
    diff_label = q_obj.get("difficulty", "")
    skill_match = re.search(r"Skill-Adaptive \((.+?)\)", diff_label)
    if skill_match:
        update_skill_evidence_bkt(
            user_id=uid,
            skill_name=skill_match.group(1),
            score_pct=float(evaluation.get("overall_score", 0.0)),
            source=f"Interview ({evaluation.get('overall_score', 0)}/100)",
        )

    # Always store full evaluation in DB so final exam report has real graded per-turn feedback
    transcript.append(
        {
            "sender": "candidate",
            "turn": last_interviewer["turn"],
            "text": req.answer,
            "evaluation": evaluation,
        }
    )

    candidate_turns = sum(1 for t in transcript if t["sender"] == "candidate")
    planned_queue = last_interviewer.get("planned_queue", [])
    max_turns = 4 if session["mode"] == "Live Adaptive" else min(4, len(planned_queue) + candidate_turns)

    next_status = "active"
    summary: Dict[str, Any] = {}
    overall_score = 0.0

    if candidate_turns >= max_turns or (session["mode"] != "Live Adaptive" and not planned_queue):
        next_status = "completed"
        summary = summarize_interview_session(transcript)
        overall_score = summary["overall_score"]
    else:
        if session["mode"] == "Live Adaptive" and candidate_turns % 2 == 1:
            next_q = build_adaptive_followup(q_obj, evaluation, session["role_title"])
            rem_queue = planned_queue
        elif planned_queue:
            next_q = planned_queue[0]
            rem_queue = planned_queue[1:]
        else:
            next_q = build_adaptive_followup(q_obj, evaluation, session["role_title"])
            rem_queue = []

        transcript.append(
            {
                "sender": "interviewer",
                "turn": last_interviewer["turn"] + 1,
                "question_obj": next_q,
                "text": next_q["question"],
                "focus_guide": next_q.get("focus_guide", ""),
                "difficulty": next_q.get("difficulty", "Standard"),
                "planned_queue": rem_queue,
            }
        )

    update_interview_session(uid, req.session_id, transcript, status=next_status, summary=summary, overall_score=overall_score)
    response_transcript = (
        _mask_transcript_for_active_exam(transcript)
        if session["mode"] == "Assessment" and next_status == "active"
        else transcript
    )
    return {
        "session_id": req.session_id,
        "status": next_status,
        "transcript": response_transcript,
        "summary": summary,
        "overall_score": overall_score,
        "total_questions": max_turns,
    }


@app.post("/api/interview/finish")
def finish_interview(req: InterviewFinishRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    session = get_interview_session(uid, req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    transcript = session["transcript"]
    summary = summarize_interview_session(transcript)
    overall_score = summary["overall_score"]
    update_interview_session(uid, req.session_id, transcript, status="completed", summary=summary, overall_score=overall_score)
    return {
        "session_id": req.session_id,
        "status": "completed",
        "transcript": transcript,
        "summary": summary,
        "overall_score": overall_score,
    }


@app.get("/api/interview/history")
def interview_history(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    return {
        "sessions": get_interview_sessions_history(uid, limit=15),
        "attempts": get_interview_history(uid, limit=10),
    }


@app.get("/api/coding/problems")
def list_dsa_problems(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    problems = load_dsa_problems()
    submissions = get_coding_submissions(uid, limit=25)
    accepted_ids = [s["problem_id"] for s in submissions if s["status"] == "Accepted"]
    recommended = recommend_next_dsa_problem(accepted_ids)
    return {
        "problems": [
            {
                **{k: v for k, v in p.items() if k != "test_cases"},
                "sample_cases": [tc for tc in p["test_cases"] if not tc.get("hidden", False)],
                "total_cases": len(p["test_cases"]),
                "solved": p["id"] in set(accepted_ids),
            }
            for p in problems
        ],
        "recommended_problem_id": recommended["id"] if recommended else None,
        "submissions": submissions[:15],
    }


@app.post("/api/coding/execute")
def run_or_submit_code(req: CodingExecRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    try:
        res = execute_dsa_code(
            problem_id=req.problem_id,
            language=req.language,
            code=req.code,
            mode=req.mode,
            assessment_mode=req.assessment_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.mode == "submit":
        save_coding_submission(
            user_id=user["id"],
            problem_id=res["problem_id"],
            problem_title=res["problem_title"],
            language=res["language"],
            code=req.code,
            status=res["status"],
            passed_count=res["passed_count"],
            total_count=res["total_count"],
            runtime_ms=res["runtime_ms"],
            feedback=res["feedback"],
        )
    return res


@app.post("/api/proctoring/event")
def record_proctoring(req: ProctoringEventRequest, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    eid = log_proctoring_event(uid, req.session_key, req.event_type, req.severity, req.details)
    events = get_proctoring_events(uid, session_key=req.session_key, limit=40)
    review_count = sum(1 for e in events if e["severity"] in ("warning", "high"))
    return {"id": eid, "events": events, "review_count": review_count}


@app.get("/api/proctoring/events")
def list_proctoring(session_key: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    events = get_proctoring_events(user["id"], session_key=session_key, limit=50)
    review_count = sum(1 for e in events if e["severity"] in ("warning", "high"))
    return {
        "events": events,
        "review_count": review_count,
        "total_count": len(events),
    }


@app.delete("/api/proctoring/events")
def wipe_proctoring_events(session_key: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    deleted = clear_proctoring_events(user["id"], session_key=session_key)
    return {"deleted": deleted, "events": [], "review_count": 0, "total_count": 0}


@app.get("/api/analytics")
def get_analytics(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    recs = recommend_careers_explainable(
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        ctx["profile"].get("riasec", {}),
        top_n=5,
    )
    target_role = _resolve_role(target_title=ctx["profile"].get("target_role"))
    analytics = compute_unified_analytics(
        recommendations=recs,
        skill_ledger=ctx["ledger"],
        interview_sessions=get_interview_sessions_history(uid, limit=20),
        interview_attempts=get_interview_history(uid, limit=20),
        coding_submissions=get_coding_submissions(uid, limit=30),
        proctoring_events=get_proctoring_events(uid, limit=60),
        learning_progress=get_learning_progress(uid, target_role["id"]),
    )
    return {
        **analytics,
        "recommendations": recs,
        "skill_ledger": ctx["ledger"],
        "coding_submissions": get_coding_submissions(uid, limit=10),
        "interview_sessions": get_interview_sessions_history(uid, limit=10),
        "proctoring_events": get_proctoring_events(uid, limit=20),
    }


@app.get("/api/research/experiments")
def research_experiments(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    return run_ieee_experiments(
        student_skills=ctx["all_skills"] or None,
        demonstrated_skills=ctx["demonstrated_skills"] or None,
        student_interests=ctx["profile"].get("interests") or None,
    )


# Serve built React SPA if present
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
