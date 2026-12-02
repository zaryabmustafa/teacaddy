import threading
import time

import pytest


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_start_runs_the_job(isolated_state):
    from web.runner import JobRunner

    done = threading.Event()
    runner = JobRunner()
    assert runner.start("a-job", done.set) is True
    assert done.wait(timeout=5)


def test_second_start_is_rejected_while_running(isolated_state):
    """Mirrors APScheduler's max_instances=1 rather than working around it."""
    from web.runner import JobRunner

    release = threading.Event()
    started = threading.Event()
    runner = JobRunner()

    def slow():
        started.set()
        release.wait(timeout=5)

    assert runner.start("a-job", slow) is True
    assert started.wait(timeout=5)
    assert runner.is_running("a-job") is True
    assert runner.start("a-job", lambda: None) is False
    release.set()


def test_different_jobs_run_concurrently(isolated_state):
    from web.runner import JobRunner

    release = threading.Event()
    runner = JobRunner()
    assert runner.start("job-a", lambda: release.wait(timeout=5)) is True
    assert runner.start("job-b", lambda: release.wait(timeout=5)) is True
    assert runner.running() == {"job-a", "job-b"}
    release.set()


def test_job_is_removed_from_registry_after_completion(isolated_state):
    from web.runner import JobRunner

    release = threading.Event()
    started = threading.Event()
    runner = JobRunner()

    def slow():
        started.set()
        release.wait(timeout=5)

    runner.start("a-job", slow)
    assert started.wait(timeout=5)
    assert runner.is_running("a-job") is True
    release.set()
    for _ in range(50):
        if not runner.is_running("a-job"):
            break
        time.sleep(0.05)
    assert runner.is_running("a-job") is False


def test_failing_job_is_removed_from_registry(isolated_state):
    """A crashed run must not wedge the job as permanently 'running'."""
    from web.runner import JobRunner

    release = threading.Event()
    started = threading.Event()
    runner = JobRunner()

    def boom():
        started.set()
        release.wait(timeout=5)
        raise RuntimeError("boom")

    runner.start("a-job", boom)
    assert started.wait(timeout=5)
    assert runner.is_running("a-job") is True
    release.set()
    for _ in range(50):
        if not runner.is_running("a-job"):
            break
        time.sleep(0.05)
    assert runner.is_running("a-job") is False


def test_manual_run_records_manual_trigger(isolated_state):
    from web.runner import JobRunner

    runner = JobRunner()
    runner.start("a-job", lambda: None)
    for _ in range(50):
        if not runner.is_running("a-job"):
            break
        time.sleep(0.05)

    import json
    files = list((isolated_state / "a-job").glob("*.json"))
    assert len(files) == 1
    assert json.loads(files[0].read_text())["trigger"] == "manual"


def test_concurrent_start_calls_only_one_wins(isolated_state):
    """The check and the insert must be atomic, or two runs of the same job start.

    APScheduler already guarantees max_instances=1 for scheduled runs; this
    guard is what extends that to manual runs.
    """
    import threading

    from web.runner import JobRunner

    runner = JobRunner()
    release = threading.Event()
    started = []
    barrier = threading.Barrier(8)
    results = []
    results_lock = threading.Lock()

    def job():
        started.append(1)
        release.wait(timeout=5)

    def attempt():
        barrier.wait(timeout=5)
        ok = runner.start("a-job", job)
        with results_lock:
            results.append(ok)

    threads = [threading.Thread(target=attempt) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results.count(True) == 1, f"expected exactly one winner, got {results}"
    assert results.count(False) == 7
    release.set()


def test_start_does_not_wedge_when_record_wrapper_fails(isolated_state, monkeypatch):
    """A failure before the thread exists must not leave the job running."""
    import main

    from web.runner import JobRunner

    def boom(*args, **kwargs):
        raise RuntimeError("construction failed")

    monkeypatch.setattr(main, "record_wrapper", boom)
    runner = JobRunner()
    with pytest.raises(RuntimeError):
        runner.start("a-job", lambda: None)
    assert runner.is_running("a-job") is False


def test_start_does_not_wedge_when_thread_spawn_fails(isolated_state, monkeypatch):
    """Thread exhaustion must not permanently disable a job."""
    import threading

    from web.runner import JobRunner

    def boom(self):
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(threading.Thread, "start", boom)
    runner = JobRunner()
    with pytest.raises(RuntimeError):
        runner.start("a-job", lambda: None)
    assert runner.is_running("a-job") is False


def test_start_refuses_when_scheduler_reports_job_running(isolated_state):
    """A scheduled run in flight must block a manual start of the same job."""
    from web.runner import JobRunner

    class FakeExecutor:
        def __init__(self):
            self._lock = threading.Lock()
            self._instances = {"a-job": 1}

    class FakeScheduler:
        _executors = {"default": FakeExecutor()}

    runner = JobRunner(scheduler=FakeScheduler())
    assert runner.is_running("a-job") is True
    assert runner.start("a-job", lambda: None) is False


def test_unreachable_scheduler_does_not_block_manual_run(isolated_state):
    """A scheduler that errors must not prevent manual runs."""
    from web.runner import JobRunner

    class ExplodingScheduler:
        @property
        def _executors(self):
            raise RuntimeError("scheduler is gone")

    runner = JobRunner(scheduler=ExplodingScheduler())
    assert runner.is_running("a-job") is False
    assert runner.start("a-job", lambda: None) is True


def test_degraded_scheduler_guard_is_logged_once(isolated_state, caplog):
    """A broken guard must be visible in the logs, not silent.

    If APScheduler's internals move, the scheduled-run guard stops working and
    two concurrent runs of the same job become possible again. That must not
    happen quietly.
    """
    import logging as _logging

    from web.runner import JobRunner

    class ExplodingScheduler:
        @property
        def _executors(self):
            raise RuntimeError("internals moved")

    JobRunner._degraded_logged = False
    runner = JobRunner(scheduler=ExplodingScheduler())
    with caplog.at_level(_logging.WARNING):
        assert runner.is_running("a-job") is False
        assert runner.is_running("a-job") is False
        assert runner.is_running("b-job") is False

    warnings = [r for r in caplog.records if r.levelno == _logging.WARNING]
    assert len(warnings) == 1, f"expected exactly one warning, got {len(warnings)}"
    assert "manual-run guard" in warnings[0].getMessage()
    JobRunner._degraded_logged = False
