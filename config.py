"""
CareerOS Configuration Module

Centralizes all application configuration including file paths, model settings,
Ollama endpoint, rate limits, and default user profile data.
"""

import os

# Load .env into the environment at import time (optional dependency).
try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:  # pragma: no cover - dotenv is optional
    pass

# ---------------------------------------------------------------------------
# Project root – every other path is relative to this
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DATABASE_PATH = os.path.join(BASE_DIR, "data", "careeros.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")

# ---------------------------------------------------------------------------
# File storage
# ---------------------------------------------------------------------------
UPLOAD_FOLDER = os.path.join(BASE_DIR, "data", "uploads")
RESUME_FOLDER = os.path.join(BASE_DIR, "data", "resumes")
FAISS_INDEX_PATH = os.path.join(BASE_DIR, "data", "faiss_index")
ALLOWED_EXTENSIONS = {"pdf"}

# ---------------------------------------------------------------------------
# Ollama LLM
# ---------------------------------------------------------------------------
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "ollama").lower()
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_TIMEOUT = 180  # seconds (qwen2.5:3b needs 60-90s on CPU)
OLLAMA_MAX_RETRIES = 1  # only 1 retry to avoid long waits
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")

# ---------------------------------------------------------------------------
# Embedding model (sentence-transformers)
# ---------------------------------------------------------------------------
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384  # output dim for all-MiniLM-L6-v2

# ---------------------------------------------------------------------------
# Matching weights  (must sum to 1.0)
# ---------------------------------------------------------------------------
MATCH_WEIGHTS = {
    "semantic_similarity": 0.40,
    "skill_overlap": 0.30,
    "experience_match": 0.15,
    "keyword_overlap": 0.15,
}

# ---------------------------------------------------------------------------
# Rate limiting / scheduling
# ---------------------------------------------------------------------------
RATE_LIMIT_REQUESTS_PER_MINUTE = 30
SCHEDULER_JOB_INTERVAL_MINUTES = 60  # default periodic job interval

# ---------------------------------------------------------------------------
# Flask
# ---------------------------------------------------------------------------
# Production-ish defaults: debug OFF unless explicitly enabled, and the secret
# key MUST come from the environment (see .env.example) rather than a
# hardcoded development value.
FLASK_HOST = os.environ.get("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.environ.get("FLASK_PORT", 5000))
FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "0") in ("1", "true", "True", "yes")
ENV = os.environ.get("FLASK_ENV", "production")

SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "")
if not SECRET_KEY:  # pragma: no cover - dev fallback only
    SECRET_KEY = "careeros-dev-secret-key-change-in-prod"
    if ENV == "production":
        import logging
        logging.getLogger(__name__).warning(
            "FLASK_SECRET_KEY is not set. Configure it via the environment in production."
        )

MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB upload limit

# ---------------------------------------------------------------------------
# Default user profile  (hardcoded for Phase 1)
# ---------------------------------------------------------------------------
DEFAULT_USER_PROFILE = {
    "name": "Rahul Sharma",
    "email": "rahul8602sharma@gmail.com",
    "phone": "8839250954",
    "location": "Indore",
    "linkedin": "linkedin.com/in/rahul-sharma-2a8367227",
    "skills": [
        "Python", "FastAPI", "Flask", "ML/DL", "NLP", "Computer Vision",
        "RAG", "LLMs", "TensorFlow", "OpenCV", "Deep Learning",
        "Data Science", "Pandas", "NumPy", "Scikit-learn", "PyTorch",
        "Hugging Face", "LangChain", "WhatsApp API",
    ],
    "years_of_experience": 3,
    "target_roles": [
        "AI Engineer", "ML Engineer", "Data Scientist",
        "NLP Engineer", "LLM Engineer", "Python Developer",
    ],
    "salary_min_lpa": 8,
    "salary_max_lpa": 15,
    "education": [
        {
            "degree": "M.Sc. Data Science & Analytics",
            "institution": "DAVV",
            "year": 2024,
        },
        {
            "degree": "B.Sc. Computer Science",
            "institution": "MCBU",
            "year": 2022,
        },
    ],
    "summary": (
        "AI/ML Engineer with ~3 years of experience specializing in NLP, "
        "Computer Vision, LLMs, and RAG systems. Proficient in Python, "
        "TensorFlow, PyTorch, and modern AI frameworks like LangChain and "
        "Hugging Face. Passionate about building intelligent, production-grade "
        "AI applications."
    ),
}

# ---------------------------------------------------------------------------
# Ensure required directories exist
# ---------------------------------------------------------------------------
for _dir in (
    os.path.join(BASE_DIR, "data"),
    UPLOAD_FOLDER,
    RESUME_FOLDER,
    FAISS_INDEX_PATH,
):
    os.makedirs(_dir, exist_ok=True)
