"""
SQLite persistence layer for CareerVision with multi-user authentication.

Every user has isolated profile, RIASEC scores, resume analyses, claimed/verified
skill evidence, learning progress, interview sessions, coding submissions,
proctoring events, and activity logs. No fake or duplicate mock data is seeded.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

DB_PATH = Path(__file__).resolve().parent / "careervision.db"


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection that commits/rolls back and closes cleanly."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return digest.hex(), salt.hex()


def _verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    candidate, _ = _hash_password(password, salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


def init_db(db_path: Path = DB_PATH) -> None:
    """
    Initialize multi-user CareerVision schema.
    If an older single-user prototype database exists without `users`,
    migrate/reset cleanly so all records are strictly user-scoped.
    """
    with get_connection(db_path) as conn:
        existing_tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "student_profile" in existing_tables and "users" not in existing_tables:
            # Drop legacy single-user tables from early prototype
            for tbl in (
                "student_profile",
                "resume_analyses",
                "skill_evidence",
                "learning_progress",
                "interview_attempts",
                "interview_sessions",
                "coding_submissions",
                "proctoring_events",
                "activity_log",
            ):
                conn.execute(f"DROP TABLE IF EXISTS {tbl}")

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS student_profile (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT NOT NULL,
                degree TEXT NOT NULL DEFAULT '',
                graduation_year TEXT NOT NULL DEFAULT '',
                interests_json TEXT NOT NULL DEFAULT '[]',
                target_role TEXT NOT NULL DEFAULT '',
                riasec_json TEXT NOT NULL DEFAULT '{}',
                onboarding_completed INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS resume_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                word_count INTEGER NOT NULL DEFAULT 0,
                raw_text TEXT NOT NULL,
                extracted_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS skill_evidence (
                user_id INTEGER NOT NULL,
                skill_name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Claimed',
                proficiency TEXT NOT NULL DEFAULT 'Beginner',
                confidence REAL NOT NULL DEFAULT 0.45,
                sources_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, skill_name),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS learning_progress (
                user_id INTEGER NOT NULL,
                role_id TEXT NOT NULL,
                item_title TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, role_id, item_title),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS interview_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role_title TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                overall_score REAL NOT NULL,
                evaluation_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS interview_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role_title TEXT NOT NULL,
                interview_type TEXT NOT NULL,
                mode TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                transcript_json TEXT NOT NULL DEFAULT '[]',
                summary_json TEXT NOT NULL DEFAULT '{}',
                overall_score REAL NOT NULL DEFAULT 0.0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS coding_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                problem_id TEXT NOT NULL,
                problem_title TEXT NOT NULL,
                language TEXT NOT NULL,
                code TEXT NOT NULL,
                status TEXT NOT NULL,
                passed_count INTEGER NOT NULL,
                total_count INTEGER NOT NULL,
                runtime_ms REAL NOT NULL DEFAULT 0.0,
                feedback_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS proctoring_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_key TEXT NOT NULL,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'info',
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(student_profile)").fetchall()]
        if "onboarding_completed" not in cols:
            conn.execute("ALTER TABLE student_profile ADD COLUMN onboarding_completed INTEGER NOT NULL DEFAULT 0")


# --- Authentication ---


def register_user(
    email: str,
    password: str,
    full_name: str,
    degree: str = "",
    graduation_year: str = "",
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    init_db(db_path)
    norm_email = email.strip().lower()
    clean_name = full_name.strip()
    if not norm_email or "@" not in norm_email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    if not clean_name:
        raise ValueError("Full name is required.")

    pw_hash, salt = _hash_password(password)
    now = _utc_now()

    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing is not None:
            raise ValueError("An account with this email already exists. Please sign in.")

        cur = conn.execute(
            "INSERT INTO users (email, full_name, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
            (norm_email, clean_name, pw_hash, salt, now),
        )
        user_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO student_profile (user_id, full_name, degree, graduation_year, interests_json, target_role, riasec_json, updated_at)
            VALUES (?, ?, ?, ?, '[]', '', '{}', ?)
            """,
            (user_id, clean_name, degree.strip(), graduation_year.strip(), now),
        )
        token = _create_session_row(conn, user_id)

    log_activity(user_id, "Account Created", f"Registered {norm_email}", db_path=db_path)
    return {"token": token, "user": {"id": user_id, "email": norm_email, "full_name": clean_name}}


