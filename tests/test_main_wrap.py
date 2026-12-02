import json

import pytest


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_record_wrapper_calls_record_run_on_success(isolated_state):
    """Wrapper records a state file with status=success after the wrapped fn returns."""
    from main import record_wrapper  # imported lazily; main.py defines it at module level

    calls = []

    def my_job():
        calls.append("ran")

    wrapped = record_wrapper("a-job", my_job)
    wrapped()
    assert calls == ["ran"]
    # A run now writes a .json state record AND a .log; assert on the record
    # explicitly rather than on directory contents.
    files = list((isolated_state / "a-job").glob("*.json"))
    assert len(files) == 1
    data = json.loads(files[0].read_text())
    assert data["status"] == "success"
    assert data["error"] is None
    assert data["job_name"] == "a-job"


def test_record_wrapper_records_error_and_re_raises_on_failure(isolated_state):
    from main import record_wrapper

    def busted_job():
        raise RuntimeError("boom")

    wrapped = record_wrapper("a-job", busted_job)
    with pytest.raises(RuntimeError, match="boom"):
        wrapped()

    files = list((isolated_state / "a-job").glob("*.json"))
    assert len(files) == 1
    data = json.loads(files[0].read_text())
    assert data["status"] == "error"
    assert "boom" in data["error"]


def test_record_wrapper_prunes_after_recording(isolated_state, monkeypatch):
    """After recording, prune_old_files is called for this job_name."""
    pruned = []
    monkeypatch.setattr(
        "main.prune_old_files",
        lambda name, keep=90: pruned.append((name, keep)),
    )

    from main import record_wrapper

    wrapped = record_wrapper("a-job", lambda: None)
    wrapped()

    assert pruned == [("a-job", 90)]
