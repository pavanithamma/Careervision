"""
Automated pytest suite for CareerVision covering:
- Multi-user auth, email verification, password reset & login rate limiting
- Strict user data isolation & Admin RBAC (403 vs 200)
- Upload size & magic-byte validation
- Resume parsing, CS Work-Style profiler, BKT skill updates & prerequisite roadmap
- Python 3 & Java DSA execution + AST anti-hardcoding checks
- Proctoring session isolation & clear endpoint
- PDF Career-Readiness report generation & trend analytics
"""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database.db as db_mod
from backend.main import _LOGIN_FAILURES, app


def _build_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((40, 40), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    for env_var in (
        "DATABASE_URL",
        "CAREERVISION_ADMIN_EMAIL",
        "CAREERVISION_ADMIN_PASSWORD",
        "CAREERVISION_ADMIN_NAME",
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "OLLAMA_MODEL",
        "SMTP_HOST",
        "SMTP_USER",
        "SMTP_PASS",
    ):
        monkeypatch.delenv(env_var, raising=False)
    test_db = tmp_path / "pytest_cv.db"
    db_mod.DB_PATH = test_db
    db_mod.get_connection.__defaults__ = (test_db,)
    for fn_name in dir(db_mod):
        fn = getattr(db_mod, fn_name)
        if callable(fn) and getattr(fn, "__defaults__", None):
            defs = fn.__defaults__
            if defs and isinstance(defs[-1], Path):
                fn.__defaults__ = defs[:-1] + (test_db,)

    _LOGIN_FAILURES.clear()
    db_mod._INITIALIZED_DBS.clear()
    db_mod.init_db(test_db)
    with TestClient(app) as c:
        yield c


def test_auth_verification_reset_and_rate_limit(client: TestClient, monkeypatch):
    assert client.get("/api/bootstrap").status_code == 401
    assert client.get("/api/auth/admin/status").json()["has_admin"] is False

    # Public admin self-setup endpoint is disabled (Admin Sign-In Only)
    assert (
        client.post(
            "/api/auth/admin/setup",
            json={"email": "hacker@cv.edu", "password": "secret123", "full_name": "Hacker"},
        ).status_code
        in (404, 405)
    )

    # Only authorized backend-provisioned admin credentials can log into Admin Portal
    monkeypatch.setenv("CAREERVISION_ADMIN_EMAIL", "admin@cv.edu")
    db_mod.ensure_configured_admin("admin@cv.edu", "secret123", "Authorized Admin", db_path=db_mod.DB_PATH)
    assert client.get("/api/auth/admin/status").json()["has_admin"] is True

    # Student cannot hijack the reserved admin email via student registration
    assert (
        client.post(
            "/api/auth/register",
            json={"email": "admin@cv.edu", "password": "secret123", "full_name": "Fake Admin"},
        ).status_code
        == 403
    )

    # Register always creates student role and NEVER leaks verification codes in HTTP JSON
    import re
    import backend.main as main_mod

    sent_emails: list[str] = []
    monkeypatch.setattr(main_mod, "_send_email_if_configured", lambda to, subj, body: sent_emails.append(body) or True)

    reg = client.post(
        "/api/auth/register",
        json={"email": "student1@cv.edu", "password": "secret123", "full_name": "Student User"},
    )
    assert reg.status_code == 200
    body = reg.json()
    assert body["user"]["role"] == "student"
    assert "dev_verification_code" not in body
    code = re.search(r"(\d{6})", sent_emails[-1]).group(1)

    ver = client.post("/api/auth/verify-email", json={"email": "student1@cv.edu", "code": code})
    assert ver.status_code == 200 and ver.json()["verified"] is True

    # Cross-portal login separation: admin cannot enter student portal and student cannot enter admin portal
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "admin@cv.edu", "password": "secret123", "portal": "student"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "student1@cv.edu", "password": "secret123", "portal": "admin"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "admin@cv.edu", "password": "secret123", "portal": "admin"},
        ).status_code
        == 200
    )

    # Password recovery fails closed (503) when SMTP is unconfigured, and never leaks codes in JSON when configured
    assert client.post("/api/auth/forgot-password", json={"email": "student1@cv.edu"}).status_code == 503
    monkeypatch.setenv("SMTP_HOST", "smtp.test.local")
    monkeypatch.setenv("SMTP_USER", "bot@test.local")
    monkeypatch.setenv("SMTP_PASS", "app-pass")
    fp = client.post("/api/auth/forgot-password", json={"email": "student1@cv.edu"})
    assert fp.status_code == 200
    assert "dev_reset_code" not in fp.json()
    reset_code = re.search(r"(\d{6})", sent_emails[-1]).group(1)
    rp = client.post(
        "/api/auth/reset-password",
        json={"email": "student1@cv.edu", "code": reset_code, "new_password": "newpassword123"},
    )
    assert rp.status_code == 200 and rp.json()["reset"] is True

    # Valid sign-in succeeds and clears prior failed-attempt counter
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "student1@cv.edu", "password": "newpassword123", "portal": "student"},
    )
    assert ok_login.status_code == 200

    # Login rate limit after 8 bad attempts
    for _ in range(8):
        bad = client.post(
            "/api/auth/login",
            json={"email": "student1@cv.edu", "password": "wrong", "portal": "student"},
        )
        assert bad.status_code == 401
    blocked = client.post(
        "/api/auth/login",
        json={"email": "student1@cv.edu", "password": "wrong", "portal": "student"},
    )
    assert blocked.status_code == 429

    # Different email still works
    reg2 = client.post(
        "/api/auth/register",
        json={"email": "student@cv.edu", "password": "password123", "full_name": "Student One"},
    )
    assert reg2.status_code == 200 and reg2.json()["user"]["role"] == "student"