def authenticate_user(email: str, password: str, db_path: Path = DB_PATH) -> Dict[str, Any]:
    init_db(db_path)
    norm_email = email.strip().lower()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
        if row is None or not _verify_password(password, row["password_hash"], row["salt"]):
            raise ValueError("Invalid email or password.")
        token = _create_session_row(conn, int(row["id"]))
        user = {"id": int(row["id"]), "email": row["email"], "full_name": row["full_name"]}

    log_activity(user["id"], "Signed In", f"Authenticated session for {norm_email}", db_path=db_path)
    return {"token": token, "user": user}


def _create_session_row(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = (now + timedelta(days=7)).isoformat()
    conn.execute(
        "INSERT INTO auth_sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (token, user_id, expires, now.isoformat()),
    )
    return token


def get_user_by_token(token: str, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.full_name, s.expires_at
            FROM auth_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if row is None:
            return None
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            return None
        return {"id": int(row["id"]), "email": row["email"], "full_name": row["full_name"]}


def revoke_session_token(token: str, db_path: Path = DB_PATH) -> None:
    if not token:
        return
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))


# --- User-Scoped Student Profile & RIASEC ---


def get_student_profile(user_id: int, db_path: Path = DB_PATH) -> Dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM student_profile WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return {"full_name": "", "degree": "", "graduation_year": "", "interests": [], "target_role": "", "riasec": {}, "updated_at": ""}
    return {
        "full_name": row["full_name"],
        "degree": row["degree"],
        "graduation_year": row["graduation_year"],
        "interests": json.loads(row["interests_json"] or "[]"),
        "target_role": row["target_role"],
        "riasec": json.loads(row["riasec_json"] or "{}"),
        "onboarding_completed": bool(row["onboarding_completed"]) if "onboarding_completed" in row.keys() else False,
        "updated_at": row["updated_at"],
    }


def save_student_profile(
    user_id: int,
    full_name: str,
    degree: str,
    graduation_year: str,
    interests: List[str],
    target_role: str = "",
    riasec: Optional[Dict[str, float]] = None,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    existing = get_student_profile(user_id, db_path)
    riasec_val = riasec if riasec is not None else existing.get("riasec", {})
    clean_interests = list(dict.fromkeys(i.strip() for i in interests if i.strip()))
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE student_profile
            SET full_name = ?, degree = ?, graduation_year = ?, interests_json = ?, target_role = ?, riasec_json = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                full_name.strip() or existing.get("full_name", "Student"),
                degree.strip(),
                graduation_year.strip(),
                json.dumps(clean_interests),
                target_role.strip(),
                json.dumps(riasec_val),
                now,
                user_id,
            ),
        )
        conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name.strip() or existing.get("full_name", "Student"), user_id))
    log_activity(user_id, "Profile Updated", f"Target role: {target_role.strip() or 'Unset'}", db_path=db_path)


