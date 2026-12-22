"""
Database Backup & Restore utilities for CareerVision.

Uses SQLite's native online backup API (`Connection.backup`) so live multi-user
writes never corrupt backups, or `pg_dump` when PostgreSQL `DATABASE_URL` is active.
"""

from __future__ import annotations

import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from database.db import DB_PATH, _INITIALIZED_DBS, get_database_url, is_postgres_configured

BACKUP_DIR = Path(__file__).resolve().parent / "backups"


def create_backup(
    backup_dir: Path = BACKUP_DIR,
    db_path: Path = DB_PATH,
    retain_last: int = 15,
) -> Dict[str, Any]:
    """Create a timestamped, consistent database backup and prune old snapshots."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if is_postgres_configured():
        out_file = backup_dir / f"careervision_pg_{ts}.sql"
        dsn = get_database_url()
        pg_dump_bin = shutil.which("pg_dump") or r"C:\Users\pavan\anaconda3\envs\pg_server\Library\bin\pg_dump.exe"
        proc = subprocess.run(
            [pg_dump_bin, dsn],
            capture_output=True,
            timeout=60,
        )
        if proc.returncode != 0:
            err_txt = (proc.stderr or b"").decode("utf-8", errors="replace")[:400]
            raise RuntimeError(f"pg_dump failed: {err_txt}")
        out_file.write_bytes(proc.stdout)
    else:
        if not db_path.exists():
            raise FileNotFoundError(f"Database file not found at {db_path}")
        out_file = backup_dir / f"careervision_{ts}.db"
        src = sqlite3.connect(str(db_path), timeout=30.0)
        dst = sqlite3.connect(str(out_file))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

    # Retention policy: keep newest `retain_last` snapshots
    existing = sorted(
        [p for p in backup_dir.iterdir() if p.is_file() and p.name.startswith("careervision_")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for stale in existing[retain_last:]:
        stale.unlink(missing_ok=True)

    return {
        "filename": out_file.name,
        "path": str(out_file),
        "size_bytes": out_file.stat().st_size,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def list_backups(backup_dir: Path = BACKUP_DIR) -> List[Dict[str, Any]]:
    if not backup_dir.exists():
        return []
    files = sorted(
        [p for p in backup_dir.iterdir() if p.is_file() and p.name.startswith("careervision_")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return [
        {
            "filename": f.name,
            "size_bytes": f.stat().st_size,
            "modified_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
        }
        for f in files
    ]


def restore_sqlite_backup(backup_file: Path, db_path: Path = DB_PATH) -> None:
    """Restore a SQLite backup cleanly using SQLite's online backup API."""
    if not backup_file.exists():
        raise FileNotFoundError(f"Backup not found: {backup_file}")
    src = sqlite3.connect(str(backup_file))
    dst = sqlite3.connect(str(db_path), timeout=30.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    _INITIALIZED_DBS.clear()
