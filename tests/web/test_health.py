"""The /healthz endpoint behind Docker's HEALTHCHECK, and the logger fallback."""
import logging

from tests.web.test_app import app, client  # noqa: F401  (fixtures)


class FakeScheduler:
    def __init__(self, running=True, has_job=True):
        self.running, self.has_job = running, has_job

    def get_job(self, name):
        return object() if self.has_job else None


def _app_with(scheduler, monkeypatch, tmp_path):
    monkeypatch.setenv("UI_PASSWORD", "letmein")
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path / "state"))
    from web.app import create_app
    return create_app(scheduler).test_client()


def test_healthz_needs_no_login(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_healthz_is_ok_while_the_scheduler_runs(monkeypatch, tmp_path):
    assert _app_with(FakeScheduler(), monkeypatch, tmp_path).get("/healthz").status_code == 200


def test_healthz_fails_when_the_scheduler_stopped(monkeypatch, tmp_path):
    for sched in (FakeScheduler(running=False), FakeScheduler(has_job=False)):
        assert _app_with(sched, monkeypatch, tmp_path).get("/healthz").status_code == 503


def test_unwritable_log_file_falls_back_to_console(monkeypatch, caplog):
    """A logs/ folder owned by another user used to crash the service at import."""
    from shared.logger import get_logger

    def refuse(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(logging, "FileHandler", refuse)
    with caplog.at_level(logging.WARNING):
        log = get_logger("health-test-logger", "nope.log")
    assert [type(h) for h in log.handlers] == [logging.StreamHandler]
    assert "console only" in caplog.text
