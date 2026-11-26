"""
CareerOS – Database Connection Factory & CRUD Helpers

Provides:
    • get_db()       – returns a thread-local SQLite connection
    • init_db()      – runs schema.sql to bootstrap tables
    • CRUD helpers   – for every table defined in the schema
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

import config

# ---------------------------------------------------------------------------
# Thread-local storage for connections
# ---------------------------------------------------------------------------
_local = threading.local()


def get_db() -> sqlite3.Connection:
    """Return a thread-local SQLite connection (creates one if needed)."""
    conn = getattr(_local, "connection", None)
    if conn is None:
        os.makedirs(os.path.dirname(config.DATABASE_PATH), exist_ok=True)
        conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        _local.connection = conn
    return conn


def close_db() -> None:
    """Close the thread-local connection if open."""
    conn = getattr(_local, "connection", None)
    if conn is not None:
        conn.close()
        _local.connection = None


@contextmanager
def get_db_context():
    """Context manager that yields a connection and commits on success."""
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_db() -> None:
    """Execute schema.sql to create all tables (idempotent)."""
    with open(config.SCHEMA_PATH, "r", encoding="utf-8") as fh:
        schema_sql = fh.read()
    conn = get_db()
    conn.executescript(schema_sql)
    conn.commit()


def _row_to_dict(row: sqlite3.Row | None) -> Optional[Dict[str, Any]]:
    """Convert a sqlite3.Row to a plain dict (or None)."""
    if row is None:
        return None
    return dict(row)


def _rows_to_list(rows: list) -> List[Dict[str, Any]]:
    """Convert a list of sqlite3.Row objects to a list of dicts."""
    return [dict(r) for r in rows]


# =========================================================================
# user_profile CRUD
# =========================================================================

def upsert_profile(data: Dict[str, Any]) -> int:
    """Insert or update the single user profile row. Returns the profile id."""
    conn = get_db()
    # Serialize list fields to JSON
    skills = json.dumps(data.get("skills", []))
    target_roles = json.dumps(data.get("target_roles", []))
    education_json = json.dumps(data.get("education", []))

    existing = conn.execute("SELECT id FROM user_profile LIMIT 1").fetchone()
    now = datetime.utcnow().isoformat()

    if existing:
        profile_id = existing["id"]
        conn.execute(
            """UPDATE user_profile
               SET name=?, email=?, phone=?, location=?, linkedin=?,
                   skills=?, years_of_experience=?, target_roles=?,
                   salary_min_lpa=?, salary_max_lpa=?, summary=?,
                   raw_resume_text=?, resume_path=?, embedding=?,
                   updated_at=?
               WHERE id=?""",
            (
                data.get("name"), data.get("email"), data.get("phone"),
                data.get("location"), data.get("linkedin"),
                skills, data.get("years_of_experience", 0),
                target_roles,
                data.get("salary_min_lpa"), data.get("salary_max_lpa"),
                data.get("summary"),
                data.get("raw_resume_text"), data.get("resume_path"),
                data.get("embedding"),
                now, profile_id,
            ),
        )
    else:
        cur = conn.execute(
            """INSERT INTO user_profile
               (name, email, phone, location, linkedin,
                skills, years_of_experience, target_roles,
                salary_min_lpa, salary_max_lpa, summary,
                raw_resume_text, resume_path, embedding,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                data.get("name"), data.get("email"), data.get("phone"),
                data.get("location"), data.get("linkedin"),
                skills, data.get("years_of_experience", 0),
                target_roles,
                data.get("salary_min_lpa"), data.get("salary_max_lpa"),
                data.get("summary"),
                data.get("raw_resume_text"), data.get("resume_path"),
                data.get("embedding"),
                now, now,
            ),
        )
        profile_id = cur.lastrowid
    conn.commit()

    # Upsert education rows
    _sync_education(profile_id, data.get("education", []))

    return profile_id


def get_profile() -> Optional[Dict[str, Any]]:
    """Return the current user profile dict (or None)."""
    conn = get_db()
    row = conn.execute("SELECT * FROM user_profile LIMIT 1").fetchone()
    if row is None:
        return None
    profile = _row_to_dict(row)
    # Deserialize JSON fields
    for field in ("skills", "target_roles"):
        val = profile.get(field)
        if isinstance(val, str):
            try:
                profile[field] = json.loads(val)
            except json.JSONDecodeError:
                profile[field] = []
    # Attach related rows
    profile["education"] = get_education(profile["id"])
    profile["work_experience"] = get_work_experience(profile["id"])
    profile["projects"] = get_projects(profile["id"])
    return profile


# =========================================================================
# education CRUD
# =========================================================================

def _sync_education(profile_id: int, entries: List[Dict[str, Any]]) -> None:
    """Replace education rows for a profile."""
    conn = get_db()
    conn.execute("DELETE FROM education WHERE profile_id=?", (profile_id,))
    for e in entries:
        conn.execute(
            "INSERT INTO education (profile_id, degree, institution, year, gpa) VALUES (?,?,?,?,?)",
            (profile_id, e.get("degree"), e.get("institution"), e.get("year"), e.get("gpa")),
        )
    conn.commit()