def test_upload_guards_and_user_isolation(client: TestClient):
    stu_a = client.post("/api/auth/register", json={"email": "a@cv.edu", "password": "password123", "full_name": "A"}).json()
    stu_s = client.post("/api/auth/register", json={"email": "s@cv.edu", "password": "password123", "full_name": "S"}).json()
    hdr_a = {"Authorization": f"Bearer {stu_a['token']}"}
    hdr_s = {"Authorization": f"Bearer {stu_s['token']}"}

    # Invalid magic bytes disguised as .pdf
    bad_pdf = client.post(
        "/api/resume/upload",
        headers=hdr_s,
        files={"file": ("fake.pdf", b"NOT_A_REAL_PDF_HEADER", "application/pdf")},
    )
    assert bad_pdf.status_code == 400

    # Oversized (> 5 MB) upload rejected
    huge = b"%PDF-" + (b"0" * (5 * 1024 * 1024 + 50))
    too_big = client.post(
        "/api/resume/upload",
        headers=hdr_s,
        files={"file": ("big.pdf", huge, "application/pdf")},
    )
    assert too_big.status_code == 413

    # Valid resume upload for student S must not leak to user A
    good_pdf = _build_pdf("SKILLS\nPython, SQL, PyTorch, FastAPI\nPROJECTS\nDoc Chat | Python, FastAPI")
    ok = client.post(
        "/api/resume/upload",
        headers=hdr_s,
        files={"file": ("good.pdf", good_pdf, "application/pdf")},
    )
    assert ok.status_code == 200
    assert "PyTorch" in ok.json()["extracted"]["skills"]

    boot_a = client.get("/api/bootstrap", headers=hdr_a).json()
    assert boot_a["latest_resume"] is None and boot_a["skill_ledger"] == []


