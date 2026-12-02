"""Flask control panel for the backup job, served from the scheduler process."""

import functools
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from pathlib import Path

from flask import (Flask, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from shared import last_run
from shared.last_run import active_run, list_runs, read_run_log
from web.config import (WEEKDAYS, build_cron, describe_schedule, load_job, local_tz,
                        next_fires, save_override, schedule_parts, validate_cron)
from web.envfile import EDITABLE, env_view, load_env, save_env
from web.runner import JobRunner

ENV_FILE = os.environ.get("ENV_FILE", "config/.env")

# ponytail: a fixed pause after a wrong password slows guessing to ~1/s per
# connection; per-client lockout if this is ever exposed beyond a private network.
LOGIN_FAIL_DELAY = 1.0

# Fonts come from Google Fonts; everything else is this origin only. Inline
# style attributes are allowed (templates and the rack use them); scripts are not.
CSP = ("default-src 'self'; script-src 'self'; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    # same-origin, not no-referrer: under no-referrer browsers send
    # "Origin: null" even on our own form posts, which the CSRF check refuses.
    "Referrer-Policy": "same-origin",
}


def should_start() -> bool:
    """The UI runs only when a password is configured.

    Defaulting to an open panel is unacceptable: the buttons behind it start
    a full backup run and rewrite the credentials file.
    A missing password disables the UI, never the auth.
    """
    return bool(os.environ.get("UI_PASSWORD"))


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("authed"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "unauthorized"}), 401
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped




def _back(default: str) -> str:
    """Where a form post returns to: its own page if it said so, else default.

    Only same-site paths are honoured, so `next` cannot redirect off-site.
    """
    target = request.form.get("next", "")
    return target if _same_site_path(target) else default


def _same_site_path(target: str) -> bool:
    return target.startswith("/") and not target.startswith(("//", "/\\"))


def _cross_site_post() -> bool:
    """True when a state-changing request comes from another site.

    Browsers send Origin on cross-site POSTs (Referer as a fallback). Requests
    with neither are non-browser clients, which carry no ambient cookie risk.
    """
    source = request.headers.get("Origin") or request.headers.get("Referer")
    if not source or source == "null":
        return source == "null"
    return urlsplit(source).netloc != request.host


def _parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def load_summary() -> dict | None:
    """The backup job's per-repo summary, or None before its first run."""
    try:
        from backup import SUMMARY_FILE
        data = json.loads((Path(last_run.STATE_DIR) / SUMMARY_FILE).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("repos"), list) else None


def repo_rows(summary: dict | None) -> list[dict]:
    """Flatten the summary into what the rack renders.

    Volsers (RG001...) follow the job's own owner/name order, so they are
    stable until a repository is added or removed.
    """
    rows = []
    for i, repo in enumerate((summary or {}).get("repos", []), start=1):
        if not isinstance(repo, dict) or "/" not in str(repo.get("full_name", "")):
            continue
        owner, name = repo["full_name"].split("/", 1)
        archives = []
        for a in repo.get("archives") or []:
            stamp = str(a.get("name", "")).removesuffix(".tar.gz")
            try:
                when = datetime.strptime(stamp, "%Y_%m_%d_%H_%M_%S")
            except ValueError:
                continue
            archives.append({
                "name": a["name"], "size": int(a.get("size") or 0),
                "label": when.strftime("%m-%d"),
                "when": f"{when:%b} {when.day}, {when.hour % 12 or 12}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}",
                "sort": when.isoformat(),
            })
        latest = archives[0] if archives else None
        rows.append({
            "vol": f"RG{i:03d}", "owner": owner, "name": name,
            "status": repo.get("status") if repo.get("status") in ("ok", "new", "err") else "ok",
            "error": repo.get("error"), "branch": repo.get("branch") or "",
            "archives": archives,
            "latest": latest["when"] if latest else "",
            "latest_sort": latest["sort"] if latest else "",
            "size": latest["size"] if latest else 0,
        })
    return rows


