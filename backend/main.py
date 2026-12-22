"""
CareerVision FastAPI Backend.

Multi-user authenticated REST API serving all 8 adaptive CareerVision modules
and the compiled React SPA (`frontend/dist`).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import smtplib
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

from database.backup import BACKUP_DIR, create_backup, list_backups
from database.db import (
    admin_set_user_password,
    admin_set_user_verified,
    authenticate_user,
    clear_proctoring_events,
    create_interview_session,
    create_login_otp,
    create_password_reset_code,
    ensure_configured_admin,
    get_admin_overview,
    get_all_skill_evidence,
    get_all_user_skill_quizzes,
    get_coding_submissions,
    get_db_backend_info,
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
    get_user_dsa_problem_by_id,
    get_user_dsa_problems,
    get_user_skill_quiz,
    has_any_admin,
    init_db,
    log_proctoring_event,
    login_or_create_student_identity,
    mark_onboarding_complete,
    register_user,
    reset_user_password_with_code,
    revoke_session_token,
    save_coding_submission,
    save_onboarding_survey,
    save_resume_analysis,
    save_riasec_scores,
    save_student_profile,
    save_user_dsa_problem,
    save_user_skill_quiz,
    set_learning_item_completed,
    set_user_role,
    update_interview_session,
    update_skill_evidence_bkt,
    upsert_skill_evidence,
    verify_login_otp,
    verify_user_email_code,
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
from modules.coding_arena import (
    execute_dsa_code,
    generate_llm_dsa_problem,
    get_problem_by_id,
    get_sandbox_info,
    load_dsa_problems,
    recommend_next_dsa_problem,
)
from modules.interview import (
    build_adaptive_followup,
    build_adaptive_next_question,
    evaluate_interview_answer,
    get_questions_for_role,
    summarize_interview_session,
)
from modules.learning_roadmap import generate_learning_roadmap
from modules.pdf_report import generate_readiness_pdf
from modules.research_eval import run_ieee_experiments
from modules.resume_analyzer import MAX_RESUME_BYTES, UnsupportedFileError, analyze_resume
from modules.skill_gap import analyze_skill_gap
from modules.skill_intelligence import (
    build_knowledge_graph,
    build_skill_ledger,
    generate_fresh_skill_quiz,
    get_available_quiz_topics,
    grade_skill_quiz,
)
from utils.docx_parser import DOCXParseError
from utils.llm_client import has_configured_llm
from utils.pdf_parser import PDFParseError
from utils.skill_extractor import get_all_canonical_skills


logger = logging.getLogger("careervision.api")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


def _startup_init() -> None:
    init_db()
    admin_email = os.getenv("CAREERVISION_ADMIN_EMAIL", "").strip()
    admin_password = os.getenv("CAREERVISION_ADMIN_PASSWORD", "").strip()
    admin_name = os.getenv("CAREERVISION_ADMIN_NAME", "CareerVision Administrator").strip()
    if admin_email and admin_password:
        ensure_configured_admin(admin_email, admin_password, admin_name)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    _startup_init()
    yield


app = FastAPI(title="CareerVision AI Platform API", version="2.3.0", lifespan=_lifespan)

_METRICS_LOCK = threading.Lock()
_START_TIME = time.monotonic()
_TOTAL_REQUESTS = 0
_ERROR_5XX_COUNT = 0
_LATENCY_MS: deque[float] = deque(maxlen=500)


@app.middleware("http")
async def telemetry_and_security_headers(request: Request, call_next):
    global _TOTAL_REQUESTS, _ERROR_5XX_COUNT
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        with _METRICS_LOCK:
            _TOTAL_REQUESTS += 1
            _ERROR_5XX_COUNT += 1
        raise
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    with _METRICS_LOCK:
        _TOTAL_REQUESTS += 1
        if response.status_code >= 500:
            _ERROR_5XX_COUNT += 1
        _LATENCY_MS.append(elapsed_ms)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response

_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
_env_origins = [o.strip() for o in os.getenv("CAREERVISION_ALLOWED_ORIGINS", "").split(",") if o.strip()]
ALLOWED_ORIGINS = _env_origins or _default_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(GZipMiddleware, minimum_size=1024)

_LOGIN_FAILURES: Dict[str, List[float]] = defaultdict(list)
_RATE_LOCK = threading.Lock()
_RATE_WINDOW_SEC = 300.0
_RATE_MAX_ATTEMPTS = 8
_RATE_MAX_KEYS = 5000
_CODING_EXEC_SEMAPHORE = threading.BoundedSemaphore(6)


def _check_rate_limit(rate_key: str) -> None:
    now = time.monotonic()
    with _RATE_LOCK:
        if len(_LOGIN_FAILURES) > _RATE_MAX_KEYS:
            stale = [k for k, vals in _LOGIN_FAILURES.items() if not vals or (now - vals[-1]) >= _RATE_WINDOW_SEC]
            for k in stale:
                _LOGIN_FAILURES.pop(k, None)
        recent = [ts for ts in _LOGIN_FAILURES[rate_key] if now - ts < _RATE_WINDOW_SEC]
        _LOGIN_FAILURES[rate_key] = recent
        if len(recent) >= _RATE_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Please wait 5 minutes or reset your password.",
            )


def _record_login_failure(rate_key: str) -> None:
    with _RATE_LOCK:
        _LOGIN_FAILURES[rate_key].append(time.monotonic())


def _clear_login_failures(rate_key: str) -> None:
    with _RATE_LOCK:
        _LOGIN_FAILURES.pop(rate_key, None)


def _is_smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip() and os.getenv("SMTP_USER", "").strip() and os.getenv("SMTP_PASS", "").strip())


def _send_email_if_configured(to_email: str, subject: str, body_text: str) -> bool:
    if not _is_smtp_configured():
        return False
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    pw = os.getenv("SMTP_PASS", "").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    sender = os.getenv("SMTP_FROM", user)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(body_text)
    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            server.login(user, pw)
            server.send_message(msg)
        return True
    except Exception:
        return False


# Health & Telemetry Helper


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
    portal: str = "student"


class SkillQuizGenerateRequest(BaseModel):
    skill: str


class EmailOtpRequest(BaseModel):
    email: str


class EmailOtpVerifyRequest(BaseModel):
    email: str
    code: str
    full_name: str = ""


class VerifyEmailRequest(BaseModel):
    email: str
    code: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    code: str
    new_password: str


class AdminRoleRequest(BaseModel):
    role: str


class AdminPasswordResetRequest(BaseModel):
    new_password: str


class AdminVerifyRequest(BaseModel):
    verified: bool


class DsaGenerateRequest(BaseModel):
    difficulty: str = "Medium"
    category: str = ""


class AdminQuizQuestionRequest(BaseModel):
    skill: str
    question: str
    options: List[str]
    answer_index: int


class AdminDsaProblemRequest(BaseModel):
    id: str
    title: str
    difficulty: str = "Easy"
    category: str = "Arrays"
    description: str
    target_time_complexity: str = "O(n)"
    target_space_complexity: str = "O(n)"
    function_name: str
    java_method: str
    python_starter: str
    java_starter: str
    sample_args: List[Any]
    sample_expected: Any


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


def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required.")
    return user


def require_student(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student account required for student portal resources.")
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
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "CareerVision API",
        "database": get_db_backend_info(),
        "sandbox": get_sandbox_info()["label"],
    }


@app.post("/api/auth/register")
def auth_register(req: RegisterRequest) -> Dict[str, Any]:
    configured_admin = os.getenv("CAREERVISION_ADMIN_EMAIL", "").strip().lower()
    if configured_admin and req.email.strip().lower() == configured_admin:
        raise HTTPException(status_code=403, detail="This email is reserved for the authorized administrator account.")
    try:
        res = register_user(
            email=req.email,
            password=req.password,
            full_name=req.full_name,
            degree=req.degree,
            graduation_year=req.graduation_year,
            role="student",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    code = res.pop("verification_code", "")
    sent = _send_email_if_configured(
        res["user"]["email"],
        "CareerVision Email Verification Code",
        f"Your CareerVision verification code is: {code}",
    )
    res["email_sent"] = sent
    return res


@app.get("/api/auth/admin/status")
def auth_admin_status() -> Dict[str, bool]:
    return {"has_admin": has_any_admin()}


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request) -> Dict[str, Any]:
    if req.portal not in ("student", "admin"):
        raise HTTPException(status_code=400, detail="Portal must be 'student' or 'admin'.")
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{req.email.strip().lower()}"
    _check_rate_limit(rate_key)
    try:
        res = authenticate_user(email=req.email, password=req.password, expected_role=req.portal)
        _clear_login_failures(rate_key)
        return res
    except PermissionError as exc:
        _record_login_failure(rate_key)
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        _record_login_failure(rate_key)
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/auth/verify-email")
def auth_verify_email(req: VerifyEmailRequest) -> Dict[str, bool]:
    ok = verify_user_email_code(req.email, req.code)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired verification code.")
    return {"verified": True}


@app.post("/api/auth/forgot-password")
def auth_forgot_password(req: ForgotPasswordRequest, request: Request) -> Dict[str, Any]:
    if not _is_smtp_configured():
        raise HTTPException(
            status_code=503,
            detail="Email delivery (SMTP) is not configured on this server. Password recovery codes can only be sent via verified email.",
        )
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:reset:{req.email.strip().lower()}"
    _check_rate_limit(rate_key)
    _record_login_failure(rate_key)

    code = create_password_reset_code(req.email)
    if code:
        _send_email_if_configured(
            req.email.strip().lower(),
            "CareerVision Password Recovery Code",
            f"Your password reset code is: {code} (valid for 30 minutes).",
        )
    return {
        "ok": True,
        "email_sent": True,
        "message": "If an account exists for that email, a 6-digit recovery code was sent to your inbox.",
    }


@app.post("/api/auth/reset-password")
def auth_reset_password(req: ResetPasswordRequest) -> Dict[str, bool]:
    try:
        ok = reset_user_password_with_code(req.email, req.code, req.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired reset code.")
    return {"reset": True}


@app.post("/api/auth/logout")
def auth_logout(authorization: Optional[str] = Header(default=None)) -> Dict[str, bool]:
    token = _extract_bearer(authorization)
    revoke_session_token(token)
    return {"ok": True}


# --- Passwordless Email OTP & Standard OAuth 2.0 (Google / GitHub / LinkedIn) ---

_OAUTH_STATE_SECRET = os.getenv("CAREERVISION_OAUTH_STATE_SECRET", "").strip().encode() or secrets.token_bytes(32)
_OAUTH_PROVIDERS: Dict[str, Dict[str, str]] = {
    "google": {
        "label": "Google",
        "client_id_env": "GOOGLE_CLIENT_ID",
        "client_secret_env": "GOOGLE_CLIENT_SECRET",
        "auth_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "userinfo_url": "https://www.googleapis.com/oauth2/v3/userinfo",
        "scope": "openid email profile",
    },
    "github": {
        "label": "GitHub",
        "client_id_env": "GITHUB_CLIENT_ID",
        "client_secret_env": "GITHUB_CLIENT_SECRET",
        "auth_url": "https://github.com/login/oauth/authorize",
        "token_url": "https://github.com/login/oauth/access_token",
        "userinfo_url": "https://api.github.com/user",
        "scope": "read:user user:email",
    },
    "linkedin": {
        "label": "LinkedIn",
        "client_id_env": "LINKEDIN_CLIENT_ID",
        "client_secret_env": "LINKEDIN_CLIENT_SECRET",
        "auth_url": "https://www.linkedin.com/oauth/v2/authorization",
        "token_url": "https://www.linkedin.com/oauth/v2/accessToken",
        "userinfo_url": "https://api.linkedin.com/v2/userinfo",
        "scope": "openid profile email",
    },
}


def _sign_oauth_state(provider: str) -> str:
    exp = int(time.time()) + 600
    nonce = secrets.token_urlsafe(12)
    msg = f"{provider}:{exp}:{nonce}".encode("utf-8")
    sig = hmac.new(_OAUTH_STATE_SECRET, msg, hashlib.sha256).hexdigest()
    return f"{provider}:{exp}:{nonce}:{sig}"


def _verify_oauth_state(provider: str, state: str) -> bool:
    parts = state.split(":")
    if len(parts) != 4 or parts[0] != provider:
        return False
    try:
        exp = int(parts[1])
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    expected = hmac.new(_OAUTH_STATE_SECRET, f"{parts[0]}:{parts[1]}:{parts[2]}".encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(parts[3], expected)


def _oauth_redirect_uri(provider: str, request: Request) -> str:
    public_base = os.getenv("CAREERVISION_PUBLIC_URL", "").strip().rstrip("/")
    base = public_base or str(request.base_url).rstrip("/")
    return f"{base}/api/auth/oauth/{provider}/callback"


def _fetch_oauth_identity(provider: str, cfg: Dict[str, str], code: str, redirect_uri: str) -> tuple[str, str]:
    cid = os.getenv(cfg["client_id_env"], "").strip()
    csec = os.getenv(cfg["client_secret_env"], "").strip()
    token_body = urllib.parse.urlencode(
        {
            "client_id": cid,
            "client_secret": csec,
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        cfg["token_url"],
        data=token_body,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "CareerVision/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        token_data = json.loads(resp.read().decode("utf-8"))
    access_token = token_data.get("access_token", "")
    if not access_token:
        raise ValueError(f"{cfg['label']} did not return an access token.")

    u_req = urllib.request.Request(
        cfg["userinfo_url"],
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json", "User-Agent": "CareerVision/1.0"},
    )
    with urllib.request.urlopen(u_req, timeout=12) as resp:
        profile = json.loads(resp.read().decode("utf-8"))

    email = (profile.get("email") or "").strip()
    name = (profile.get("name") or profile.get("login") or "").strip()
    if provider == "github" and not email:
        em_req = urllib.request.Request(
            "https://api.github.com/user/emails",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json", "User-Agent": "CareerVision/1.0"},
        )
        with urllib.request.urlopen(em_req, timeout=12) as resp:
            emails = json.loads(resp.read().decode("utf-8"))
        primary = next((e["email"] for e in emails if e.get("primary") and e.get("verified")), None)
        email = (primary or (emails[0]["email"] if emails else "")).strip()
    if not email:
        raise ValueError(f"Could not read verified email from {cfg['label']}.")
    return email, name


@app.post("/api/auth/email-otp/request")
def auth_email_otp_request(req: EmailOtpRequest, request: Request) -> Dict[str, Any]:
    if not _is_smtp_configured():
        raise HTTPException(
            status_code=503,
            detail="Passwordless Email Code requires SMTP email delivery to be configured on this server.",
        )
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:otp:{req.email.strip().lower()}"
    _check_rate_limit(rate_key)

    configured_admin = os.getenv("CAREERVISION_ADMIN_EMAIL", "").strip().lower()
    if configured_admin and req.email.strip().lower() == configured_admin:
        raise HTTPException(status_code=403, detail="Administrator accounts must sign in with password on the Admin Portal.")
    try:
        code = create_login_otp(req.email)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sent = _send_email_if_configured(
        req.email.strip().lower(),
        "CareerVision One-Time Sign-In Code",
        f"Your CareerVision sign-in code is: {code} (valid for 15 minutes).",
    )
    if not sent:
        raise HTTPException(status_code=503, detail="Failed to send email sign-in code via SMTP.")
    return {"ok": True, "email_sent": True}


@app.post("/api/auth/email-otp/verify")
def auth_email_otp_verify(req: EmailOtpVerifyRequest, request: Request) -> Dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:otp:{req.email.strip().lower()}"
    _check_rate_limit(rate_key)
    try:
        res = verify_login_otp(req.email, req.code, full_name=req.full_name)
        _clear_login_failures(rate_key)
        return res
    except PermissionError as exc:
        _record_login_failure(rate_key)
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        _record_login_failure(rate_key)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/auth/oauth/providers")
def auth_oauth_providers() -> Dict[str, Any]:
    smtp_ok = _is_smtp_configured()
    return {
        "email_otp": smtp_ok,
        "smtp_configured": smtp_ok,
        **{
            name: bool(os.getenv(cfg["client_id_env"], "").strip() and os.getenv(cfg["client_secret_env"], "").strip())
            for name, cfg in _OAUTH_PROVIDERS.items()
        },
    }


@app.get("/api/auth/oauth/{provider}/start")
def auth_oauth_start(provider: str, request: Request) -> Dict[str, str]:
    cfg = _OAUTH_PROVIDERS.get(provider.lower())
    if not cfg:
        raise HTTPException(status_code=404, detail="Unsupported sign-in provider.")
    cid = os.getenv(cfg["client_id_env"], "").strip()
    csec = os.getenv(cfg["client_secret_env"], "").strip()
    if not cid or not csec:
        raise HTTPException(
            status_code=400,
            detail=f"{cfg['label']} OAuth is not configured on this server yet. Add {cfg['client_id_env']} and {cfg['client_secret_env']} to .env, or use Email Sign-In Code.",
        )
    params = {
        "client_id": cid,
        "redirect_uri": _oauth_redirect_uri(provider.lower(), request),
        "response_type": "code",
        "scope": cfg["scope"],
        "state": _sign_oauth_state(provider.lower()),
    }
    if provider.lower() == "google":
        params["prompt"] = "select_account"
    url = f"{cfg['auth_url']}?{urllib.parse.urlencode(params)}"
    return {"url": url}


@app.get("/api/auth/oauth/{provider}/callback")
def auth_oauth_callback(
    provider: str,
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
) -> RedirectResponse:
    prov = provider.lower()
    cfg = _OAUTH_PROVIDERS.get(prov)
    if not cfg:
        return RedirectResponse("/?oauth_error=Unsupported+OAuth+provider")
    if error:
        return RedirectResponse(f"/?oauth_error={urllib.parse.quote(error)}")
    if not code or not state or not _verify_oauth_state(prov, state):
        return RedirectResponse("/?oauth_error=Invalid+or+expired+OAuth+state")

    try:
        email, full_name = _fetch_oauth_identity(prov, cfg, code, _oauth_redirect_uri(prov, request))
        configured_admin = os.getenv("CAREERVISION_ADMIN_EMAIL", "").strip().lower()
        if configured_admin and email.lower() == configured_admin:
            raise PermissionError("Administrator accounts must sign in using credentials on the Admin Portal.")
        res = login_or_create_student_identity(email=email, full_name=full_name, provider=cfg["label"])
        return RedirectResponse(f"/?oauth_token={urllib.parse.quote(res['token'])}")
    except Exception as exc:
        return RedirectResponse(f"/?oauth_error={urllib.parse.quote(str(exc))}")


@app.get("/api/auth/me")
def auth_me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {"user": user}


# --- Protected Platform Endpoints ---


@app.get("/api/bootstrap")
def bootstrap_state(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    roles = load_career_roles()
    if user.get("role") == "admin":
        return {
            "user": user,
            "profile": {"full_name": user["full_name"], "onboarding_completed": True},
            "latest_resume": None,
            "resume_history": [],
            "skill_ledger": [],
            "roles": [{"id": r["id"], "title": r["title"], "domain": r["domain"], "description": r["description"]} for r in roles],
            "recommendations": [],
            "target_gap": None,
            "recent_activity": [],
            "canonical_skills": [],
            "riasec_questions": [],
        }
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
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
def submit_onboarding_survey(req: OnboardingSurveyRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def update_profile(req: ProfileUpdateRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def submit_riasec(req: RiasecSubmitRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    result = score_riasec_responses(req.answers)
    save_riasec_scores(user["id"], result["scores"])
    return result


@app.post("/api/resume/upload")
async def upload_resume(file: UploadFile = File(...), user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    raw_bytes = await file.read(MAX_RESUME_BYTES + 1)
    if len(raw_bytes) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume exceeds the 5 MB file size limit.")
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
def get_recommendations(top_n: int = 5, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def compare_role_list(req: CompareRolesRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def role_counterfactual(role_id: str, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    ctx = _get_student_skill_context(user["id"])
    return compute_counterfactuals(
        ctx["all_skills"],
        ctx["demonstrated_skills"],
        ctx["profile"].get("interests", []),
        role_id,
        ctx["profile"].get("riasec", {}),
    )


@app.get("/api/skills/intelligence")
def skill_intelligence(role_id: Optional[str] = None, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    target_role = _resolve_role(role_id=role_id, target_title=ctx["profile"].get("target_role"))
    gap = analyze_skill_gap(ctx["all_skills"], target_role)
    graph = build_knowledge_graph(
        ctx["profile"].get("full_name") or user["full_name"],
        ctx["ledger"],
        focus_role_ids=[target_role["id"]] + [r["id"] for r in load_career_roles()[:4]],
    )
    custom_quizzes = get_all_user_skill_quizzes(uid)
    return {
        "ledger": ctx["ledger"],
        "gap": gap,
        "graph": graph,
        "llm_enabled": has_configured_llm(),
        "quizzes": get_available_quiz_topics(
            ctx["claimed_skills"],
            ctx["demonstrated_skills"],
            custom_quizzes=custom_quizzes,
        ),
    }


@app.post("/api/skills/quiz/generate")
def generate_skill_quiz(req: SkillQuizGenerateRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    skill = req.skill.strip()
    if not skill:
        raise HTTPException(status_code=400, detail="Skill name is required.")
    prev = get_user_skill_quiz(user["id"], skill)
    prev_qs = [q.get("question", "") for q in (prev or {}).get("questions", [])]
    questions, provider = generate_fresh_skill_quiz(skill, exclude_questions=prev_qs)
    if not questions:
        return {"generated": False, "provider": "", "skill": skill, "message": "Using curated question bank (configure LLM key in .env for dynamic sets)."}
    save_user_skill_quiz(user["id"], skill, questions, provider=provider)
    return {"generated": True, "provider": provider, "skill": skill, "question_count": len(questions)}


@app.post("/api/skills/quiz")
def submit_skill_quiz(req: QuizSubmitRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    custom = get_user_skill_quiz(user["id"], req.skill)
    try:
        result = grade_skill_quiz(
            req.skill,
            req.selected_indices,
            custom_questions=custom["questions"] if custom else None,
        )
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
def get_roadmap(role_id: Optional[str] = None, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def toggle_roadmap_item(req: RoadmapToggleRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    set_learning_item_completed(uid, req.role_id, req.item_title, req.completed)
    return {"ok": True, "progress": get_learning_progress(uid, req.role_id)}


@app.post("/api/interview/start")
def start_interview(req: InterviewStartRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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

    # Read past sessions from DB so every new session avoids repeating questions
    # and targets concepts the student previously missed!
    past_sessions = get_interview_sessions_history(uid, limit=25)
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

    total_planned = 5 if req.mode in ("Live Adaptive", "Assessment") else min(5, len(questions))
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
def answer_interview_turn(req: InterviewTurnRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
    max_turns = 5 if session["mode"] in ("Live Adaptive", "Assessment") else min(5, len(planned_queue) + candidate_turns)

    next_status = "active"
    summary: Dict[str, Any] = {}
    overall_score = 0.0

    if candidate_turns >= max_turns or (session["mode"] not in ("Live Adaptive", "Assessment") and not planned_queue):
        next_status = "completed"
        summary = summarize_interview_session(transcript)
        overall_score = summary["overall_score"]
    else:
        asked_in_session = [t.get("text", "") for t in transcript if t.get("sender") == "interviewer"]
        fallback_q = planned_queue[0] if planned_queue else None
        rem_queue = planned_queue[1:] if planned_queue else []

        if session["mode"] in ("Live Adaptive", "Assessment"):
            ctx = _get_student_skill_context(uid)
            next_q = build_adaptive_next_question(
                prev_question=q_obj,
                prev_eval=evaluation,
                role_title=session["role_title"],
                prev_answer=req.answer,
                student_skills=ctx["all_skills"],
                claimed_skills=ctx["claimed_skills"],
                asked_prompts=asked_in_session,
                fallback_question=fallback_q,
            )
        elif fallback_q:
            next_q = fallback_q
        else:
            next_q = build_adaptive_followup(q_obj, evaluation, session["role_title"], prev_answer=req.answer)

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
def finish_interview(req: InterviewFinishRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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
def interview_history(user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    return {
        "sessions": get_interview_sessions_history(uid, limit=15),
        "attempts": get_interview_history(uid, limit=10),
    }


def _serialize_dsa_list(problems: List[Dict[str, Any]], accepted_ids: set[str]) -> List[Dict[str, Any]]:
    return [
        {
            **{k: v for k, v in p.items() if k != "test_cases"},
            "sample_cases": [tc for tc in p["test_cases"] if not tc.get("hidden", False)],
            "total_cases": len(p["test_cases"]),
            "solved": p["id"] in accepted_ids,
            "ai_generated": bool(p.get("ai_generated", False)),
        }
        for p in problems
    ]


@app.get("/api/coding/problems")
def list_dsa_problems(user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    user_probs = get_user_dsa_problems(uid)
    base_probs = load_dsa_problems()
    # Auto-seed 1 personalized AI LeetCode challenge on a student's first Coding Arena visit
    if not user_probs and has_configured_llm():
        ctx = _get_student_skill_context(uid)
        gen = generate_llm_dsa_problem(
            difficulty="Medium",
            category="",
            student_skills=ctx["all_skills"],
            target_role=ctx["profile"].get("target_role") or "Software Engineer",
            existing_titles=[p["title"] for p in base_probs],
        )
        if gen:
            save_user_dsa_problem(uid, gen)
            user_probs = [gen]

    all_problems = user_probs + base_probs
    submissions = get_coding_submissions(uid, limit=40)
    accepted_ids = [s["problem_id"] for s in submissions if s["status"] == "Accepted"]
    recommended = recommend_next_dsa_problem(accepted_ids, user_problems=user_probs)
    return {
        "llm_enabled": has_configured_llm(),
        "problems": _serialize_dsa_list(all_problems, set(accepted_ids)),
        "recommended_problem_id": recommended["id"] if recommended else None,
        "submissions": submissions[:15],
    }


@app.post("/api/coding/generate")
def generate_dsa_problem(req: DsaGenerateRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    if not has_configured_llm():
        raise HTTPException(status_code=503, detail="Internal LLM is not configured for dynamic DSA generation.")
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    user_probs = get_user_dsa_problems(uid)
    existing_titles = [p["title"] for p in (user_probs + load_dsa_problems())]
    gen = generate_llm_dsa_problem(
        difficulty=req.difficulty,
        category=req.category,
        student_skills=ctx["all_skills"],
        target_role=ctx["profile"].get("target_role") or "Software Engineer",
        existing_titles=existing_titles,
    )
    if not gen:
        raise HTTPException(status_code=502, detail="Could not verify generated DSA test cases via sandbox. Please try again.")
    save_user_dsa_problem(uid, gen)
    return {
        "generated": True,
        "problem": _serialize_dsa_list([gen], set())[0],
    }


@app.get("/api/coding/exam-challenge")
def get_exam_dsa_challenge(role_id: Optional[str] = None, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    """Return a unique, adaptive DSA challenge for a proctored exam (generates a fresh one when LLM is active)."""
    uid = user["id"]
    ctx = _get_student_skill_context(uid)
    submissions = get_coding_submissions(uid, limit=40)
    accepted_ids = [s["problem_id"] for s in submissions if s["status"] == "Accepted"]
    solved_count = len(set(accepted_ids))
    target_diff = "Hard" if solved_count >= 5 else ("Medium" if solved_count >= 2 else "Easy")
    role_obj = _resolve_role(role_id=role_id, target_title=ctx["profile"].get("target_role"))
    user_probs = get_user_dsa_problems(uid)
    base_probs = load_dsa_problems()

    picked = None
    if has_configured_llm():
        picked = generate_llm_dsa_problem(
            difficulty=target_diff,
            category="",
            student_skills=ctx["all_skills"],
            target_role=role_obj["title"],
            existing_titles=[p["title"] for p in (user_probs + base_probs)],
        )
        if picked:
            save_user_dsa_problem(uid, picked)

    if not picked:
        picked = recommend_next_dsa_problem(accepted_ids, user_problems=user_probs, preferred_difficulty=target_diff)
    if not picked:
        raise HTTPException(status_code=404, detail="No DSA challenges available.")
    return {"problem": _serialize_dsa_list([picked], set(accepted_ids))[0]}


@app.post("/api/coding/execute")
def run_or_submit_code(req: CodingExecRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    custom_prob = get_user_dsa_problem_by_id(uid, req.problem_id)
    try:
        problem_obj = custom_prob or get_problem_by_id(req.problem_id)
        with _CODING_EXEC_SEMAPHORE:
            res = execute_dsa_code(
                problem_id=req.problem_id,
                language=req.language,
                code=req.code,
                mode=req.mode,
                assessment_mode=req.assessment_mode,
                problem_obj=problem_obj,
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
def record_proctoring(req: ProctoringEventRequest, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    uid = user["id"]
    eid = log_proctoring_event(uid, req.session_key, req.event_type, req.severity, req.details)
    events = get_proctoring_events(uid, session_key=req.session_key, limit=40)
    review_count = sum(1 for e in events if e["severity"] in ("warning", "high"))
    return {"id": eid, "events": events, "review_count": review_count}


@app.get("/api/proctoring/events")
def list_proctoring(session_key: Optional[str] = None, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    events = get_proctoring_events(user["id"], session_key=session_key, limit=50)
    review_count = sum(1 for e in events if e["severity"] in ("warning", "high"))
    return {
        "events": events,
        "review_count": review_count,
        "total_count": len(events),
    }


@app.delete("/api/proctoring/events")
def wipe_proctoring_events(session_key: Optional[str] = None, user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
    deleted = clear_proctoring_events(user["id"], session_key=session_key)
    return {"deleted": deleted, "events": [], "review_count": 0, "total_count": 0}


@app.get("/api/analytics")
def get_analytics(user: Dict[str, Any] = Depends(require_student)) -> Dict[str, Any]:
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


@app.get("/api/analytics/report.pdf")
def download_readiness_pdf(user: Dict[str, Any] = Depends(require_student)) -> Response:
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
    progress = get_learning_progress(uid, target_role["id"])
    roadmap = generate_learning_roadmap(ctx["all_skills"], target_role, progress_map=progress)
    analytics = compute_unified_analytics(
        recommendations=recs,
        skill_ledger=ctx["ledger"],
        interview_sessions=get_interview_sessions_history(uid, limit=20),
        interview_attempts=get_interview_history(uid, limit=20),
        coding_submissions=get_coding_submissions(uid, limit=30),
        proctoring_events=get_proctoring_events(uid, limit=60),
        learning_progress=progress,
    )
    pdf_bytes = generate_readiness_pdf(
        user=user,
        profile=ctx["profile"],
        analytics=analytics,
        recommendations=recs,
        skill_ledger=ctx["ledger"],
        roadmap=roadmap,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="careervision_readiness_report.pdf"'},
    )


# --- Admin Endpoints (Role-Protected) ---


@app.get("/api/admin/overview")
def admin_overview(admin: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    ov = get_admin_overview()
    quiz_path = ROOT_DIR / "data" / "skill_quizzes.json"
    quiz_summary: Dict[str, int] = {}
    if quiz_path.exists():
        with quiz_path.open("r", encoding="utf-8") as f:
            qdata = json.load(f).get("quizzes", {})
        quiz_summary = {skill: len(items) for skill, items in qdata.items()}
    dsa_probs = load_dsa_problems()
    dsa_summary = {
        "total": len(dsa_probs),
        "easy": sum(1 for p in dsa_probs if p.get("difficulty") == "Easy"),
        "medium": sum(1 for p in dsa_probs if p.get("difficulty") == "Medium"),
        "hard": sum(1 for p in dsa_probs if p.get("difficulty") == "Hard"),
    }
    return {**ov, "quiz_summary": quiz_summary, "dsa_summary": dsa_summary}


@app.put("/api/admin/users/{target_user_id}/password")
def admin_reset_user_password(
    target_user_id: int,
    req: AdminPasswordResetRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    try:
        email = admin_set_user_password(target_user_id, req.new_password, admin_user_id=admin["id"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "email": email}


@app.put("/api/admin/users/{target_user_id}/verify")
def admin_verify_user(
    target_user_id: int,
    req: AdminVerifyRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    try:
        admin_set_user_verified(target_user_id, req.verified)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "verified": req.verified}


@app.put("/api/admin/users/{target_user_id}/role")
def admin_update_role(
    target_user_id: int,
    req: AdminRoleRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    if req.role == "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin role can only be provisioned via server environment configuration.",
        )
    try:
        set_user_role(target_user_id, req.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


@app.get("/api/admin/system")
def admin_system_status(admin: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    with _METRICS_LOCK:
        lats = sorted(_LATENCY_MS)
        total_req = _TOTAL_REQUESTS
        err_5xx = _ERROR_5XX_COUNT
    p50 = round(lats[len(lats) // 2], 2) if lats else 0.0
    p95 = round(lats[min(len(lats) - 1, int(len(lats) * 0.95))], 2) if lats else 0.0
    return {
        "uptime_sec": round(time.monotonic() - _START_TIME, 1),
        "total_requests": total_req,
        "error_5xx_count": err_5xx,
        "p50_latency_ms": p50,
        "p95_latency_ms": p95,
        "database": get_db_backend_info(),
        "sandbox": get_sandbox_info(),
        "backups": list_backups(),
    }


@app.post("/api/admin/backup")
def admin_create_backup(admin: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    try:
        snap = create_backup()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Backup failed: {exc}") from exc
    return {"ok": True, "backup": snap, "backups": list_backups()}


@app.get("/api/admin/backups/{filename}")
def admin_download_backup(filename: str, admin: Dict[str, Any] = Depends(require_admin)) -> FileResponse:
    safe_name = Path(filename).name
    target = (BACKUP_DIR / safe_name).resolve()
    if target.parent != BACKUP_DIR.resolve() or not target.exists():
        raise HTTPException(status_code=404, detail="Backup file not found.")
    return FileResponse(str(target), filename=safe_name, media_type="application/octet-stream")


@app.post("/api/admin/quizzes")
def admin_add_quiz(
    req: AdminQuizQuestionRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    if len(req.options) < 2 or not (0 <= req.answer_index < len(req.options)):
        raise HTTPException(status_code=400, detail="Provide at least 2 options and a valid answer_index.")
    quiz_path = ROOT_DIR / "data" / "skill_quizzes.json"
    with quiz_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    quizzes = payload.setdefault("quizzes", {})
    quizzes.setdefault(req.skill.strip(), []).append(
        {"question": req.question.strip(), "options": [o.strip() for o in req.options], "answer_index": req.answer_index}
    )
    with quiz_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return {"ok": True, "skill": req.skill.strip(), "total_questions": len(quizzes[req.skill.strip()])}


@app.post("/api/admin/dsa-problems")
def admin_add_dsa_problem(
    req: AdminDsaProblemRequest,
    admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    dsa_path = ROOT_DIR / "data" / "dsa_problems.json"
    with dsa_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    problems = payload.setdefault("problems", [])
    if any(p["id"] == req.id for p in problems):
        raise HTTPException(status_code=400, detail=f"Problem id '{req.id}' already exists.")
    problems.append(
        {
            "id": req.id.strip(),
            "title": req.title.strip(),
            "difficulty": req.difficulty,
            "category": req.category,
            "target_time_complexity": req.target_time_complexity,
            "target_space_complexity": req.target_space_complexity,
            "description": req.description.strip(),
            "examples": [{"input": json.dumps(req.sample_args), "output": json.dumps(req.sample_expected)}],
            "hints": ["Think about time vs. space trade-offs and edge cases."],
            "function_name": req.function_name.strip(),
            "starter_code": {"python": req.python_starter, "java": req.java_starter},
            "java_method": req.java_method.strip(),
            "test_cases": [{"args": req.sample_args, "expected": req.sample_expected, "hidden": False}],
        }
    )
    with dsa_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return {"ok": True, "problem_id": req.id.strip()}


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
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