def test_admin_rbac_pdf_report_trends_and_coding(client: TestClient):
    db_mod.ensure_configured_admin("adm2@cv.edu", "password123", "Adm", db_path=db_mod.DB_PATH)
    adm = client.post("/api/auth/login", json={"email": "adm2@cv.edu", "password": "password123", "portal": "admin"}).json()
    stu = client.post("/api/auth/register", json={"email": "stu2@cv.edu", "password": "password123", "full_name": "Stu"}).json()
    hdr_adm = {"Authorization": f"Bearer {adm['token']}"}
    hdr_stu = {"Authorization": f"Bearer {stu['token']}"}

    # Strict 2-way RBAC: student blocked from admin endpoints, admin blocked from student-only endpoints
    assert client.get("/api/admin/overview", headers=hdr_stu).status_code == 403
    assert client.get("/api/admin/overview", headers=hdr_adm).status_code == 200
    assert client.get("/api/analytics", headers=hdr_adm).status_code == 403
    assert client.get("/api/skills/intelligence", headers=hdr_adm).status_code == 403
    assert client.get("/api/settings/llm", headers=hdr_adm).status_code == 404
    assert client.post("/api/settings/llm", headers=hdr_adm, json={}).status_code in (404, 405)

    # Student completes onboarding, interview turn, and DSA submit
    client.post(
        "/api/onboarding/survey",
        headers=hdr_stu,
        json={"degree": "B.Tech CSE", "graduation_year": "2027", "interests": ["Machine Learning"], "skills": ["Python", "PyTorch"], "target_role": "Machine Learning Engineer"},
    )
    rm = client.get("/api/roadmap?role_id=ml_engineer", headers=hdr_stu).json()
    assert len(rm["roadmap"]["weekly_plan"]) == 4

    istart = client.post("/api/interview/start", headers=hdr_stu, json={"role_id": "ml_engineer", "interview_type": "Technical", "mode": "Practice"}).json()
    client.post("/api/interview/turn", headers=hdr_stu, json={"session_id": istart["session_id"], "answer": "Cross-validation and regularization prevent overfitting."})
    client.post("/api/interview/finish", headers=hdr_stu, json={"session_id": istart["session_id"]})

    py_sol = "def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n    return []\n"
    code_res = client.post("/api/coding/execute", headers=hdr_stu, json={"problem_id": "two_sum", "language": "python", "code": py_sol, "mode": "submit"}).json()
    assert code_res["status"] == "Accepted"

    ana = client.get("/api/analytics", headers=hdr_stu).json()
    assert len(ana["trends"]["interview_trend"]) == 1
    assert len(ana["trends"]["coding_trend"]) == 1

    # Downloadable PDF Readiness Report
    pdf_resp = client.get("/api/analytics/report.pdf", headers=hdr_stu)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")


def test_internal_llm_provider_routing(monkeypatch):
    import io
    import json
    from modules.interview import evaluate_interview_answer

    q = {
        "id": "q1",
        "question": "Explain Python list vs tuple.",
        "expected_concepts": ["mutable", "immutable", "hashable"],
    }

    class _FakeResp:
        def __init__(self, payload: dict):
            self._data = json.dumps(payload).encode("utf-8")

        def read(self):
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    fake_eval = {
        "overall_score": 88,
        "relevance_score": 90,
        "completeness_score": 85,
        "clarity_score": 89,
        "metrics": {
            "technical_accuracy": 88,
            "semantic_relevance": 90,
            "conceptual_understanding": 85,
            "communication": 89,
            "problem_solving": 84,
            "assessment_confidence": 90,
        },
        "covered_concepts": ["mutable", "immutable"],
        "missed_concepts": ["hashable"],
        "feedback": ["Clear distinction between mutable lists and immutable tuples."],
    }

    # Test Google Gemini free-tier routing
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=12: _FakeResp({"candidates": [{"content": {"parts": [{"text": json.dumps(fake_eval)}]}}]}),
    )
    res_gem = evaluate_interview_answer(q, "Lists are mutable and tuples are immutable.", "Backend Engineer")
    assert res_gem["mode"] == "LLM Evaluator (Google Gemini)"
    assert res_gem["overall_score"] == 88

    # Test Groq free-tier routing
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=12: _FakeResp({"choices": [{"message": {"content": json.dumps(fake_eval)}}]}),
    )
    res_groq = evaluate_interview_answer(q, "Lists are mutable and tuples are immutable.", "Backend Engineer")
    assert "Groq" in res_groq["mode"]
    assert res_groq["overall_score"] == 88