def gitea_status(summary: dict | None) -> dict:
    """What the rail says about the Gitea connection.

    Read from the live process environment (what the running job uses), and
    from the last run: a finished summary means the API answered; a last run
    that failed before writing one means it didn't.
    """
    url = os.environ.get("GITEA_URL", "").rstrip("/")
    if not url or not os.environ.get("GITEA_TOKEN"):
        return {"state": "unset", "word": "Not set up", "url": "", "host": ""}
    host = urlsplit(url).netloc.rsplit("@", 1)[-1] or url
    runs = list_runs(load_job()["name"])
    last = runs[0] if runs else None
    if last and last["status"] == "error":
        return {"state": "err", "word": "Unreachable", "url": url, "host": host,
                "note": last.get("error") or ""}
    if summary is not None:
        return {"state": "ok", "word": "Connected", "url": url, "host": host,
                "note": f"{len(summary.get('repos', []))} repositories"}
    return {"state": "wait", "word": "Not checked", "url": url, "host": host,
            "note": "Checked at the next run"}


def _local(value):
    """A datetime (or ISO string) in the display zone. Naive means UTC."""
    dt = _parse_ts(value) if isinstance(value, str) else value
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(local_tz())


def clock(value) -> str:
    """12-hour time, e.g. "8:05 PM"."""
    dt = _local(value)
    return f"{dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}" if dt else ""


def day(value) -> str:
    """Short date, e.g. "Dec 2"."""
    dt = _local(value)
    return f"{dt:%b} {dt.day}" if dt else ""


def stamp(value) -> str:
    """Date and time, e.g. "Dec 2, 8:05 PM"."""
    return f"{day(value)}, {clock(value)}" if _local(value) else ""


def tz_label() -> str:
    """The zone's abbreviation (PKT), or its name when it has none."""
    name = datetime.now(local_tz()).tzname() or "UTC"
    return name if name.isalpha() else str(local_tz())


def check_gitea(url: str, username: str, token: str) -> tuple[bool, str]:
    """Ask Gitea whether this URL and token can list repositories.

    Uses only the repository API (the token needs nothing else) and never
    returns the token in its message.
    """
    import requests

    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return False, "Enter the server URL, starting with https:// (or http://)."
    if not token:
        return False, "Enter a token. In Gitea: Settings, then Applications, with Repository: Read."
    try:
        resp = requests.get(f"{url}/api/v1/repos/search", params={"limit": 1},
                            headers={"Authorization": f"token {token}", "Accept": "application/json"},
                            timeout=10)
    except requests.exceptions.SSLError:
        return False, f"Reached {urlsplit(url).netloc}, but its HTTPS certificate was rejected."
    except requests.exceptions.RequestException:
        return False, f"Can't reach {urlsplit(url).netloc}. Check the URL, and that this server can reach it."
    if resp.status_code in (401, 403):
        return False, "Gitea rejected the token. Check it, and that it has Repository: Read."
    if resp.status_code == 404:
        return False, "No Gitea API at that URL. Use the address you open Gitea at, without /api."
    if not resp.ok:
        return False, f"Gitea answered {resp.status_code}. Try again, or check the server's logs."
    try:
        resp.json()
    except ValueError:
        return False, "That URL answered, but not like Gitea. Check the address."
    total = resp.headers.get("X-Total-Count", "")
    seen = f"{total} repositories visible" if total.isdigit() else "repositories visible"
    who = f" as {username}" if username else ""
    return True, f"Connected to {urlsplit(url).netloc}{who}: {seen}."


def _fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.2f} TB"


def _duration(run: dict) -> str:
    start, end = _parse_ts(run.get("started_at")), _parse_ts(run.get("finished_at"))
    if not start or not end:
        return ""
    secs = int((end - start).total_seconds())
    return f"{secs // 60}m {secs % 60:02d}s" if secs >= 60 else f"{secs}s"


