"""
CareerOS – Application Entry Point

Initialises the database, starts the background scheduler, seeds the default
user profile, and launches the Flask development server.
"""

from __future__ import annotations

import logging
import sys

# ---------------------------------------------------------------------------
# Logging configuration – set up early so every module benefits
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("careeros")

import config
from app import create_app
from database import db
from services.scheduler_service import SchedulerService

# ---------------------------------------------------------------------------
# Scheduler jobs
# ---------------------------------------------------------------------------

def _periodic_health_check() -> None:
    """Lightweight periodic task: log a heartbeat and verify Ollama."""
    from services.ollama_service import OllamaService

    svc = OllamaService()
    status = "available" if svc.is_available() else "unavailable"
    logger.info("Periodic health check – Ollama: %s", status)
    db.log_agent_action(
        "Scheduler", "health_check",
        output_data={"ollama_status": status},
    )


def _periodic_recompute_matches() -> None:
    """Re-compute match scores for all jobs against the current profile."""
    from agents.job_matcher_agent import JobMatcherAgent
    from agents.profile_agent import ProfileAgent

    profile = db.get_profile()
    if not profile:
        return
    jobs = db.get_all_jobs()
    if not jobs:
        return
    matcher = JobMatcherAgent()
    matcher.rank_jobs(profile, jobs)
    logger.info("Recomputed match scores for %d jobs.", len(jobs))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """Entry point: init DB → seed profile → start scheduler → run Flask."""
    logger.info("=" * 60)
    logger.info("  CareerOS – Autonomous AI Career Operating System")
    logger.info("=" * 60)

    # 1. Initialise the database
    logger.info("Initialising database at %s", config.DATABASE_PATH)
    db.init_db()

    # 2. Seed default profile if none exists
    from agents.profile_agent import ProfileAgent
    pa = ProfileAgent()
    profile = pa.get_profile()
    logger.info("Profile ready: %s", profile.get("name") if profile else "N/A")

    # 3. Start the background scheduler
    scheduler = SchedulerService()
    scheduler.start()
    scheduler.add_interval_job(
        _periodic_health_check,
        minutes=30,
        job_id="health_check",
    )
    scheduler.add_interval_job(
        _periodic_recompute_matches,
        minutes=config.SCHEDULER_JOB_INTERVAL_MINUTES,
        job_id="recompute_matches",
    )
    logger.info("Scheduler started with %d jobs.", len(scheduler.get_jobs()))

    # 4. Create and run Flask
    app = create_app()
    logger.info(
        "Starting Flask on http://%s:%d (debug=%s)",
        config.FLASK_HOST, config.FLASK_PORT, config.FLASK_DEBUG,
    )

    try:
        app.run(
            host=config.FLASK_HOST,
            port=config.FLASK_PORT,
            debug=config.FLASK_DEBUG,
            use_reloader=False,  # reloader conflicts with APScheduler
        )
    except KeyboardInterrupt:
        logger.info("Shutting down…")
    finally:
        scheduler.shutdown()
        db.close_db()
        logger.info("CareerOS stopped.")


if __name__ == "__main__":
    main()