def save_onboarding_survey(
    user_id: int,
    degree: str,
    graduation_year: str,
    interests: List[str],
    skills: List[str],
    target_role: str = "",
    db_path: Path = DB_PATH,
) -> None:
    """Persist onboarding survey for students who do not have a resume yet."""
    init_db(db_path)
    clean_interests = list(dict.fromkeys(i.strip() for i in interests if i.strip()))
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE student_profile
            SET degree = ?, graduation_year = ?, interests_json = ?, target_role = ?, onboarding_completed = 1, updated_at = ?
            WHERE user_id = ?
            """,
            (degree.strip(), graduation_year.strip(), json.dumps(clean_interests), target_role.strip(), now, user_id),
        )
    for sk in skills:
        upsert_skill_evidence(
            user_id=user_id,
            skill_name=sk,
            status="Claimed",
            proficiency="Beginner",
            confidence=0.40,
            source="Onboarding Survey",
            db_path=db_path,
        )
    log_activity(user_id, "Onboarding Survey", f"Added {len(skills)} initial skills & {len(clean_interests)} interests", db_path=db_path)


def mark_onboarding_complete(user_id: int, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE student_profile SET onboarding_completed = 1, updated_at = ? WHERE user_id = ?",
            (_utc_now(), user_id),
        )


def save_riasec_scores(user_id: int, scores: Dict[str, float], db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE student_profile SET riasec_json = ?, updated_at = ? WHERE user_id = ?",
            (json.dumps(scores), _utc_now(), user_id),
        )
    top_dim = max(scores.items(), key=lambda kv: kv[1])[0] if scores else "N/A"
    log_activity(user_id, "RIASEC Completed", f"Primary dimension: {top_dim}", db_path=db_path)


# --- User-Scoped Resume Analyses ---


def save_resume_analysis(
    user_id: int,
    filename: str,
    file_type: str,
    word_count: int,
    raw_text: str,
    extracted_data: Dict[str, Any],
    db_path: Path = DB_PATH,
) -> int:
    init_db(db_path)
    now = _utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO resume_analyses (user_id, filename, file_type, word_count, raw_text, extracted_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, filename, file_type, word_count, raw_text, json.dumps(extracted_data), now),
        )
        analysis_id = int(cur.lastrowid)

    for skill in extracted_data.get("skills", []):
        upsert_skill_evidence(
            user_id=user_id,
            skill_name=skill,
            status="Claimed",
            proficiency="Beginner",
            confidence=0.45,
            source=f"Resume ({filename})",
            db_path=db_path,
        )

    skill_count = len(extracted_data.get("skills", []))
    log_activity(
        user_id,
        "Resume Analyzed",
        f"Parsed {filename} ({file_type.upper()}, {word_count} words, {skill_count} skills)",
        db_path=db_path,
    )
    return analysis_id


def get_latest_resume_analysis(user_id: int, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM resume_analyses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "filename": row["filename"],
        "file_type": row["file_type"],
        "word_count": row["word_count"],
        "raw_text": row["raw_text"],
        "extracted": json.loads(row["extracted_json"]),
        "created_at": row["created_at"],
    }


def get_resume_history(user_id: int, limit: int = 10, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, filename, file_type, word_count, extracted_json, created_at FROM resume_analyses WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    results = []
    for row in rows:
        extracted = json.loads(row["extracted_json"])
        results.append(
            {
                "id": row["id"],
                "filename": row["filename"],
                "file_type": row["file_type"],
                "word_count": row["word_count"],
                "skill_count": len(extracted.get("skills", [])),
                "created_at": row["created_at"],
            }
        )
    return results


# --- User-Scoped Skill Evidence ---


def upsert_skill_evidence(
    user_id: int,
    skill_name: str,
    status: str,
    proficiency: str,
    confidence: float,
    source: str,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    rank = {"Claimed": 1, "In Progress": 2, "Demonstrated": 3}
    prof_rank = {"Beginner": 1, "Intermediate": 2, "Advanced": 3}
    now = _utc_now()

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM skill_evidence WHERE user_id = ? AND skill_name = ?",
            (user_id, skill_name),
        ).fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO skill_evidence (user_id, skill_name, status, proficiency, confidence, sources_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, skill_name, status, proficiency, confidence, json.dumps([source]), now),
            )
        else:
            existing_sources = json.loads(row["sources_json"] or "[]")
            if source not in existing_sources:
                existing_sources.append(source)
            new_status = status if rank.get(status, 0) >= rank.get(row["status"], 0) else row["status"]
            new_prof = (
                proficiency
                if prof_rank.get(proficiency, 0) >= prof_rank.get(row["proficiency"], 0)
                else row["proficiency"]
            )
            new_conf = max(float(row["confidence"]), float(confidence))
            conn.execute(
                """
                UPDATE skill_evidence
                SET status = ?, proficiency = ?, confidence = ?, sources_json = ?, updated_at = ?
                WHERE user_id = ? AND skill_name = ?
                """,
                (new_status, new_prof, new_conf, json.dumps(existing_sources), now, user_id, skill_name),
            )


def update_skill_evidence_bkt(
    user_id: int,
    skill_name: str,
    score_pct: float,
    source: str,
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    """
    Closed-loop Bayesian/EMA-style skill confidence update after an interview or assessment.
    - Strong performance (>= 72%) upgrades to Demonstrated and increases confidence.
    - Weak performance (< 50%) decays confidence and marks 'In Progress' for roadmap remediation.
    """
    init_db(db_path)
    now = _utc_now()
    obs = max(0.05, min(0.98, score_pct / 100.0))

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM skill_evidence WHERE user_id = ? AND skill_name = ?",
            (user_id, skill_name),
        ).fetchone()
        prior_conf = float(row["confidence"]) if row else 0.45
        sources = json.loads(row["sources_json"] or "[]") if row else []
        if source not in sources:
            sources.append(source)

        # Weighted evidence update (60% new observed assessment, 40% prior)
        new_conf = round(max(0.15, min(0.95, 0.40 * prior_conf + 0.60 * obs)), 3)
        if score_pct >= 85:
            new_status, new_prof = "Demonstrated", "Advanced"
        elif score_pct >= 72:
            new_status, new_prof = "Demonstrated", "Intermediate"
        elif score_pct < 50:
            new_status, new_prof = "In Progress", "Beginner"
        else:
            new_status = row["status"] if row else "In Progress"
            new_prof = row["proficiency"] if row else "Beginner"

        if row is None:
            conn.execute(
                """
                INSERT INTO skill_evidence (user_id, skill_name, status, proficiency, confidence, sources_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, skill_name, new_status, new_prof, new_conf, json.dumps(sources), now),
            )
        else:
            conn.execute(
                """
                UPDATE skill_evidence
                SET status = ?, proficiency = ?, confidence = ?, sources_json = ?, updated_at = ?
                WHERE user_id = ? AND skill_name = ?
                """,
                (new_status, new_prof, new_conf, json.dumps(sources), now, user_id, skill_name),
            )

    if score_pct < 50:
        log_activity(user_id, "Remediation Triggered", f"{skill_name} marked In Progress ({score_pct:.0f}/100)", db_path=db_path)
    return {"skill": skill_name, "status": new_status, "proficiency": new_prof, "confidence": round(new_conf * 100.0, 1)}


