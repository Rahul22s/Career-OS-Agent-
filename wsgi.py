"""
CareerOS – WSGI entry point for production servers.

Usage:
    gunicorn wsgi:application            (Linux)
    waitress-serve --port 5000 wsgi:application   (Windows / any)

Note: the APScheduler background jobs are only started by run.py's ``main()``.
If you rely on the periodic health-check / match-recompute jobs, launch with
``python serve.py`` instead, or call ``services.scheduler_service`` in your
supervisor/process manager.
"""

from __future__ import annotations

from app import create_app

application = create_app()

if __name__ == "__main__":
    application.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        use_reloader=False,
    )