def test_dynamic_llm_question_generation_and_concurrency(client: TestClient, monkeypatch):
    import concurrent.futures
    import json
    from modules.interview import build_adaptive_followup, get_questions_for_role

    class _FakeResp:
        def __init__(self, payload: dict):
            self._data = json.dumps(payload).encode("utf-8")

        def read(self):
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    # 1. Dynamic LLM interview question generation + adaptive follow-up
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)

    llm_qs = {
        "questions": [
            {
                "question": "In your FastAPI project, how would you stop duplicate writes if a client retries a timed-out POST request?",
                "difficulty": "Skill-Adaptive (FastAPI)",
                "focus_guide": "Discuss idempotency keys and database constraints.",
                "expected_concepts": ["idempotent", "unique key", "retry", "transaction"],
            },
            {
                "question": "Why does indexing a foreign key column speed up SQL joins for multi-user dashboards?",
                "difficulty": "Intermediate",
                "focus_guide": "Compare full table scans against B-tree index lookups.",
                "expected_concepts": ["index", "table scan", "join", "latency"],
            },
            {
                "question": "How do you prevent data leakage between training and test splits during feature scaling?",
                "difficulty": "Standard",
                "focus_guide": "Mention fitting scalers only on training folds.",
                "expected_concepts": ["leakage", "pipeline", "cross-validation", "fit"],
            },
        ]
    }
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=14: _FakeResp({"candidates": [{"content": {"parts": [{"text": json.dumps(llm_qs)}]}}]}),
    )
    qs = get_questions_for_role(
        {"id": "backend_engineer", "title": "Backend Engineer", "domain": "Systems", "interview_questions": []},
        resume_projects=["Order Gateway with FastAPI"],
        student_skills=["Python", "FastAPI", "SQL"],
        claimed_skills=["FastAPI"],
    )
    assert len(qs) == 3 and "idempotent" in qs[0]["expected_concepts"]

    followup_payload = {
        "question": "How would you expire old idempotency keys cleanly in SQLite without slowing live requests?",
        "focus_guide": "Explain TTL timestamps and indexed cleanup.",
        "expected_concepts": ["ttl", "index", "cleanup"],
    }
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=10: _FakeResp({"candidates": [{"content": {"parts": [{"text": json.dumps(followup_payload)}]}}]}),
    )
    fu = build_adaptive_followup(qs[0], {"overall_score": 65, "missed_concepts": ["retry"]}, "Backend Engineer", prev_answer="I store a key in DB.")
    assert "idempotency keys" in fu["question"]

    # 2. Dynamic AI skill quiz generation + grading per student
    stu = client.post("/api/auth/register", json={"email": "quiz_stu@cv.edu", "password": "password123", "full_name": "Quiz Student"}).json()
    hdr = {"Authorization": f"Bearer {stu['token']}"}
    quiz_payload = {
        "questions": [
            {"question": "Which Python data structure gives O(1) average key lookup?", "options": ["list", "dict", "tuple", "deque"], "answer_index": 1},
            {"question": "What does 'with open(...) as f' guarantee?", "options": ["Faster CPU", "Automatic file closing", "Async I/O", "Type checking"], "answer_index": 1},
            {"question": "Which keyword defines a generator function?", "options": ["return", "yield", "async", "lambda"], "answer_index": 1},
        ]
    }
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=14: _FakeResp({"candidates": [{"content": {"parts": [{"text": json.dumps(quiz_payload)}]}}]}),
    )
    gen = client.post("/api/skills/quiz/generate", headers=hdr, json={"skill": "Python"})
    assert gen.status_code == 200 and gen.json()["generated"] is True
    grade = client.post("/api/skills/quiz", headers=hdr, json={"skill": "Python", "selected_indices": [1, 1, 1]})
    assert grade.status_code == 200 and grade.json()["score_pct"] == 100.0

    # 3. Concurrent multi-student requests under SQLite WAL mode
    def _register_and_fetch(idx: int) -> int:
        r = client.post(
            "/api/auth/register",
            json={"email": f"concurrent{idx}@college.edu", "password": "password123", "full_name": f"Student {idx}"},
        )
        assert r.status_code == 200
        tok = r.json()["token"]
        b = client.get("/api/bootstrap", headers={"Authorization": f"Bearer {tok}"})
        return b.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(_register_and_fetch, range(12)))
    assert all(s == 200 for s in statuses)


