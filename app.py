"""
CareerOS – Flask Application Factory & API Routes

Provides the complete REST API and page-serving routes for CareerOS Phase 1.
Pages are rendered using Jinja2 templates with a premium glassmorphism UI.
"""

from __future__ import annotations

import json
import logging
import os
import time
import traceback
from typing import Any, Dict

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.utils import secure_filename

import config
from database import db
from agents.job_matcher_agent import JobMatcherAgent
from agents.profile_agent import ProfileAgent
from agents.resume_optimizer_agent import ResumeOptimizerAgent
from services.embedding_service import EmbeddingService
from services.job_import_service import JobImportService
from services.llm_service import create_llm_service

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared service / agent singletons (initialised in create_app)
# ---------------------------------------------------------------------------
_ollama: Any = None
_embedder: EmbeddingService | None = None
_profile_agent: ProfileAgent | None = None
_matcher_agent: JobMatcherAgent | None = None
_optimizer_agent: ResumeOptimizerAgent | None = None


def _init_services() -> None:
    """Lazily initialise singletons."""
    global _ollama, _embedder, _profile_agent, _matcher_agent, _optimizer_agent
    if _ollama is None:
        _ollama = create_llm_service()
    if _embedder is None:
        _embedder = EmbeddingService()
    if _profile_agent is None:
        _profile_agent = ProfileAgent(ollama=_ollama, embedder=_embedder)
    if _matcher_agent is None:
        _matcher_agent = JobMatcherAgent(ollama=_ollama, embedder=_embedder)
    if _optimizer_agent is None:
        _optimizer_agent = ResumeOptimizerAgent(ollama=_ollama, matcher=_matcher_agent)


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

    # Ensure upload dirs exist
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(config.RESUME_FOLDER, exist_ok=True)

    # Initialise database
    db.init_db()

    # Initialise singletons
    _init_services()

    # ----- Register routes -----
    _register_page_routes(app)
    _register_api_routes(app)

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Internal server error"}), 500

    return app


# =========================================================================
# Page routes (return HTML via Jinja2 templates)
# =========================================================================

def _register_page_routes(app: Flask) -> None:

    @app.route("/")
    def dashboard():
        """Dashboard page with overview statistics."""
        return render_template("dashboard.html")

    @app.route("/profile")
    def profile():
        """Profile management page."""
        return render_template("profile.html")

    @app.route("/jobs")
    def jobs():
        """Jobs listing page with add-job form."""
        return render_template("jobs.html")

    @app.route("/resume")
    def resume():
        """Resume lab page."""
        return render_template("resume.html")


# =========================================================================
# API routes (return JSON)
# =========================================================================

