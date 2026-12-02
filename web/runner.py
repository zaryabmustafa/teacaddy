"""Manual job runs, executed in the scheduler process.

A manual run uses the SAME record_wrapper as a scheduled one, so it produces an
identical state record and per-run log and shows up in the same history; only
the recorded trigger differs.

There is no cancellation. Terminating a thread mid-mysqldump or mid-git-lfs-pull
risks a corrupt backup, and the isolation needed to kill a run safely
(subprocess per run) was deliberately not chosen. Stopping a run means
restarting the container, which the UI states plainly.
"""

import logging
import threading


class JobRunner:
    """Tracks in-flight manual runs and refuses to start a job twice."""

    _degraded_logged = False

    def __init__(self, scheduler=None) -> None:
        self._scheduler = scheduler
        self._lock = threading.Lock()
        self._running: set[str] = set()

    def is_running(self, name: str) -> bool:
        with self._lock:
            return self._is_running_locked(name)

    def running(self) -> set[str]:
        with self._lock:
            return set(self._running)

    def _is_running_locked(self, name: str) -> bool:
        """True if a manual OR scheduled run of this job is in flight.

        Callers must hold self._lock. APScheduler enforces max_instances=1 for
        scheduled runs, but it knows nothing about manual ones and this registry
        knows nothing about scheduled ones. Checking both is what actually keeps
        a job to one run at a time.
        """
        if name in self._running:
            return True
        return self._scheduler_running(name)

    def _scheduler_running(self, name: str) -> bool:
        """Whether APScheduler currently has an instance of this job executing.

        Never raises: an unreachable scheduler must not block a manual run.
        """
        scheduler = self._scheduler
        if scheduler is None:
            return False
        # ponytail: reads APScheduler 3.x private executor internals
        # (_executors / _instances / _lock) because the public API exposes no
        # "is this job currently executing" query. Verified against the
        # installed apscheduler on 2026-08-11. A library upgrade could rename or
        # remove these; this then degrades to "never blocks" (logged once, see
        # below) rather than crashing, so re-verify after any version bump.
        try:
            for executor in scheduler._executors.values():
                with executor._lock:
                    if executor._instances.get(name, 0) > 0:
                        return True
        except Exception as exc:
            if not JobRunner._degraded_logged:
                JobRunner._degraded_logged = True
                logging.getLogger(__name__).warning(
                    "Cannot read APScheduler executor state (%s: %s). The manual-run "
                    "guard can no longer see scheduled runs, so a manual start will "
                    "not be blocked by a scheduled run of the same job. Re-verify "
                    "the executor internals after any APScheduler upgrade.",
                    type(exc).__name__, exc,
                )
            return False
        return False

    def start(self, name: str, fn) -> bool:
        """Start a manual run. Returns False if that job is already running."""
        from main import record_wrapper

        with self._lock:
            if self._is_running_locked(name):
                return False
            self._running.add(name)

        try:
            wrapped = record_wrapper(name, fn, trigger="manual")

            def target():
                try:
                    wrapped()
                except Exception:
                    # record_wrapper already recorded the failure and re-raised;
                    # swallow here so a crash cannot wedge the job as "running".
                    pass
                finally:
                    with self._lock:
                        self._running.discard(name)

            threading.Thread(target=target, name=f"manual-{name}", daemon=True).start()
        except Exception:
            # Nothing will ever clear the entry if we never got a thread running.
            with self._lock:
                self._running.discard(name)
            raise
        return True
