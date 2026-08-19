"""
CareerOS – Production WSGI runner

Starts the background scheduler and serves the app with the `waitress`
production WSGI server (debug OFF, no reloader). Suitable for a VM / bare-metal
deployment or behind a reverse proxy.

Usage:
    python serve.py
"""

from __future__ import annotations

import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("careeros")

import config
from app import create_app
from database import db
from services.scheduler_service import SchedulerService


def _periodic_health_check() -> None:
    from services.ollama_service import OllamaService

    svc = OllamaService()
    status = "available" if svc.is_available() else "unavailable"
    logger.info("Periodic health check - Ollama: %s", status)
    db.log_agent_action("Scheduler", "health_check", output_data={"ollama_status": status})


def _periodic_recompute_matches() -> None:
    from agents.job_matcher_agent import JobMatcherAgent

    profile = db.get_profile()
    if not profile:
        return
    jobs = db.get_all_jobs()
    if not jobs:
        return
    JobMatcherAgent().rank_jobs(profile, jobs)
    logger.info("Recomputed match scores for %d jobs.", len(jobs))


def main() -> None:
    from waitress import serve

    logger.info("Initialising database at %s", config.DATABASE_PATH)
    db.init_db()

    from agents.profile_agent import ProfileAgent
    profile = ProfileAgent().get_profile()
    logger.info("Profile ready: %s", profile.get("name") if profile else "N/A")

    scheduler = SchedulerService()
    scheduler.start()
    scheduler.add_interval_job(_periodic_health_check, minutes=30, job_id="health_check")
    scheduler.add_interval_job(
        _periodic_recompute_matches,
        minutes=config.SCHEDULER_JOB_INTERVAL_MINUTES,
        job_id="recompute_matches",
    )
    logger.info("Scheduler started with %d jobs.", len(scheduler.get_jobs()))

    app = create_app()
    logger.info("Serving CareerOS on http://%s:%d (waitress, debug=%s)",
                config.FLASK_HOST, config.FLASK_PORT, config.FLASK_DEBUG)
    try:
        serve(app, host=config.FLASK_HOST, port=config.FLASK_PORT, threads=8)
    finally:
        scheduler.shutdown()
        db.close_db()
        logger.info("CareerOS stopped.")


if __name__ == "__main__":
    main()