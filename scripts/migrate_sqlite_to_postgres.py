"""
Migrate existing SQLite data (`database/careervision.db`) into live PostgreSQL (`DATABASE_URL`).

Idempotent & safe: initializes PostgreSQL schema, copies all user-scoped records preserving
primary keys, and resets PostgreSQL SERIAL sequences so future inserts never collide.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

import psycopg
from psycopg.rows import dict_row

from database.db import DB_PATH, _INITIALIZED_DBS, get_database_url, init_db, is_postgres_configured

TABLES_IN_ORDER = [
    "users",
    "auth_codes",
    "auth_sessions",
    "student_profile",
    "resume_analyses",
    "skill_evidence",
    "learning_progress",
    "interview_attempts",
    "interview_sessions",
    "coding_submissions",
    "proctoring_events",
    "user_skill_quizzes",
    "activity_log",
]

SERIAL_TABLES = [
    "users",
    "auth_codes",
    "resume_analyses",
    "interview_attempts",
    "interview_sessions",
    "coding_submissions",
    "proctoring_events",
    "activity_log",
]


def migrate(sqlite_path: Path = DB_PATH) -> dict[str, int]:
    if not is_postgres_configured():
        raise RuntimeError("DATABASE_URL is not configured for PostgreSQL in .env.")
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite source DB not found at {sqlite_path}")

    dsn = get_database_url()
    _INITIALIZED_DBS.clear()
    init_db()

    src = sqlite3.connect(str(sqlite_path))
    src.row_factory = sqlite3.Row
    counts: dict[str, int] = {}

    try:
        with psycopg.connect(dsn, row_factory=dict_row) as dst:
            with dst.cursor() as cur:
                for tbl in TABLES_IN_ORDER:
                    rows = src.execute(f"SELECT * FROM {tbl}").fetchall()
                    if not rows:
                        counts[tbl] = 0
                        continue
                    cols = list(rows[0].keys())
                    col_list = ", ".join(cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    sql = f"INSERT INTO {tbl} ({col_list}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                    for r in rows:
                        cur.execute(sql, tuple(r[c] for c in cols))
                    counts[tbl] = len(rows)

                for tbl in SERIAL_TABLES:
                    cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), (SELECT COUNT(*) > 0 FROM {tbl}))"
                    )
            dst.commit()
    finally:
        src.close()
    return counts


if __name__ == "__main__":
    summary = migrate()
    for tbl, cnt in summary.items():
        print(f"  {tbl}: {cnt} row(s)")
    print("Migration complete.")