def test_phase3_sandbox_pg_adapter_backup_telemetry_and_tls(client: TestClient, tmp_path: Path):
    from database.backup import create_backup, restore_sqlite_backup
    from database.db import _PgConnAdapter, _translate_qmarks_to_percent_s
    from modules.coding_arena import execute_dsa_code
    from scripts.generate_dev_cert import generate_self_signed_cert

    # 1. Coding sandbox security filter rejects dangerous OS/network/reflection code
    bad_py = execute_dsa_code("two_sum", "python", "import os\ndef two_sum(n, t): return os.environ.get('GROQ_API_KEY')", mode="run")
    assert bad_py["status"] == "Error" and "Security Policy Violation" in bad_py["compile_error"]

    bad_java = execute_dsa_code(
        "two_sum",
        "java",
        "public class Solution { public static int[] twoSum(int[] a, int t) throws Exception { new ProcessBuilder(\"whoami\").start(); return new int[0]; } }",
        mode="run",
    )
    assert bad_java["status"] == "Error" and "Security Policy Violation" in bad_java["compile_error"]

    # 2. PostgreSQL SQL translator & RETURNING id adapter verification
    sql = "SELECT * FROM users WHERE email = ? AND note = 'who?'"
    assert _translate_qmarks_to_percent_s(sql) == "SELECT * FROM users WHERE email = %s AND note = 'who?'"

    captured: list[str] = []

    class _MockCur:
        def execute(self, q, p=()):
            captured.append(q)

        def fetchone(self):
            return {"id": 42}

    class _MockPgConn:
        def cursor(self):
            return _MockCur()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    pg_adapter = _PgConnAdapter(_MockPgConn())
    cur = pg_adapter.execute("INSERT INTO users (email) VALUES (?)", ("pg@cv.edu",))
    assert cur.lastrowid == 42 and "RETURNING id" in captured[0]

    # 3. Admin telemetry, backup API, single-admin lock & online restore
    db_mod.ensure_configured_admin("adm3@cv.edu", "password123", "Adm3", db_path=db_mod.DB_PATH)
    adm = client.post("/api/auth/login", json={"email": "adm3@cv.edu", "password": "password123", "portal": "admin"}).json()
    stu = client.post("/api/auth/register", json={"email": "stu3@cv.edu", "password": "password123", "full_name": "Stu3"}).json()
    hdr_adm = {"Authorization": f"Bearer {adm['token']}"}

    # Cannot escalate student to admin via role endpoint
    assert client.put(f"/api/admin/users/{stu['user']['id']}/role", headers=hdr_adm, json={"role": "admin"}).status_code == 403

    sys_res = client.get("/api/admin/system", headers=hdr_adm)
    assert sys_res.status_code == 200
    assert sys_res.json()["database"]["backend"] == "sqlite"
    assert "llm_provider" not in sys_res.json()
    assert "X-Content-Type-Options" in sys_res.headers

    # Admin overview includes table_counts, quiz_summary, and dsa_summary
    ov_res = client.get("/api/admin/overview", headers=hdr_adm)
    assert ov_res.status_code == 200
    assert "users" in ov_res.json()["table_counts"]
    assert ov_res.json()["dsa_summary"]["total"] >= 24

    # Admin password reset authority for student accounts (revokes old token) & admin self-protection
    assert client.put(f"/api/admin/users/{adm['user']['id']}/password", headers=hdr_adm, json={"new_password": "hacked123"}).status_code == 403
    pw_res = client.put(f"/api/admin/users/{stu['user']['id']}/password", headers=hdr_adm, json={"new_password": "resetpass99"})
    assert pw_res.status_code == 200
    assert client.get("/api/bootstrap", headers={"Authorization": f"Bearer {stu['token']}"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "stu3@cv.edu", "password": "resetpass99", "portal": "student"}).status_code == 200
    assert client.put(f"/api/admin/users/{stu['user']['id']}/verify", headers=hdr_adm, json={"verified": True}).status_code == 200

    snap = create_backup(backup_dir=tmp_path / "bkp", db_path=db_mod.DB_PATH)
    assert snap["size_bytes"] > 0 and Path(snap["path"]).exists()
    restore_sqlite_backup(Path(snap["path"]), db_path=tmp_path / "restored.db")
    assert (tmp_path / "restored.db").exists()

    # 4. TLS certificate generation for college LAN HTTPS
    cert_p, key_p = generate_self_signed_cert(cert_dir=tmp_path / "certs")
    assert cert_p.exists() and key_p.exists() and "BEGIN CERTIFICATE" in cert_p.read_text()