def get_education(profile_id: int) -> List[Dict[str, Any]]:
    """Return education entries for a profile."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM education WHERE profile_id=? ORDER BY year DESC", (profile_id,)
    ).fetchall()
    return _rows_to_list(rows)


# =========================================================================
# work_experience CRUD
# =========================================================================

def add_work_experience(profile_id: int, data: Dict[str, Any]) -> int:
    """Insert a work-experience row. Returns row id."""
    conn = get_db()
    skills_used = json.dumps(data.get("skills_used", []))
    cur = conn.execute(
        """INSERT INTO work_experience
           (profile_id, company, title, location, start_date, end_date, description, skills_used)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            profile_id, data.get("company", ""), data.get("title", ""),
            data.get("location"), data.get("start_date") or data.get("dates"),
            data.get("end_date"),
            data.get("description"), skills_used,
        ),
    )
    conn.commit()
    return cur.lastrowid


def sync_work_experience(profile_id: int, entries: List[Dict[str, Any]]) -> None:
    """Replace all work-experience rows for a profile."""
    conn = get_db()
    conn.execute("DELETE FROM work_experience WHERE profile_id=?", (profile_id,))
    for data in entries:
        skills_used = json.dumps(data.get("skills_used", []))
        conn.execute(
            """INSERT INTO work_experience
               (profile_id, company, title, location, start_date, end_date, description, skills_used)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                profile_id, data.get("company", ""), data.get("title", ""),
                data.get("location"), data.get("start_date") or data.get("dates"),
                data.get("end_date"),
                data.get("description"), skills_used,
            ),
        )
    conn.commit()


def get_work_experience(profile_id: int) -> List[Dict[str, Any]]:
    """Return work-experience entries for a profile."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM work_experience WHERE profile_id=? ORDER BY start_date DESC",
        (profile_id,),
    ).fetchall()
    result = _rows_to_list(rows)
    for r in result:
        if isinstance(r.get("skills_used"), str):
            try:
                r["skills_used"] = json.loads(r["skills_used"])
            except json.JSONDecodeError:
                r["skills_used"] = []
    return result


# =========================================================================
# projects CRUD
# =========================================================================

def add_project(profile_id: int, data: Dict[str, Any]) -> int:
    """Insert a project row. Returns row id."""
    conn = get_db()
    technologies = json.dumps(data.get("technologies", []))
    cur = conn.execute(
        """INSERT INTO projects
           (profile_id, name, description, technologies, url, start_date, end_date)
           VALUES (?,?,?,?,?,?,?)""",
        (
            profile_id, data.get("name", ""), data.get("description"),
            technologies, data.get("url"),
            data.get("start_date"), data.get("end_date"),
        ),
    )
    conn.commit()
    return cur.lastrowid


def sync_projects(profile_id: int, entries: List[Dict[str, Any]]) -> None:
    """Replace all project rows for a profile."""
    conn = get_db()
    conn.execute("DELETE FROM projects WHERE profile_id=?", (profile_id,))
    for data in entries:
        technologies = json.dumps(data.get("technologies", []))
        conn.execute(
            """INSERT INTO projects
               (profile_id, name, description, technologies, url, start_date, end_date)
               VALUES (?,?,?,?,?,?,?)""",
            (
                profile_id, data.get("name", ""), data.get("description"),
                technologies, data.get("url"),
                data.get("start_date"), data.get("end_date"),
            ),
        )
    conn.commit()


def get_projects(profile_id: int) -> List[Dict[str, Any]]:
    """Return project entries for a profile."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM projects WHERE profile_id=? ORDER BY created_at DESC",
        (profile_id,),
    ).fetchall()
    result = _rows_to_list(rows)
    for r in result:
        if isinstance(r.get("technologies"), str):
            try:
                r["technologies"] = json.loads(r["technologies"])
            except json.JSONDecodeError:
                r["technologies"] = []
    return result


# =========================================================================
# jobs CRUD
# =========================================================================

def add_job(data: Dict[str, Any]) -> int:
    """Insert a new job listing. Returns job id."""
    conn = get_db()
    required_skills = json.dumps(data.get("required_skills", []))
    match_details = json.dumps(data.get("match_details", {}))
    now = datetime.utcnow().isoformat()
    cur = conn.execute(
        """INSERT INTO jobs
           (title, company, location, description, url, salary_info,
            required_skills, experience_required, job_type,
            match_score, match_details, status, embedding,
            created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            data.get("title", "Untitled"), data.get("company"),
            data.get("location"), data["description"],
            data.get("url"), data.get("salary_info"),
            required_skills, data.get("experience_required"),
            data.get("job_type", "full-time"),
            data.get("match_score", 0), match_details,
            data.get("status", "new"), data.get("embedding"),
            now, now,
        ),
    )
    conn.commit()
    return cur.lastrowid


