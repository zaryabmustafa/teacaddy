import logging
import os
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from shared.last_run import prune_old_files, record_run
from shared.run_log import capture_run_log
from web.config import load_job, local_tz


def _now_iso() -> str:
    """UTC timestamp in ISO 8601 with millisecond precision and trailing Z."""
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def record_wrapper(job_name: str, fn, trigger: str = "scheduled"):
    """Wrap a job so each run writes a state file and a per-run log.

    Re-raises any exception so APScheduler still sees the failure for
    misfire/retry logic. Manual runs pass trigger="manual" and otherwise take
    this identical path, so both kinds of run produce the same records.
    """
    def inner():
        started = _now_iso()
        status = "success"
        error = None
        try:
            with capture_run_log(job_name, started):
                try:
                    fn()
                except Exception as exc:
                    status = "error"
                    error = f"{type(exc).__name__}: {exc}"
                    raise
        finally:
            finished = _now_iso()
            record_run(job_name, started, finished, status, error, trigger)
            # 90 runs feeds the panel's 90-night strip.
            prune_old_files(job_name, keep=90)

    return inner


def _build_scheduler() -> BackgroundScheduler:
    """Register the backup job, honouring configs/overrides.yaml.

    A paused job is still registered, then paused: that keeps it manually
    runnable from the panel while removing it from the schedule.
    """
    import backup

    job = load_job()
    scheduler = BackgroundScheduler(timezone=local_tz())
    scheduler.add_job(
        record_wrapper(job["name"], backup.main),
        CronTrigger.from_crontab(job["schedule"]),
        id=job["name"],
        misfire_grace_time=300,
        max_instances=1,
        coalesce=True,
    )
    if not job["enabled"]:
        scheduler.pause_job(job["name"])
    return scheduler


if __name__ == "__main__":
    scheduler = _build_scheduler()
    scheduler.start()

    from web.app import create_app, should_start

    if not should_start():
        logging.getLogger("main").warning(
            "UI_PASSWORD is not set. The web panel is disabled; "
            "the scheduler continues to run."
        )
        try:
            import threading
            threading.Event().wait()
        except (KeyboardInterrupt, SystemExit):
            scheduler.shutdown()
    else:
        app = create_app(scheduler)
        bind = os.environ.get("UI_BIND", "127.0.0.1")
        port = int(os.environ.get("UI_PORT", "8080"))
        from waitress import serve

        logging.getLogger("main").info("Panel listening on %s:%s", bind, port)
        try:
            serve(app, host=bind, port=port, threads=8, ident=None)
        finally:
            scheduler.shutdown()
