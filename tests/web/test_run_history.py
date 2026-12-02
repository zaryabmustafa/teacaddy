import json
from pathlib import Path

import pytest


@pytest.fixture
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path))
    return tmp_path


def test_record_run_defaults_trigger_to_scheduled(isolated_state):
    from shared.last_run import record_run

    record_run("a-job", "2026-08-11T10:00:00.000Z", "2026-08-11T10:00:05.000Z", "success", None)
    data = json.loads(next((isolated_state / "a-job").iterdir()).read_text())
    assert data["trigger"] == "scheduled"


def test_record_run_accepts_manual_trigger(isolated_state):
    from shared.last_run import record_run

    record_run(
        "a-job", "2026-08-11T10:00:00.000Z", "2026-08-11T10:00:05.000Z",
        "success", None, trigger="manual",
    )
    data = json.loads(next((isolated_state / "a-job").iterdir()).read_text())
    assert data["trigger"] == "manual"


def test_list_runs_returns_newest_first(isolated_state):
    from shared.last_run import list_runs, record_run

    for ts in ("2026-08-09T10:00:00.000Z", "2026-08-11T10:00:00.000Z", "2026-08-10T10:00:00.000Z"):
        record_run("a-job", ts, ts, "success", None)

    runs = list_runs("a-job")
    assert [r["started_at"] for r in runs] == [
        "2026-08-11T10:00:00.000Z",
        "2026-08-10T10:00:00.000Z",
        "2026-08-09T10:00:00.000Z",
    ]


def test_list_runs_unknown_job_is_empty(isolated_state):
    from shared.last_run import list_runs

    assert list_runs("never-ran") == []


def test_list_runs_marks_missing_log(isolated_state):
    """Runs recorded before this feature shipped have JSON but no .log."""
    from shared.last_run import list_runs, record_run

    record_run("a-job", "2026-08-11T10:00:00.000Z", "2026-08-11T10:00:05.000Z", "success", None)
    assert list_runs("a-job")[0]["has_log"] is False


def test_list_runs_skips_corrupt_json(isolated_state):
    from shared.last_run import list_runs, record_run

    record_run("a-job", "2026-08-11T10:00:00.000Z", "2026-08-11T10:00:05.000Z", "success", None)
    (isolated_state / "a-job" / "2026-08-12T10-00-00.000Z.json").write_text("{not json")
    runs = list_runs("a-job")
    assert len(runs) == 1


def test_read_run_log_returns_text_and_offset(isolated_state):
    from shared.last_run import read_run_log
    from shared.run_log import run_log_path

    started = "2026-08-11T10:00:00.000Z"
    p = Path(run_log_path("a-job", started))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"line one\nline two\n")

    text, offset = read_run_log("a-job", started)
    assert text == "line one\nline two\n"
    assert offset == len("line one\nline two\n".encode("utf-8"))

    more, new_offset = read_run_log("a-job", started, offset=offset)
    assert more == ""
    assert new_offset == offset


def test_read_run_log_missing_file(isolated_state):
    from shared.last_run import read_run_log

    assert read_run_log("a-job", "2026-08-11T10:00:00.000Z") == ("", 0)


def test_prune_deletes_log_alongside_json(isolated_state):
    from shared.last_run import prune_old_files, record_run
    from shared.run_log import run_log_path

    for i in range(5):
        ts = f"2026-08-1{i}T10:00:00.000Z"
        record_run("a-job", ts, ts, "success", None)
        Path(run_log_path("a-job", ts)).write_bytes(f"log {i}".encode("utf-8"))

    prune_old_files("a-job", keep=2)

    remaining = sorted(p.name for p in (isolated_state / "a-job").iterdir())
    assert len(remaining) == 4  # 2 runs x (.json + .log)
    assert not any("2026-08-10T" in n for n in remaining)
    assert any("2026-08-14T10-00-00.000Z.log" in n for n in remaining)


