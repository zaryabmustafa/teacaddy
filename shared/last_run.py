import json
import os
from pathlib import Path

# State files live alongside the existing /app/logs/ directory used by shared/logger.py.
# Computed relative to this file so it works in dev (project root) and in the container
# (/app). Override at runtime by monkeypatching shared.last_run.STATE_DIR in tests.
STATE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "state")
)


def _sanitize_filename(timestamp: str) -> str:
    """ISO timestamps contain colons; replace with hyphens for cross-FS safety."""
    return timestamp.replace(":", "-")


def record_run(
    job_name: str,
    started_at: str,
    finished_at: str,
    status: str,
    error: str | None,
    trigger: str = "scheduled",
) -> None:
    """Atomically write a per-run state file under STATE_DIR/<job_name>/.

    Atomic = write to <name>.tmp + os.replace() so a reader never sees a half-written file.
    Never raises — recorder failures must not break the job itself.
    Callers MUST pass UTC ISO 8601 timestamps; the lexicographic sort in
    prune_old_files relies on fixed-width same-TZ strings.
    """
    try:
        job_dir = Path(STATE_DIR) / job_name
        job_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{_sanitize_filename(started_at)}.json"
        final_path = job_dir / filename
        tmp_path = job_dir / f"{filename}.tmp"

        payload = {
            "job_name": job_name,
            "started_at": started_at,
            "finished_at": finished_at,
            "status": status,
            "error": error,
            "trigger": trigger,
        }
        tmp_path.write_text(json.dumps(payload))
        os.replace(tmp_path, final_path)
    except Exception:
        # State recording must not break the job. Swallow and continue.
        pass


def prune_old_files(job_name: str, keep: int = 20) -> None:
    """Delete all but the `keep` most recent runs for a job. Never raises.

    A run is a (.json, .log) pair sharing a stem. Stems are collected from BOTH
    extensions, so a log orphaned by a process killed between capture start and
    the record_run write is still eligible for pruning.
    """
    try:
        job_dir = Path(STATE_DIR) / job_name
        if not job_dir.exists():
            return
        stems = sorted({p.stem for p in job_dir.iterdir()
                        if p.suffix in (".json", ".log")})
        if len(stems) <= keep:
            return
        for stem in stems[:-keep]:
            for suffix in (".json", ".log"):
                try:
                    (job_dir / f"{stem}{suffix}").unlink()
                except OSError:
                    pass
    except Exception:
        pass


def list_runs(job_name: str) -> list[dict]:
    """Every recorded run for a job, newest first. Never raises.

    Corrupt or partially-written files are skipped rather than failing the list.
    """
    out: list[dict] = []
    try:
        job_dir = Path(STATE_DIR) / job_name
        if not job_dir.exists():
            return []
        for path in sorted(job_dir.glob("*.json"), key=lambda p: p.name, reverse=True):
            try:
                data = json.loads(path.read_text())
                if not isinstance(data, dict):
                    continue
                data.setdefault("trigger", "scheduled")
                data["has_log"] = path.with_suffix(".log").exists()
                out.append(data)
            except (OSError, ValueError):
                continue
    except Exception:
        return out
    return out


def active_run(job_name: str) -> str | None:
    """The started_at of a run that has begun but not finished, or None.

    record_wrapper opens the .log as the run starts but writes the .json only in
    its finally block, so a .log with no matching .json is a run in flight. That
    is what lets the panel show a live log immediately instead of waiting for
    the run to end. Never raises.
    """
    try:
        job_dir = Path(STATE_DIR) / job_name
        if not job_dir.exists():
            return None
        orphans = [
            p for p in job_dir.glob("*.log")
            if not p.with_suffix(".json").exists()
        ]
        if not orphans:
            return None
        # Newest by filename: the timestamps are fixed-width UTC ISO 8601, so
        # lexicographic order is chronological (same guarantee prune relies on).
        newest = max(orphans, key=lambda p: p.name)
        # Undo _sanitize_filename: only the time separators were hyphenated.
        stem = newest.stem
        date_part, _, time_part = stem.partition("T")
        return f"{date_part}T{time_part.replace('-', ':')}" if time_part else stem
    except Exception:
        return None


def read_run_log(job_name: str, started_at: str, offset: int = 0) -> tuple[str, int]:
    """Read a run log from `offset` bytes. Returns (text, new_offset).

    Byte offsets let the UI tail a growing log by asking only for what it has
    not seen. A missing log (runs recorded before this feature) returns ("", 0).
    """
    from shared.run_log import run_log_path

    try:
        path = run_log_path(job_name, started_at)
        if not os.path.exists(path):
            return "", 0
        with open(path, "rb") as fh:
            fh.seek(offset)
            chunk = fh.read()
            return chunk.decode("utf-8", errors="replace"), offset + len(chunk)
    except Exception:
        return "", offset