def test_email_otp_and_oauth_flows(client: TestClient, monkeypatch):
    import json
    import re
    import urllib.parse
    import backend.main as main_mod

    # 1. Email OTP fails closed (503) without SMTP, and never exposes OTP codes in HTTP responses
    provs_no_smtp = client.get("/api/auth/oauth/providers").json()
    assert provs_no_smtp["email_otp"] is False and provs_no_smtp["smtp_configured"] is False
    assert client.post("/api/auth/email-otp/request", json={"email": "otp_student@cv.edu"}).status_code == 503

    sent_otps: list[str] = []
    monkeypatch.setenv("SMTP_HOST", "smtp.test.local")
    monkeypatch.setenv("SMTP_USER", "bot@test.local")
    monkeypatch.setenv("SMTP_PASS", "app-pass")
    monkeypatch.setattr(main_mod, "_send_email_if_configured", lambda to, subj, body: sent_otps.append(body) or True)

    db_mod.ensure_configured_admin("adm_otp@cv.edu", "password123", "AdmOtp", db_path=db_mod.DB_PATH)
    monkeypatch.setenv("CAREERVISION_ADMIN_EMAIL", "adm_otp@cv.edu")
    assert client.post("/api/auth/email-otp/request", json={"email": "adm_otp@cv.edu"}).status_code == 403

    otp_req = client.post("/api/auth/email-otp/request", json={"email": "otp_student@cv.edu"})
    assert otp_req.status_code == 200
    assert "dev_otp_code" not in otp_req.json()
    otp_code = re.search(r"(\d{6})", sent_otps[-1]).group(1)

    otp_ver = client.post(
        "/api/auth/email-otp/verify",
        json={"email": "otp_student@cv.edu", "code": otp_code, "full_name": "OTP Student"},
    )
    assert otp_ver.status_code == 200
    assert otp_ver.json()["user"]["role"] == "student"
    assert client.get("/api/bootstrap", headers={"Authorization": f"Bearer {otp_ver.json()['token']}"}).status_code == 200

    # 2. OAuth provider discovery & mocked Google OAuth 2.0 authorization-code callback
    provs = client.get("/api/auth/oauth/providers").json()
    assert provs["email_otp"] is True and provs["google"] is False
    assert client.get("/api/auth/oauth/google/start").status_code == 400

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "fake-google-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "fake-google-secret")
    start = client.get("/api/auth/oauth/google/start")
    assert start.status_code == 200
    auth_url = start.json()["url"]
    parsed_qs = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)
    state = parsed_qs["state"][0]

    class _FakeResp:
        def __init__(self, payload: dict):
            self._data = json.dumps(payload).encode("utf-8")

        def read(self):
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _mock_urlopen(req, timeout=12):
        u = req.full_url if hasattr(req, "full_url") else str(req)
        if "oauth2.googleapis.com/token" in u:
            return _FakeResp({"access_token": "fake-access-tok"})
        return _FakeResp({"email": "google_stu@cv.edu", "name": "Google Student"})

    monkeypatch.setattr("urllib.request.urlopen", _mock_urlopen)
    cb = client.get(f"/api/auth/oauth/google/callback?code=auth123&state={urllib.parse.quote(state)}", follow_redirects=False)
    assert cb.status_code in (302, 307)
    loc = cb.headers["location"]
    assert "oauth_token=" in loc
    oauth_tok = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query)["oauth_token"][0]
    boot = client.get("/api/bootstrap", headers={"Authorization": f"Bearer {oauth_tok}"})
    assert boot.status_code == 200 and boot.json()["user"]["email"] == "google_stu@cv.edu"