def _register_api_routes(app: Flask) -> None:

    # --- Profile APIs ---

    @app.route("/api/profile/upload", methods=["POST"])
    def api_upload_resume():
        """Upload a resume PDF, parse it, and update the profile."""
        if "resume" not in request.files:
            return jsonify({"error": "No file uploaded"}), 400
        file = request.files["resume"]
        if not file.filename:
            return jsonify({"error": "Empty filename"}), 400
        if not _allowed_file(file.filename):
            return jsonify({"error": "Only PDF files are allowed"}), 400

        filename = secure_filename(file.filename)
        filepath = os.path.join(config.UPLOAD_FOLDER, filename)
        file.save(filepath)

        try:
            profile = _profile_agent.process_resume(filepath)
            return jsonify({"message": "Resume processed", "profile": _serialise(profile)}), 200
        except Exception as exc:
            logger.error("Resume upload failed: %s\n%s", exc, traceback.format_exc())
            return jsonify({"error": str(exc)}), 500

    @app.route("/api/profile", methods=["GET"])
    def api_get_profile():
        """Return the current user profile as JSON."""
        profile = _profile_agent.get_profile()
        return jsonify(_serialise(profile)), 200

    @app.route("/api/profile", methods=["PUT"])
    def api_update_profile():
        """Update the user profile from JSON body."""
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({"error": "No data provided"}), 400
        try:
            _profile_agent.save_profile(data)
            profile = db.get_profile()
            return jsonify({"message": "Profile updated", "profile": _serialise(profile)}), 200
        except Exception as exc:
            logger.error("Profile update failed: %s", exc)
            return jsonify({"error": str(exc)}), 500

    # --- Jobs APIs ---

    @app.route("/api/jobs", methods=["POST"])
    def api_add_job():
        """Add a new job (paste JD). Computes match score automatically."""
        data = request.get_json(silent=True) or {}
        if not data.get("description"):
            return jsonify({"error": "Job description is required"}), 400

        try:
            # Extract required skills via LLM
            keywords = _optimizer_agent.extract_job_keywords(data["description"])
            data["required_skills"] = keywords

            # Generate embedding for the job
            job_text = f"{data.get('title', '')} {data.get('company', '')} {data['description']}"
            embedding_vec = _embedder.embed_text(job_text)
            data["embedding"] = embedding_vec.tobytes()

            job_id = db.add_job(data)

            # Compute match score
            profile = _profile_agent.get_profile()
            job = db.get_job(job_id)
            if profile and job:
                match_result = _matcher_agent.compute_match(profile, job)
                db.update_job(job_id, {
                    "match_score": match_result["score"],
                    "match_details": match_result["details"],
                })

            job = db.get_job(job_id)
            return jsonify({"message": "Job added", "job": _serialise(job)}), 201
        except Exception as exc:
            logger.error("Add job failed: %s\n%s", exc, traceback.format_exc())
            return jsonify({"error": str(exc)}), 500

    @app.route("/api/jobs", methods=["GET"])
    def api_list_jobs():
        """List all tracked jobs with match scores."""
        jobs = db.get_all_jobs()
        return jsonify({"jobs": [_serialise(j) for j in jobs]}), 200

    @app.route("/api/jobs/import", methods=["POST"])
    def api_import_discovered_jobs():
        """Import discovery records emitted by a connected job-search agent.

        Importing never submits applications.  Records are deduplicated by
        external URL and remain in the normal ``new`` review state.
        """
        data = request.get_json(silent=True) or {}
        source = str(data.get("source") or "external-agent").strip()
        records = data.get("jobs")
        if not isinstance(records, list) or not records:
            return jsonify({"error": "A non-empty jobs list is required"}), 400

        imported, duplicates, jobs = 0, 0, []
        seen_urls: set[str] = set()
        try:
            for record in records:
                if not isinstance(record, dict):
                    return jsonify({"error": "Each job must be an object"}), 400
                job_data = JobImportService.normalize(record, source)
                url = job_data.get("url")
                if url and (url in seen_urls or db.get_job_by_url(url)):
                    duplicates += 1
                    continue
                if url:
                    seen_urls.add(url)
                job_id = db.add_job(job_data)
                jobs.append(_serialise(db.get_job(job_id)))
                imported += 1
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            logger.error("Job import failed: %s", exc)
            return jsonify({"error": "Unable to import jobs"}), 500

        return jsonify({
            "source": source,
            "imported": imported,
            "duplicates": duplicates,
            "jobs": jobs,
        }), 201

    @app.route("/api/jobs/<int:job_id>/match", methods=["GET"])
    def api_job_match(job_id: int):
        """Return detailed match analysis for a specific job."""
        job = db.get_job(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404

        profile = _profile_agent.get_profile()
        if not profile:
            return jsonify({"error": "No profile found"}), 400

        match_result = _matcher_agent.compute_match(profile, job)

        # Update stored score
        db.update_job(job_id, {
            "match_score": match_result["score"],
            "match_details": match_result["details"],
        })

        response = {
            "job": _serialise(job),
            "match": match_result,
        }
        return jsonify(response), 200

    @app.route("/api/jobs/<int:job_id>/optimize", methods=["POST"])
    def api_optimize_resume(job_id: int):
        """Generate an optimised resume for the given job."""
        job = db.get_job(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404

        profile = _profile_agent.get_profile()
        if not profile:
            return jsonify({"error": "No profile found"}), 400

        try:
            result = _optimizer_agent.optimize_resume(profile, job)
            return jsonify(_serialise(result)), 200
        except Exception as exc:
            logger.error("Optimisation failed: %s\n%s", exc, traceback.format_exc())
            return jsonify({"error": str(exc)}), 500

    @app.route("/api/jobs/<int:job_id>/optimized-resume", methods=["GET"])
    def api_get_optimized_resume(job_id: int):
        """Return the stored optimised resume for a job."""
        resume = db.get_optimized_resume(job_id)
        if not resume:
            return jsonify({"error": "No optimised resume found for this job"}), 404
        return jsonify(_serialise(resume)), 200

    @app.route("/api/jobs/<int:job_id>/status", methods=["PUT"])
    def api_update_job_status(job_id: int):
        """Update the status of a job (new, applied, interview, rejected, offer)."""
        data = request.get_json(silent=True) or {}
        status = data.get("status")
        if not status:
            return jsonify({"error": "Status is required"}), 400
        
        job = db.get_job(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404
        
        db.update_job(job_id, {"status": status})
        return jsonify({"message": "Status updated", "status": status}), 200

    @app.route("/api/jobs/<int:job_id>", methods=["PUT"])
    def api_update_job(job_id: int):
        """Update any job fields (used by frontend for status changes etc)."""
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({"error": "No data provided"}), 400

        job = db.get_job(job_id)
        if not job:
            return jsonify({"error": "Job not found"}), 404

        db.update_job(job_id, data)
        updated = db.get_job(job_id)
        return jsonify({"message": "Job updated", "job": _serialise(updated)}), 200

    # --- Utility APIs ---

    @app.route("/api/agents/status", methods=["GET"])
    def api_agents_status():
        """Return status information for all agents."""
        llm_up = _ollama.is_available() if _ollama else False
        status = {
            "llm": {
                "provider": config.LLM_PROVIDER,
                "available": llm_up,
                "model": getattr(_ollama, "model", None),
            },
            "ollama": {
                "available": llm_up if config.LLM_PROVIDER == "ollama" else False,
                "model": config.OLLAMA_MODEL,
                "url": config.OLLAMA_BASE_URL,
            },
            "agents": {
                "ProfileAgent": {"status": "ready"},
                "JobMatcherAgent": {"status": "ready"},
                "ResumeOptimizerAgent": {"status": "ready" if llm_up else "degraded"},
            },
            "embedding_model": config.EMBEDDING_MODEL_NAME,
        }
        recent_logs = db.get_agent_logs(limit=10)
        status["recent_activity"] = [_serialise(l) for l in recent_logs]
        return jsonify(status), 200

    @app.route("/api/stats", methods=["GET"])
    def api_stats():
        """Return dashboard statistics."""
        profile = db.get_profile()
        jobs = db.get_all_jobs()
        total_jobs = len(jobs)
        avg_score = (
            round(sum(j.get("match_score", 0) for j in jobs) / total_jobs, 1)
            if total_jobs else 0
        )
        high_matches = sum(1 for j in jobs if j.get("match_score", 0) >= 70)

        # Count optimised resumes
        optimised_count = 0
        for j in jobs:
            if db.get_optimized_resume(j["id"]):
                optimised_count += 1

        return jsonify({
            "profile_exists": profile is not None,
            "total_jobs": total_jobs,
            "average_match_score": avg_score,
            "high_matches": high_matches,
            "optimised_resumes": optimised_count,
        }), 200


# =========================================================================
# Utility helpers
# =========================================================================

def _allowed_file(filename: str) -> bool:
    """Check if the uploaded file has an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in config.ALLOWED_EXTENSIONS


def _serialise(obj: Any) -> Any:
    """Make an object JSON-serialisable (strip bytes, handle special types)."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {k: _serialise(v) for k, v in obj.items() if k != "embedding"}
    if isinstance(obj, (list, tuple)):
        return [_serialise(v) for v in obj]
    if isinstance(obj, bytes):
        return None  # drop binary blobs
    return obj