def test_run_log_does_not_copy_state_dir_at_import():
    """run_log must read last_run.STATE_DIR at call time, not copy it.

    A module-level `from shared.last_run import STATE_DIR` binds the value once
    at import, so later patching of shared.last_run.STATE_DIR (the documented
    override point, used by every test in this repo) would not reach run_log,
    and runs would write into the real state/ directory during tests.

    Asserting on the module's own namespace makes this independent of whether
    run_log happened to be imported before or after the patch.
    """
    import shared.run_log as run_log

    assert not hasattr(run_log, "STATE_DIR"), (
        "shared/run_log.py has its own STATE_DIR binding, which means it "
        "copied the value at import instead of reading last_run.STATE_DIR"
    )


def test_run_log_path_tracks_patched_state_dir(isolated_state):
    """Patching only the documented override point must affect run_log_path.

    Reloads run_log first so the module is guaranteed to have been imported
    BEFORE the patch, which is the ordering that exposes an import-time copy.
    """
    import importlib

    import shared.run_log as run_log

    importlib.reload(run_log)
    assert str(isolated_state) in run_log.run_log_path(
        "a-job", "2026-08-11T10:00:00.000Z"
    )


def test_list_runs_skips_valid_json_that_is_not_an_object(isolated_state):
    """A file with valid JSON of the wrong shape must skip, not truncate the list.

    A bare `continue` on the wrong-shape file is the difference between losing
    one run and silently reporting that a job has never run.
    """
    from shared.last_run import list_runs, record_run

    for ts in ("2026-08-09T10:00:00.000Z", "2026-08-11T10:00:00.000Z"):
        record_run("a-job", ts, ts, "success", None)
    # Sorts newest-first, so this lands ahead of both real runs.
    (isolated_state / "a-job" / "2026-08-12T10-00-00.000Z.json").write_text("[1,2,3]")

    runs = list_runs("a-job")
    assert len(runs) == 2, "a wrong-shape file truncated the listing"
    assert [r["started_at"] for r in runs] == [
        "2026-08-11T10:00:00.000Z",
        "2026-08-09T10:00:00.000Z",
    ]


def test_prune_removes_orphaned_log_with_no_json(isolated_state):
    """A log left behind by a killed run must still be prunable."""
    from shared.last_run import prune_old_files, record_run
    from shared.run_log import run_log_path

    for i in range(3):
        ts = f"2026-08-1{i}T10:00:00.000Z"
        record_run("a-job", ts, ts, "success", None)
    # A run that started but was killed before record_run wrote its JSON.
    orphan = Path(run_log_path("a-job", "2026-08-05T10:00:00.000Z"))
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(b"partial run\n")

    prune_old_files("a-job", keep=2)

    assert not orphan.exists(), "orphaned log survived pruning"


def test_active_run_finds_a_run_in_flight(isolated_state):
    """A .log with no .json is a run that started but has not finished.

    record_wrapper opens the log immediately but writes the state JSON only in
    its finally block, so this is what lets the panel show a live log instead
    of an empty page until the run ends.
    """
    from pathlib import Path

    from shared.last_run import active_run
    from shared.run_log import run_log_path

    ts = "2026-08-12T23:45:01.123Z"
    p = Path(run_log_path("a-job", ts))
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write("live output\n")

    assert active_run("a-job") == ts


def test_active_run_is_none_once_the_run_is_recorded(isolated_state):
    from pathlib import Path

    from shared.last_run import active_run, record_run
    from shared.run_log import run_log_path

    ts = "2026-08-12T23:45:01.123Z"
    p = Path(run_log_path("a-job", ts))
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write("done\n")
    record_run("a-job", ts, ts, "success", None, "manual")

    assert active_run("a-job") is None


def test_active_run_is_none_for_unknown_job(isolated_state):
    from shared.last_run import active_run

    assert active_run("never-ran") is None