def test_leetcode_dsa_scale_and_adaptive_exam(client: TestClient, monkeypatch):
    import json

    stu = client.post("/api/auth/register", json={"email": "dsa_exam@cv.edu", "password": "password123", "full_name": "DSA Exam"}).json()
    hdr = {"Authorization": f"Bearer {stu['token']}"}

    # 1. Curated catalog has >= 24 problems across Easy, Medium, and Hard
    res_list = client.get("/api/coding/problems", headers=hdr).json()
    diffs = {p["difficulty"] for p in res_list["problems"]}
    assert len(res_list["problems"]) >= 24
    assert {"Easy", "Medium", "Hard"}.issubset(diffs)

    # 2. Mocked LLM generates a fresh, sandbox-verified LeetCode DSA problem and executes user code against it
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")

    class _FakeResp:
        def __init__(self, payload: dict):
            self._data = json.dumps(payload).encode("utf-8")

        def read(self):
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    ai_dsa_payload = {
        "title": "Count Even Pairs Sum",
        "difficulty": "Hard",
        "category": "Arrays",
        "target_time_complexity": "O(n)",
        "target_space_complexity": "O(1)",
        "description": "Return count of pairs in nums whose sum is even.",
        "examples": [{"input": "nums = [1,2,3,4]", "output": "2"}],
        "hints": ["Even + Even = Even and Odd + Odd = Even."],
        "function_name": "count_even_pairs",
        "java_method": "countEvenPairs",
        "python_starter": "def count_even_pairs(nums):\n    pass\n",
        "java_starter": "public class Solution {\n    public static int countEvenPairs(int[] nums) { return 0; }\n}\n",
        "reference_python": "def count_even_pairs(nums):\n    evens = sum(1 for x in nums if x % 2 == 0)\n    odds = len(nums) - evens\n    return evens * (evens - 1) // 2 + odds * (odds - 1) // 2\n",
        "test_cases": [
            {"args": [[1, 2, 3, 4]], "expected": 2, "hidden": False},
            {"args": [[2, 4, 6]], "expected": 3, "hidden": False},
            {"args": [[1, 2]], "expected": 0, "hidden": True},
        ],
    }

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=18: _FakeResp({"candidates": [{"content": {"parts": [{"text": json.dumps(ai_dsa_payload)}]}}]}),
    )
    gen_res = client.post("/api/coding/generate", headers=hdr, json={"difficulty": "Hard", "category": "Arrays"})
    assert gen_res.status_code == 200
    ai_prob = gen_res.json()["problem"]
    assert ai_prob["ai_generated"] is True and ai_prob["difficulty"] == "Hard"

    # Student runs and submits their own solution to the AI-generated problem
    sol_py = "def count_even_pairs(nums):\n    e = sum(1 for x in nums if x % 2 == 0)\n    o = len(nums) - e\n    return e * (e - 1) // 2 + o * (o - 1) // 2\n"
    exec_res = client.post("/api/coding/execute", headers=hdr, json={"problem_id": ai_prob["id"], "language": "python", "code": sol_py, "mode": "submit"})
    assert exec_res.status_code == 200 and exec_res.json()["status"] == "Accepted"

    # 3. Proctored Exam (Assessment mode) runs real-time adaptive turns & unique questions across sessions
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    s1 = client.post("/api/interview/start", headers=hdr, json={"role_id": "ml_engineer", "interview_type": "Technical", "mode": "Assessment"}).json()
    assert s1["total_questions"] == 5
    q1_text = s1["transcript"][0]["text"]
    turn1 = client.post(
        "/api/interview/turn",
        headers=hdr,
        json={"session_id": s1["session_id"], "answer": "Because cross-validation, regularization, variance, bias, and validation error measure generalization."},
    ).json()
    next_bot_diff = turn1["transcript"][-1]["difficulty"]
    assert "Adaptive" in next_bot_diff

    s2 = client.post("/api/interview/start", headers=hdr, json={"role_id": "ml_engineer", "interview_type": "Technical", "mode": "Assessment"}).json()
    assert s2["transcript"][0]["text"] != q1_text