def create_app(scheduler=None) -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("UI_SECRET_KEY") or secrets.token_hex(32)
    app.config.update(
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_HTTPONLY=True,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    )
    runner = JobRunner(scheduler=scheduler)
    app.config["RUNNER"] = runner

    app.jinja_env.filters["bytes"] = _fmt_bytes
    app.jinja_env.filters["duration"] = _duration
    app.jinja_env.filters["ts"] = _parse_ts
    app.jinja_env.filters.update(clock=clock, day=day, stamp=stamp)
    app.jinja_env.globals["tz_label"] = tz_label

    @app.before_request
    def refuse_cross_site_posts():
        if request.method not in ("GET", "HEAD", "OPTIONS") and _cross_site_post():
            abort(403)

    @app.after_request
    def security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.context_processor
    def rail_context():
        if not session.get("authed"):
            return {}
        summary = load_summary()
        rows = repo_rows(summary)
        return {
            "failed_count": sum(1 for r in rows if r["status"] == "err"),
            "gitea": gitea_status(summary),
            "version": os.environ.get("TEACADDY_VERSION", "dev"),
            "backup_dir": os.environ.get("BACKUP_DIR", "/backups/repositories"),
        }

    @app.get("/healthz")
    def healthz():
        """For Docker's HEALTHCHECK: is the scheduler alive with the job on it?

        Unauthenticated on purpose and says nothing about the repositories. A
        failed backup is not an unhealthy service; the panel and Discord report it.
        """
        name = load_job()["name"]
        if scheduler is not None and not (scheduler.running and scheduler.get_job(name)):
            return jsonify({"status": "unhealthy", "scheduler": "stopped"}), 503
        return jsonify({"status": "ok"})

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            expected = os.environ.get("UI_PASSWORD", "")
            supplied = request.form.get("password", "")
            if expected and secrets.compare_digest(supplied.encode(), expected.encode()):
                session.clear()
                session.permanent = True
                session["authed"] = True
                nxt = request.args.get("next") or ""
                return redirect(nxt if _same_site_path(nxt) else url_for("dashboard"))
            time.sleep(LOGIN_FAIL_DELAY)
            flash("Incorrect password", "error")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        job = load_job()
        runner = current_app.config["RUNNER"]
        runs = list_runs(job["name"])
        summary = load_summary()
        rows = repo_rows(summary)
        failed = [r for r in rows if r["status"] == "err"]
        return render_template(
            "repos.html", job=job, rows=rows, failed=failed,
            has_summary=summary is not None,
            counts={s: sum(1 for r in rows if r["status"] == s) for s in ("ok", "new", "err")},
            archive_count=sum(len(r["archives"]) for r in rows),
            disk=sum(a["size"] for r in rows for a in r["archives"]),
            retention=(summary or {}).get("retention", 5),
            last=runs[0] if runs else None,
            nights=list(reversed(runs[:90])),
            next_fire=_next_fire(scheduler, job),
            running=runner.is_running(job["name"]),
            live_run=active_run(job["name"]),
        )

    @app.get("/runs")
    @login_required
    def runs_page():
        job = load_job()
        runner = current_app.config["RUNNER"]
        name = job["name"]
        runs = list_runs(name)
        # A run in flight has a .log but no .json yet (record_run writes in the
        # finally), so prefer it: otherwise the page shows nothing until the run
        # ends, which is exactly when someone is watching.
        selected = (
            request.args.get("run")
            or active_run(name)
            or (runs[0]["started_at"] if runs else None)
        )
        log_text = read_run_log(name, selected)[0] if selected else ""
        selected_run = next((r for r in runs if r["started_at"] == selected), None)
        return render_template(
            "runs.html", job=job, runs=runs, selected=selected,
            selected_run=selected_run, log_text=log_text,
            running=runner.is_running(name),
        )

    @app.get("/schedule")
    @login_required
    def schedule_page():
        job = load_job()
        return render_template(
            "schedule.html", job=job, fires=next_fires(job["schedule"]) if job["enabled"] else [],
            next_fire=_next_fire(scheduler, job), parts=schedule_parts(job["schedule"]),
            summary=describe_schedule(job["schedule"]), weekdays=WEEKDAYS,
        )

    @app.post("/run")
    @login_required
    def run_job():
        job = load_job()
        name = job["name"]
        back = _back(url_for("runs_page"))
        runner = current_app.config["RUNNER"]
        if runner.is_running(name):
            return jsonify({"error": "already running"}), 409
        try:
            import backup
            started = runner.start(name, backup.main)
        except Exception as exc:
            # A failure to start at all is different from "already running":
            # surface it instead of letting Flask render a 500 stack trace.
            flash(f"Could not start {job['display_name']}: {exc}", "error")
            return redirect(back)
        if not started:
            return jsonify({"error": "already running"}), 409
        flash(f"{job['display_name']} started. It can't be cancelled from here.", "ok")
        return redirect(back)

    @app.post("/schedule")
    @login_required
    def set_schedule():
        name = load_job()["name"]
        back = _back(url_for("schedule_page"))
        mode = request.form.get("mode", "custom")
        try:
            schedule = build_cron(mode, request.form.get("time", ""), request.form.get("weekday", ""),
                                  request.form.get("schedule", ""))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(back)
        ok, reason = validate_cron(schedule)
        if not ok:
            flash(reason, "error")
            return redirect(back)

        save_override(schedule=schedule)
        if scheduler is not None:
            from apscheduler.triggers.cron import CronTrigger
            try:
                scheduler.reschedule_job(
                    name, trigger=CronTrigger.from_crontab(schedule.strip())
                )
            except Exception as exc:
                flash(f"Saved, but live reschedule failed: {exc}", "error")
                return redirect(back)
        flash(f"Schedule saved: {describe_schedule(schedule).lower()}.", "ok")
        return redirect(back)

    @app.post("/toggle")
    @login_required
    def toggle_job():
        job = load_job()
        name = job["name"]
        back = _back(url_for("dashboard"))
        enabled = not job["enabled"]
        save_override(enabled=enabled)
        if scheduler is not None:
            try:
                (scheduler.resume_job if enabled else scheduler.pause_job)(name)
            except Exception as exc:
                flash(f"Saved, but scheduler update failed: {exc}", "error")
                return redirect(back)
        flash("Nightly backups resumed." if enabled else
              "Nightly backups paused. Run backup now still works.", "ok")
        return redirect(back)

    @app.get("/api/runs/<started>/log")
    @login_required
    def run_log_api(started):
        runner = current_app.config["RUNNER"]
        name = load_job()["name"]
        offset = request.args.get("offset", default=0, type=int)
        text, new_offset = read_run_log(name, started, offset=offset)
        return jsonify({
            "text": text,
            "offset": new_offset,
            "running": runner.is_running(name),
        })

    @app.get("/settings")
    @app.get("/env")
    @login_required
    def env_page():
        return _settings_view()

    def _settings_view(test=None, typed=None):
        _, writable = load_env(ENV_FILE)
        rows = env_view(ENV_FILE)
        return render_template(
            "settings.html", rows={r["key"]: r for r in rows},
            other=[r for r in rows if not r["editable"]],
            writable=writable, env_path=ENV_FILE, test=test, typed=typed or {},
            pending=sum(1 for r in rows if r["pending"]),
        )

    @app.post("/settings/test-gitea")
    @login_required
    def test_gitea():
        """Check the typed (else saved) Gitea settings without saving them."""
        saved, _ = load_env(ENV_FILE)
        pick = lambda key: (request.form.get(f"env_{key}") or saved.get(key) or os.environ.get(key, ""))
        ok, message = check_gitea(pick("GITEA_URL"), pick("GITEA_USERNAME"), pick("GITEA_TOKEN"))
        typed = {k[4:]: v for k, v in request.form.items()
                 if k.startswith("env_") and k[4:] in EDITABLE and "TOKEN" not in k and "WEBHOOK" not in k}
        return _settings_view(test={"ok": ok, "message": message}, typed=typed)

    @app.post("/settings")
    @app.post("/env")
    @login_required
    def env_save():
        _, writable = load_env(ENV_FILE)
        if not writable:
            flash(f"{ENV_FILE} is not mounted, so it cannot be saved.", "error")
            return redirect(url_for("env_page"))

        # Only documented settings: arbitrary names (GIT_*, LD_*, PYTHON*) would
        # turn a panel session into code execution on the next restart.
        updates = {
            key[4:]: value
            for key, value in request.form.items()
            if key.startswith("env_") and value != "" and key[4:] in EDITABLE
        }
        try:
            save_env(ENV_FILE, updates)
        except OSError as exc:
            flash(f"Could not write {ENV_FILE}: {exc}", "error")
            return redirect(url_for("env_page"))
        flash(f"{len(updates)} value(s) saved to {ENV_FILE}. Restart the container to apply.", "warn")
        return redirect(url_for("env_page"))

    return app


def _next_fire(scheduler, job: dict):
    """Next fire time from the live scheduler, or computed if none is attached.

    APScheduler reports next_run_time=None for a paused job, which the UI
    renders as "Paused" rather than a time.
    """
    if scheduler is not None:
        try:
            sched_job = scheduler.get_job(job["name"])
            if sched_job is not None:
                return getattr(sched_job, "next_run_time", None)
        except Exception:
            pass
    if not job["enabled"]:
        return None
    fires = next_fires(job["schedule"], count=1)
    return fires[0] if fires else None