def get_job_by_url(url: str) -> Optional[Dict[str, Any]]:
    """Return a tracked job for an external listing URL, if one exists."""
    if not url:
        return None
    conn = get_db()
    row = conn.execute("SELECT * FROM jobs WHERE url=? LIMIT 1", (url,)).fetchone()
    return _row_to_dict(row) if row else None


def update_job(job_id: int, data: Dict[str, Any]) -> None:
    """Update selected fields on a job row."""
    conn = get_db()
    allowed = {
        "title", "company", "location", "description", "url", "salary_info",
        "required_skills", "experience_required", "job_type",
        "match_score", "match_details", "status", "embedding",
    }
    sets, vals = [], []
    for key, val in data.items():
        if key not in allowed:
            continue
        if key in ("required_skills", "match_details") and isinstance(val, (list, dict)):
            val = json.dumps(val)
        sets.append(f"{key}=?")
        vals.append(val)
    if not sets:
        return
    sets.append("updated_at=?")
    vals.append(datetime.utcnow().isoformat())
    vals.append(job_id)
    conn.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id=?", vals)
    conn.commit()


def get_job(job_id: int) -> Optional[Dict[str, Any]]:
    """Return a single job by id."""
    conn = get_db()
    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        return None
    job = _row_to_dict(row)
    for field in ("required_skills",):
        if isinstance(job.get(field), str):
            try:
                job[field] = json.loads(job[field])
            except json.JSONDecodeError:
                job[field] = []
    if isinstance(job.get("match_details"), str):
        try:
            job["match_details"] = json.loads(job["match_details"])
        except json.JSONDecodeError:
            job["match_details"] = {}
    return job


def get_all_jobs() -> List[Dict[str, Any]]:
    """Return all jobs, most recent first."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
    result = _rows_to_list(rows)
    for job in result:
        for field in ("required_skills",):
            if isinstance(job.get(field), str):
                try:
                    job[field] = json.loads(job[field])
                except json.JSONDecodeError:
                    job[field] = []
        if isinstance(job.get("match_details"), str):
            try:
                job["match_details"] = json.loads(job["match_details"])
            except json.JSONDecodeError:
                job["match_details"] = {}
    return result


def delete_job(job_id: int) -> bool:
    """Delete a job and its cascade dependents. Returns True if deleted."""
    conn = get_db()
    cur = conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    conn.commit()
    return cur.rowcount > 0


# =========================================================================
# optimized_resumes CRUD
# =========================================================================

def save_optimized_resume(data: Dict[str, Any]) -> int:
    """Insert an optimized resume. Returns row id."""
    conn = get_db()
    keyword_additions = json.dumps(data.get("keyword_additions", []))
    optimized_skills = json.dumps(data.get("optimized_skills", []))
    cur = conn.execute(
        """INSERT INTO optimized_resumes
           (job_id, profile_id, optimized_summary, optimized_skills,
            keyword_additions, full_optimized_text,
            ats_score_before, ats_score_after, optimization_notes)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            data["job_id"], data["profile_id"],
            data.get("optimized_summary"), optimized_skills,
            keyword_additions, data.get("full_optimized_text"),
            data.get("ats_score_before", 0), data.get("ats_score_after", 0),
            data.get("optimization_notes"),
        ),
    )
    conn.commit()
    return cur.lastrowid


def get_optimized_resume(job_id: int) -> Optional[Dict[str, Any]]:
    """Return the most recent optimized resume for a given job."""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM optimized_resumes WHERE job_id=? ORDER BY created_at DESC LIMIT 1",
        (job_id,),
    ).fetchone()
    if row is None:
        return None
    res = _row_to_dict(row)
    for field in ("optimized_skills", "keyword_additions"):
        if isinstance(res.get(field), str):
            try:
                res[field] = json.loads(res[field])
            except json.JSONDecodeError:
                res[field] = []
    return res


# =========================================================================
# agent_logs CRUD
# =========================================================================

def log_agent_action(
    agent_name: str,
    action: str,
    input_data: Any = None,
    output_data: Any = None,
    status: str = "success",
    error_message: str | None = None,
    duration_ms: int | None = None,
) -> int:
    """Insert an agent log entry. Returns row id."""
    conn = get_db()
    cur = conn.execute(
        """INSERT INTO agent_logs
           (agent_name, action, input_data, output_data, status, error_message, duration_ms)
           VALUES (?,?,?,?,?,?,?)""",
        (
            agent_name, action,
            json.dumps(input_data) if input_data is not None else None,
            json.dumps(output_data) if output_data is not None else None,
            status, error_message, duration_ms,
        ),
    )
    conn.commit()
    return cur.lastrowid


def get_agent_logs(agent_name: str | None = None, limit: int = 50) -> List[Dict[str, Any]]:
    """Return recent agent logs, optionally filtered by agent name."""
    conn = get_db()
    if agent_name:
        rows = conn.execute(
            "SELECT * FROM agent_logs WHERE agent_name=? ORDER BY created_at DESC LIMIT ?",
            (agent_name, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM agent_logs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return _rows_to_list(rows)
