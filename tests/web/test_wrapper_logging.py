import json
import logging

import pytest


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_wrapper_writes_run_log(isolated_state):
    from main import record_wrapper

    def job():
        logging.getLogger("some.module").info("work happened")

    record_wrapper("a-job", job)()

    logs = list((isolated_state / "a-job").glob("*.log"))
    assert len(logs) == 1
    assert "work happened" in logs[0].read_text(encoding="utf-8")


def test_wrapper_captures_log_on_failure(isolated_state):
    """A failing run's log is the most important one to keep."""
    from main import record_wrapper

    def job():
        logging.getLogger("some.module").error("about to explode")
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        record_wrapper("a-job", job)()

    logs = list((isolated_state / "a-job").glob("*.log"))
    assert "about to explode" in logs[0].read_text(encoding="utf-8")


def test_wrapper_records_trigger(isolated_state):
    from main import record_wrapper

    record_wrapper("a-job", lambda: None, trigger="manual")()
    data = json.loads(next((isolated_state / "a-job").glob("*.json")).read_text())
    assert data["trigger"] == "manual"


def test_wrapper_detaches_handler_after_run(isolated_state):
    """A leaked root handler would capture every later run forever."""
    from main import record_wrapper

    before = len(logging.getLogger().handlers)
    record_wrapper("a-job", lambda: None)()
    assert len(logging.getLogger().handlers) == before


def test_wrapper_survives_log_capture_failure(isolated_state, monkeypatch):
    """If capture can't start, the job must still run and still be recorded."""
    import contextlib

    import main

    @contextlib.contextmanager
    def broken_capture(*args, **kwargs):
        yield  # capture unavailable, but must not break the run

    monkeypatch.setattr(main, "capture_run_log", broken_capture)
    calls = []
    main.record_wrapper("a-job", lambda: calls.append("ran"))()
    assert calls == ["ran"]
    assert len(list((isolated_state / "a-job").glob("*.json"))) == 1


def test_log_capture_is_closed_before_state_json_is_written(isolated_state):
    """Capture must fully exit before record_run writes the state JSON.

    A reader that sees the .json must be able to trust the .log beside it is
    complete. Asserting on log CONTENT cannot detect a violation, because
    FileHandler flushes on every record: content is on disk while the handler
    is still open. Handler attachment is the observable that actually changes.
    """
    import logging

    import main

    root = logging.getLogger()
    observed = {}
    real_record_run = main.record_run

    def spy(job_name, started, finished, status, error, trigger="scheduled"):
        observed["handlers_during_record_run"] = list(root.handlers)
        return real_record_run(job_name, started, finished, status, error, trigger)

    handlers_before = list(root.handlers)
    main.record_run = spy
    try:
        main.record_wrapper("a-job", lambda: logging.getLogger("m").info("x"))()
    finally:
        main.record_run = real_record_run

    assert observed["handlers_during_record_run"] == handlers_before, (
        "the run-log handler was still attached when record_run ran, "
        "so capture had not exited before the state JSON was written"
    )
