-- ==========================================================================
-- CareerOS – Full SQLite Schema  (Phase 1)
-- ==========================================================================

-- User profile (single-row table for Phase 1)
CREATE TABLE IF NOT EXISTS user_profile (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    location        TEXT,
    linkedin        TEXT,
    skills          TEXT,            -- JSON array stored as TEXT
    years_of_experience REAL DEFAULT 0,
    target_roles    TEXT,            -- JSON array stored as TEXT
    salary_min_lpa  REAL,
    salary_max_lpa  REAL,
    summary         TEXT,
    raw_resume_text TEXT,
    resume_path     TEXT,
    embedding       BLOB,            -- numpy array bytes
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Work experience entries
CREATE TABLE IF NOT EXISTS work_experience (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL,
    company         TEXT NOT NULL,
    title           TEXT NOT NULL,
    location        TEXT,
    start_date      TEXT,
    end_date        TEXT,
    description     TEXT,
    skills_used     TEXT,            -- JSON array
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (profile_id) REFERENCES user_profile(id) ON DELETE CASCADE
);

-- Projects
CREATE TABLE IF NOT EXISTS projects (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL,
    name            TEXT NOT NULL,
    description     TEXT,
    technologies    TEXT,            -- JSON array
    url             TEXT,
    start_date      TEXT,
    end_date        TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (profile_id) REFERENCES user_profile(id) ON DELETE CASCADE
);

-- Education entries
CREATE TABLE IF NOT EXISTS education (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL,
    degree          TEXT NOT NULL,
    institution     TEXT NOT NULL,
    year            INTEGER,
    gpa             TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (profile_id) REFERENCES user_profile(id) ON DELETE CASCADE
);

-- Jobs (tracked job listings / JDs)
CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT NOT NULL,
    company         TEXT,
    location        TEXT,
    description     TEXT NOT NULL,
    url             TEXT,
    salary_info     TEXT,
    required_skills TEXT,            -- JSON array
    experience_required TEXT,
    job_type        TEXT,            -- full-time, contract, etc.
    match_score     REAL DEFAULT 0,
    match_details   TEXT,            -- JSON blob with sub-scores
    status          TEXT DEFAULT 'new',  -- new, applied, interview, rejected, offer
    embedding       BLOB,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Optimized resumes (one per job)
CREATE TABLE IF NOT EXISTS optimized_resumes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id          INTEGER NOT NULL,
    profile_id      INTEGER NOT NULL,
    optimized_summary   TEXT,
    optimized_skills    TEXT,        -- JSON array (reordered)
    keyword_additions   TEXT,        -- JSON array of added keywords
    full_optimized_text TEXT,
    ats_score_before    REAL,
    ats_score_after     REAL,
    optimization_notes  TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id)     REFERENCES jobs(id)         ON DELETE CASCADE,
    FOREIGN KEY (profile_id) REFERENCES user_profile(id) ON DELETE CASCADE
);

-- Agent activity logs
CREATE TABLE IF NOT EXISTS agent_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name      TEXT NOT NULL,
    action          TEXT NOT NULL,
    input_data      TEXT,            -- JSON
    output_data     TEXT,            -- JSON
    status          TEXT DEFAULT 'success',  -- success, error
    error_message   TEXT,
    duration_ms     INTEGER,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
