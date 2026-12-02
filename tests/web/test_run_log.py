import logging
import threading
from pathlib import Path

import pytest


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_run_log_path_sanitizes_colons(isolated_state):
    from shared.run_log import run_log_path

    p = run_log_path("a-job", "2026-08-11T18:40:00.123Z")
    assert p.endswith("2026-08-11T18-40-00.123Z.log")
    assert "a-job" in p


@pytest.mark.parametrize("evil", [
    "../../SECRET",
    "..\\..\\SECRET",
    "../SECRET",
    "/etc/passwd",
    "a/../../../SECRET",
])
def test_run_log_path_rejects_traversal(isolated_state, evil):
    """A crafted run id must not read files outside the state directory.

    Both the ?run= query arg and the log API path segment reach this function
    with user-supplied strings, and _sanitize_filename only rewrites colons.

    "C:\\Windows\\system32\\config\\SAM" is deliberately not in this list:
    _sanitize_filename rewrites the drive colon to a hyphen before the value
    reaches run_log_path, so it arrives as the harmless relative filename
    "C-\\Windows\\system32\\config\\SAM.log" and is correctly accepted, never
    touching the real C:\\Windows. Same category as a still-percent-encoded
    "..%2f..%2fSECRET": dangerous-looking input neutralized before this layer.
    """
    from shared.run_log import run_log_path

    with pytest.raises(ValueError):
        run_log_path("a-job", evil)


def test_run_log_path_rejects_traversal_in_job_name(isolated_state):
    """The job name reaches the same join and must be confined too."""
    from shared.run_log import run_log_path

    with pytest.raises(ValueError):
        run_log_path("../../evil", "2026-08-11T10:00:00.000Z")


def test_run_log_path_still_accepts_normal_values(isolated_state):
    """The guard must not reject legitimate timestamps."""
    from shared.run_log import run_log_path

    p = run_log_path("a-job", "2026-08-11T10:00:00.000Z")
    assert p.endswith("2026-08-11T10-00-00.000Z.log")
    assert "a-job" in p


def test_handler_captures_records_from_any_logger(isolated_state):
    """A root handler catches job loggers because none set propagate=False."""
    from shared.run_log import capture_run_log, run_log_path

    started = "2026-08-11T18:40:00.000Z"
    with capture_run_log("a-job", started):
        logging.getLogger("some.job.module").warning("hello from job")

    text = Path(run_log_path("a-job", started)).read_text(encoding="utf-8")
    assert "hello from job" in text


def test_concurrent_jobs_do_not_cross_contaminate(isolated_state):
    """Two jobs running at once must not write into each other's log."""
    from shared.run_log import capture_run_log, run_log_path

    started = {"A": "2026-08-11T18:40:00.000Z", "B": "2026-08-11T18:40:01.000Z"}
    barrier = threading.Barrier(2)

    def run(name):
        with capture_run_log(name, started[name]):
            barrier.wait(timeout=5)
            for i in range(5):
                logging.getLogger(f"mod.{name}").info(f"line-from-{name}-{i}")

    threads = [threading.Thread(target=run, args=(n,)) for n in ("A", "B")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    a_text = Path(run_log_path("A", started["A"])).read_text(encoding="utf-8")
    b_text = Path(run_log_path("B", started["B"])).read_text(encoding="utf-8")
    assert "line-from-A-0" in a_text
    assert "line-from-B" not in a_text
    assert "line-from-B-0" in b_text
    assert "line-from-A" not in b_text


def test_root_level_is_restored_after_capture(isolated_state):
    """Capture must not permanently mutate global logging state."""
    from shared.run_log import capture_run_log

    root = logging.getLogger()
    before = root.level
    with capture_run_log("a-job", "2026-08-11T18:40:00.000Z"):
        pass
    assert root.level == before


def test_capture_never_raises_when_unavailable(isolated_state, monkeypatch):
    """Log capture must never break a job run."""
    from shared import run_log

    monkeypatch.setattr(run_log.os, "makedirs", lambda *a, **k: (_ for _ in ()).throw(OSError("nope")))
    with run_log.capture_run_log("a-job", "2026-08-11T18:40:00.000Z"):
        logging.getLogger("mod").info("should not explode")


def test_no_handler_leak_when_setup_fails_after_attach(isolated_state, monkeypatch):
    """A failure after addHandler must not leave the handler on the root logger."""
    from shared import run_log

    root = logging.getLogger()
    before_handlers = list(root.handlers)
    before_level = root.level

    real_set_level = logging.Logger.setLevel
    calls = {"n": 0}

    def flaky_set_level(self, level):
        # Fail only the first setLevel on the ROOT logger (the one inside setup),
        # so the restore call in the finally block still works.
        if self is root:
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("simulated failure after addHandler")
        return real_set_level(self, level)

    monkeypatch.setattr(logging.Logger, "setLevel", flaky_set_level)

    with run_log.capture_run_log("a-job", "2026-08-11T18:40:00.000Z"):
        pass

    assert root.handlers == before_handlers, "handler leaked onto root logger"
    assert root.level == before_level
