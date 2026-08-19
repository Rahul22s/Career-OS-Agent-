"""
CareerOS – Scheduler Service

Wraps APScheduler's ``BackgroundScheduler`` to provide convenient methods for
registering periodic and one-shot jobs.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

import config

logger = logging.getLogger(__name__)


class SchedulerService:
    """Thin wrapper around APScheduler's BackgroundScheduler.

    Usage::

        scheduler = SchedulerService()
        scheduler.start()
        scheduler.add_interval_job(my_func, minutes=30, job_id="my_job")
        scheduler.shutdown()
    """

    def __init__(self) -> None:
        self._scheduler = BackgroundScheduler(
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 60,
            }
        )
        self._started = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background scheduler (no-op if already running)."""
        if not self._started:
            self._scheduler.start()
            self._started = True
            logger.info("Scheduler started.")

    def shutdown(self, wait: bool = True) -> None:
        """Shutdown the scheduler gracefully."""
        if self._started:
            self._scheduler.shutdown(wait=wait)
            self._started = False
            logger.info("Scheduler shut down.")

    @property
    def is_running(self) -> bool:
        """Return True if the scheduler is running."""
        return self._started

    # ------------------------------------------------------------------
    # Job management
    # ------------------------------------------------------------------

    def add_interval_job(
        self,
        func: Callable[..., Any],
        minutes: int = config.SCHEDULER_JOB_INTERVAL_MINUTES,
        job_id: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Schedule a function to run at a fixed interval.

        Args:
            func: The callable to execute.
            minutes: Interval in minutes.
            job_id: Optional unique identifier; auto-generated if omitted.
            **kwargs: Extra keyword arguments forwarded to ``add_job``.

        Returns:
            The job id string.
        """
        job = self._scheduler.add_job(
            func,
            trigger=IntervalTrigger(minutes=minutes),
            id=job_id,
            replace_existing=True,
            **kwargs,
        )
        logger.info("Interval job added: %s (every %d min)", job.id, minutes)
        return job.id

    def add_cron_job(
        self,
        func: Callable[..., Any],
        cron_expression: str = "0 */6 * * *",
        job_id: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Schedule a function using a cron expression.

        Args:
            func: The callable to execute.
            cron_expression: Five-field cron string (minute hour day month weekday).
            job_id: Optional unique identifier.
            **kwargs: Extra keyword arguments forwarded to ``add_job``.

        Returns:
            The job id string.
        """
        parts = cron_expression.split()
        trigger = CronTrigger(
            minute=parts[0] if len(parts) > 0 else "*",
            hour=parts[1] if len(parts) > 1 else "*",
            day=parts[2] if len(parts) > 2 else "*",
            month=parts[3] if len(parts) > 3 else "*",
            day_of_week=parts[4] if len(parts) > 4 else "*",
        )
        job = self._scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            replace_existing=True,
            **kwargs,
        )
        logger.info("Cron job added: %s (%s)", job.id, cron_expression)
        return job.id

    def add_one_shot_job(
        self,
        func: Callable[..., Any],
        run_date: Any = None,
        job_id: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Schedule a function to run once at a specific date/time.

        Args:
            func: The callable to execute.
            run_date: When to run (datetime or None for "now").
            job_id: Optional unique identifier.
            **kwargs: Extra keyword arguments forwarded to ``add_job``.

        Returns:
            The job id string.
        """
        job = self._scheduler.add_job(
            func,
            trigger="date",
            run_date=run_date,
            id=job_id,
            replace_existing=True,
            **kwargs,
        )
        logger.info("One-shot job added: %s (run_date=%s)", job.id, run_date)
        return job.id

    def remove_job(self, job_id: str) -> bool:
        """Remove a scheduled job by id. Returns True if removed."""
        try:
            self._scheduler.remove_job(job_id)
            logger.info("Job removed: %s", job_id)
            return True
        except Exception:
            logger.warning("Job not found for removal: %s", job_id)
            return False

    def get_jobs(self) -> list:
        """Return a list of all scheduled jobs (as dicts)."""
        jobs = self._scheduler.get_jobs()
        return [
            {
                "id": j.id,
                "name": j.name,
                "next_run_time": str(j.next_run_time) if j.next_run_time else None,
                "trigger": str(j.trigger),
            }
            for j in jobs
        ]
