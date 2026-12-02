"""Per-run log capture.

Job modules bind their loggers at import time (`logger = get_logger(...)` at
module level), so the scheduler cannot swap a job's handler per run. Instead we
attach a handler to the ROOT logger for the duration of a run: every job logger
propagates to root (none set propagate=False), so one handler captures output
from every module a run touches, without editing any file under jobs/.
"""

import contextlib
import logging
import os
import threading

from shared import last_run
from shared.last_run import _sanitize_filename

FORMAT = "%(asctime)s [%(name)s] %(levelname)-5s %(message)s"
DATEFMT = "%Y-%m-%d %H:%M:%S"


class _ThreadFilter(logging.Filter):
    """Only pass records emitted by the thread that owns this run.

    APScheduler runs each job in its own worker thread and manual runs get their
    own thread, so thread identity is a reliable proxy for "this run".

    ponytail: a job that fans out to its own ThreadPoolExecutor would lose its worker threads' lines from the per-run file. They still reach
    stdout and logs/<job>.log. Upgrade path is a contextvars-based filter.
    """

    def __init__(self, thread_id: int) -> None:
        super().__init__()
        self.thread_id = thread_id

    def filter(self, record: logging.LogRecord) -> bool:
        return record.thread == self.thread_id


def run_log_path(job_name: str, started_at: str) -> str:
    """Absolute path of the per-run log, alongside that run's state JSON.

    Reads last_run.STATE_DIR at call time rather than copying it at import, so
    monkeypatching shared.last_run.STATE_DIR (the documented override point)
    affects this module too.

    Raises ValueError if job_name or started_at would escape the job's own
    directory under STATE_DIR. Both reach this function from user-supplied
    request values (the ?run= query arg and the log API path segment), and
    _sanitize_filename only rewrites colons, so without this a crafted value
    reads any .log file on the filesystem. The check is scoped to the job
    directory rather than STATE_DIR as a whole: confining only to STATE_DIR
    would still let "../SECRET" escape into a sibling job's log directory
    (or a file dropped directly under STATE_DIR), since that stays within
    STATE_DIR while leaving the job's own subtree.
    """
    # Neither part is ever a path. Rejecting both separators up front makes the
    # guard identical on Linux, where "\\" is an ordinary filename character.
    if any(sep in str(part) for part in (job_name, started_at) for sep in ("/", "\\")):
        raise ValueError("run log path escapes the state directory")
    root = os.path.abspath(last_run.STATE_DIR)
    job_dir = os.path.abspath(os.path.join(root, job_name))
    if os.path.commonpath([root, job_dir]) != root:
        raise ValueError("run log path escapes the state directory")
    candidate = os.path.abspath(
        os.path.join(job_dir, f"{_sanitize_filename(started_at)}.log")
    )
    if os.path.commonpath([job_dir, candidate]) != job_dir:
        raise ValueError("run log path escapes the job directory")
    return candidate


# The root level is shared by every run in flight. Only the first capture to
# start lowers it and only the last to finish restores it; otherwise one run
# ending restores WARNING while another is still writing INFO lines.
_level_lock = threading.Lock()
_active = 0
_saved_level = logging.NOTSET


def _lower_root_level(root) -> None:
    global _active, _saved_level
    with _level_lock:
        if _active == 0:
            _saved_level = root.level
            if root.level > logging.INFO or root.level == logging.NOTSET:
                root.setLevel(logging.INFO)
        _active += 1


def _restore_root_level(root) -> None:
    global _active
    with _level_lock:
        _active -= 1
        if _active == 0:
            root.setLevel(_saved_level)


@contextlib.contextmanager
def capture_run_log(job_name: str, started_at: str):
    """Capture this thread's log records to the run's .log for the duration.

    Attaches a thread-filtered handler to the ROOT logger and lowers the root
    level to INFO if it is higher, restoring the prior level on exit. Job
    loggers set their own INFO level, but the root logger defaults to WARNING,
    and a record blocked at its originating logger never reaches any handler.

    Never raises: log capture must not break the job it observes.
    """
    root = logging.getLogger()
    handler = None
    attached = False
    lowered = False
    try:
        path = run_log_path(job_name, started_at)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handler = logging.FileHandler(path, mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter(FORMAT, datefmt=DATEFMT))
        handler.setLevel(logging.INFO)
        handler.addFilter(_ThreadFilter(threading.get_ident()))
        root.addHandler(handler)
        attached = True
        _lower_root_level(root)
        lowered = True
    except Exception:
        pass
    try:
        yield
    finally:
        # Handler removal first and each step isolated: a failed level restore
        # must not leave the handler attached to the root logger.
        if attached:
            try:
                root.removeHandler(handler)
            except Exception:
                pass
        if handler is not None:
            try:
                handler.close()
            except Exception:
                pass
        if lowered:
            try:
                _restore_root_level(root)
            except Exception:
                pass
