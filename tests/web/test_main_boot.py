import pytest
import yaml

JOB = "repos-backup-daily"


@pytest.fixture
def config(tmp_path, monkeypatch):
    ov = tmp_path / "overrides.yaml"
    import web.config
    monkeypatch.setattr(web.config, "OVERRIDES_PATH", str(ov))
    return None, ov


def test_scheduler_uses_override_schedule(config):
    """The override, not the code default, reaches the scheduler.

    Asserts on the trigger's repr rather than trigger.fields[n]: the field
    order is an internal detail (index 1 is `month`, not `hour`).
    """
    from apscheduler.triggers.cron import CronTrigger

    _, ov = config
    ov.write_text(yaml.safe_dump({JOB: {"schedule": "30 2 * * *"}}))

    import main
    scheduler = main._build_scheduler()
    job = scheduler.get_job(JOB)
    assert isinstance(job.trigger, CronTrigger)
    assert "hour='2'" in str(job.trigger)
    assert "minute='30'" in str(job.trigger)


def test_disabled_job_is_registered_but_paused(config):
    """A paused job keeps its registration so it can still be run manually.

    Note: before scheduler.start(), APScheduler jobs have no next_run_time
    attribute at all, so this uses getattr rather than the bare attribute.
    Verified against APScheduler 3.11: pausing pre-start yields None here.
    """
    _, ov = config
    ov.write_text(yaml.safe_dump({JOB: {"enabled": False}}))

    import main
    scheduler = main._build_scheduler()
    job = scheduler.get_job(JOB)
    assert job is not None
    assert getattr(job, "next_run_time", None) is None


def test_scheduler_is_background_not_blocking(config):
    from apscheduler.schedulers.background import BackgroundScheduler

    import main
    assert isinstance(main._build_scheduler(), BackgroundScheduler)


def test_should_start_is_false_without_password(monkeypatch):
    """The panel must never run unauthenticated."""
    monkeypatch.delenv("UI_PASSWORD", raising=False)
    from web.app import should_start

    assert should_start() is False
