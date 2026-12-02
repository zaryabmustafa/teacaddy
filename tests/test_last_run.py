import json

import pytest

from shared.last_run import record_run, prune_old_files


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    """Point STATE_DIR at a tmp_path for the duration of the test."""
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_record_run_writes_a_json_file_with_expected_shape(isolated_state):
    record_run(
        job_name="skan-update-daily",
        started_at="2026-05-20T18:00:00.000Z",
        finished_at="2026-05-20T18:00:42.500Z",
        status="success",
        error=None,
    )
    job_dir = isolated_state / "skan-update-daily"
    files = list(job_dir.iterdir())
    assert len(files) == 1
    data = json.loads(files[0].read_text())
    assert data == {
        "job_name": "skan-update-daily",
        "started_at": "2026-05-20T18:00:00.000Z",
        "finished_at": "2026-05-20T18:00:42.500Z",
        "status": "success",
        "error": None,
        "trigger": "scheduled",
    }


def test_record_run_records_error_message_when_status_is_error(isolated_state):
    record_run(
        job_name="db-backup-daily",
        started_at="2026-05-20T02:00:00.000Z",
        finished_at="2026-05-20T02:00:05.000Z",
        status="error",
        error="pg_dump exited 1: connection refused",
    )
    job_dir = isolated_state / "db-backup-daily"
    data = json.loads(list(job_dir.iterdir())[0].read_text())
    assert data["status"] == "error"
    assert data["error"] == "pg_dump exited 1: connection refused"


def test_record_run_filename_uses_started_at_timestamp(isolated_state):
    """File names sort lexicographically by start time — important for prune_old_files."""
    record_run("a-job", "2026-05-20T01:00:00.000Z", "2026-05-20T01:00:01.000Z", "success", None)
    record_run("a-job", "2026-05-20T02:00:00.000Z", "2026-05-20T02:00:01.000Z", "success", None)
    files = sorted((isolated_state / "a-job").iterdir())
    assert "2026-05-20T01" in files[0].name
    assert "2026-05-20T02" in files[1].name


def test_record_run_atomic_write_no_partial_files_on_disk(isolated_state):
    """Final file should never have .tmp suffix even mid-write — verify only the final exists."""
    record_run("a-job", "2026-05-20T01:00:00.000Z", "2026-05-20T01:00:01.000Z", "success", None)
    files = list((isolated_state / "a-job").iterdir())
    assert all(not f.name.endswith(".tmp") for f in files)


def test_prune_old_files_keeps_only_n_newest(isolated_state):
    for i in range(25):
        record_run(
            "a-job",
            started_at=f"2026-05-20T{i:02d}:00:00.000Z" if i < 24 else "2026-05-21T00:00:00.000Z",
            finished_at=f"2026-05-20T{i:02d}:00:01.000Z" if i < 24 else "2026-05-21T00:00:01.000Z",
            status="success",
            error=None,
        )
    prune_old_files("a-job", keep=20)
    remaining = sorted((isolated_state / "a-job").iterdir())
    assert len(remaining) == 20
    # Oldest 5 are gone — the surviving oldest is hour 05
    assert "2026-05-20T05" in remaining[0].name


def test_prune_old_files_noop_when_below_threshold(isolated_state):
    for i in range(3):
        record_run(
            "a-job",
            started_at=f"2026-05-20T{i:02d}:00:00.000Z",
            finished_at=f"2026-05-20T{i:02d}:00:01.000Z",
            status="success",
            error=None,
        )
    prune_old_files("a-job", keep=20)
    assert len(list((isolated_state / "a-job").iterdir())) == 3


def test_prune_old_files_noop_when_job_dir_missing(isolated_state):
    # Should not raise
    prune_old_files("nonexistent-job", keep=20)