def get_all_skill_evidence(user_id: int, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM skill_evidence WHERE user_id = ? ORDER BY confidence DESC, skill_name ASC",
            (user_id,),
        ).fetchall()
    return [
        {
            "skill_name": r["skill_name"],
            "status": r["status"],
            "proficiency": r["proficiency"],
            "confidence": round(float(r["confidence"]) * 100.0, 1),
            "sources": json.loads(r["sources_json"] or "[]"),
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


# --- Learning Progress ---


def set_learning_item_completed(
    user_id: int,
    role_id: str,
    item_title: str,
    completed: bool,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO learning_progress (user_id, role_id, item_title, completed, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, role_id, item_title) DO UPDATE SET completed = excluded.completed, updated_at = excluded.updated_at
            """,
            (user_id, role_id, item_title, 1 if completed else 0, now),
        )
    if completed:
        log_activity(user_id, "Learning Milestone", f"Completed '{item_title}'", db_path=db_path)


def get_learning_progress(user_id: int, role_id: str, db_path: Path = DB_PATH) -> Dict[str, bool]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT item_title, completed FROM learning_progress WHERE user_id = ? AND role_id = ?",
            (user_id, role_id),
        ).fetchall()
    return {r["item_title"]: bool(r["completed"]) for r in rows}


# --- Interview Sessions ---


def create_interview_session(
    user_id: int,
    role_title: str,
    interview_type: str,
    mode: str,
    initial_transcript: List[Dict[str, Any]],
    db_path: Path = DB_PATH,
) -> int:
    init_db(db_path)
    now = _utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO interview_sessions (user_id, role_title, interview_type, mode, status, transcript_json, summary_json, overall_score, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', ?, '{}', 0.0, ?, ?)
            """,
            (user_id, role_title, interview_type, mode, json.dumps(initial_transcript), now, now),
        )
        sid = int(cur.lastrowid)
    log_activity(user_id, "Interview Started", f"{interview_type} ({mode}) for {role_title}", db_path=db_path)
    return sid


def get_interview_session(user_id: int, session_id: int, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM interview_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "role_title": row["role_title"],
        "interview_type": row["interview_type"],
        "mode": row["mode"],
        "status": row["status"],
        "transcript": json.loads(row["transcript_json"] or "[]"),
        "summary": json.loads(row["summary_json"] or "{}"),
        "overall_score": float(row["overall_score"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def update_interview_session(
    user_id: int,
    session_id: int,
    transcript: List[Dict[str, Any]],
    status: str = "active",
    summary: Optional[Dict[str, Any]] = None,
    overall_score: float = 0.0,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE interview_sessions
            SET transcript_json = ?, status = ?, summary_json = ?, overall_score = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                json.dumps(transcript),
                status,
                json.dumps(summary or {}),
                overall_score,
                _utc_now(),
                session_id,
                user_id,
            ),
        )
    if status == "completed":
        log_activity(user_id, "Interview Completed", f"Session #{session_id} scored {overall_score:.1f}/100", db_path=db_path)


def get_interview_sessions_history(user_id: int, limit: int = 15, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM interview_sessions WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "role_title": r["role_title"],
            "interview_type": r["interview_type"],
            "mode": r["mode"],
            "status": r["status"],
            "overall_score": float(r["overall_score"]),
            "summary": json.loads(r["summary_json"] or "{}"),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_interview_history(user_id: int, limit: int = 10, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM interview_attempts WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "role_title": row["role_title"],
            "question": row["question"],
            "answer": row["answer"],
            "overall_score": row["overall_score"],
            "evaluation": json.loads(row["evaluation_json"]),
            "created_at": row["created_at"],
        }
        for row in rows
    ]


# --- Coding Submissions ---


def save_coding_submission(
    user_id: int,
    problem_id: str,
    problem_title: str,
    language: str,
    code: str,
    status: str,
    passed_count: int,
    total_count: int,
    runtime_ms: float,
    feedback: Dict[str, Any],
    db_path: Path = DB_PATH,
) -> int:
    init_db(db_path)
    now = _utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO coding_submissions (user_id, problem_id, problem_title, language, code, status, passed_count, total_count, runtime_ms, feedback_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                problem_id,
                problem_title,
                language,
                code,
                status,
                passed_count,
                total_count,
                runtime_ms,
                json.dumps(feedback),
                now,
            ),
        )
        sub_id = int(cur.lastrowid)
    if status == "Accepted":
        upsert_skill_evidence(user_id, "Data Structures", "Demonstrated", "Intermediate", 0.85, f"DSA: {problem_title}", db_path=db_path)
        upsert_skill_evidence(user_id, "Algorithms", "Demonstrated", "Intermediate", 0.85, f"DSA: {problem_title}", db_path=db_path)
        lang_skill = "Python" if language == "python" else "Java"
        upsert_skill_evidence(user_id, lang_skill, "Demonstrated", "Intermediate", 0.85, f"DSA: {problem_title}", db_path=db_path)
    log_activity(
        user_id,
        "DSA Submission",
        f"{problem_title} ({language.upper()}): {status} ({passed_count}/{total_count})",
        db_path=db_path,
    )
    return sub_id


def get_coding_submissions(user_id: int, limit: int = 20, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM coding_submissions WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "problem_id": r["problem_id"],
            "problem_title": r["problem_title"],
            "language": r["language"],
            "code": r["code"],
            "status": r["status"],
            "passed_count": r["passed_count"],
            "total_count": r["total_count"],
            "runtime_ms": round(float(r["runtime_ms"]), 2),
            "feedback": json.loads(r["feedback_json"] or "{}"),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


# --- Proctoring & Activity ---


def log_proctoring_event(
    user_id: int,
    session_key: str,
    event_type: str,
    severity: str,
    details: str,
    db_path: Path = DB_PATH,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO proctoring_events (user_id, session_key, event_type, severity, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, session_key, event_type, severity, details, _utc_now()),
        )
        return int(cur.lastrowid)


def get_proctoring_events(
    user_id: int,
    session_key: Optional[str] = None,
    limit: int = 50,
    db_path: Path = DB_PATH,
) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if session_key:
            rows = conn.execute(
                "SELECT * FROM proctoring_events WHERE user_id = ? AND session_key = ? ORDER BY id DESC LIMIT ?",
                (user_id, session_key, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM proctoring_events WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
    return [dict(r) for r in rows]


def clear_proctoring_events(
    user_id: int,
    session_key: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if session_key:
            cur = conn.execute(
                "DELETE FROM proctoring_events WHERE user_id = ? AND session_key = ?",
                (user_id, session_key),
            )
        else:
            cur = conn.execute("DELETE FROM proctoring_events WHERE user_id = ?", (user_id,))
        return cur.rowcount


def log_activity(user_id: int, action: str, details: str, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO activity_log (user_id, action, details, created_at) VALUES (?, ?, ?, ?)",
            (user_id, action, details, _utc_now()),
        )


def get_recent_activity(user_id: int, limit: int = 12, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT action, details, created_at FROM activity_log WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]
