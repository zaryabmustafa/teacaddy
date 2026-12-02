"""The backup job's schedule: a code default plus a writable override.

The image is rebuilt on every deploy, so a schedule edited in the panel lives
in configs/overrides.yaml on a mounted volume instead. The file is keyed by job
name so overrides saved by older multi-job versions keep working.
"""

import os
from datetime import datetime, timedelta, timezone

import yaml
from apscheduler.triggers.cron import CronTrigger
from zoneinfo import ZoneInfo

# External tools read state/<JOB_NAME>/*.json: never rename.
JOB_NAME = "repos-backup-daily"
DISPLAY_NAME = "Nightly backup"
DEFAULT_SCHEDULE = "0 1 * * *"
OVERRIDES_PATH = os.environ.get("OVERRIDES_CONFIG", "configs/overrides.yaml")


def local_tz():
    """The zone schedules run in and times are shown in: TZ, else UTC.

    An unknown TZ falls back to UTC rather than stopping the service.
    """
    try:
        return ZoneInfo(os.environ.get("TZ", "").strip() or "UTC")
    except Exception:
        return timezone.utc


def _read_overrides(path: str) -> dict:
    """Overrides are advisory: a missing or broken file means defaults."""
    try:
        with open(path) as fh:
            data = yaml.safe_load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_job(overrides_path: str = None) -> dict:
    """The job with its override applied. A malformed override is ignored."""
    ov = _read_overrides(overrides_path or OVERRIDES_PATH).get(JOB_NAME)
    ov = ov if isinstance(ov, dict) else {}
    schedule = ov.get("schedule")
    if not validate_cron(schedule)[0]:
        schedule = DEFAULT_SCHEDULE
    return {
        "name": JOB_NAME,
        "display_name": DISPLAY_NAME,
        "schedule": schedule,
        "default_schedule": DEFAULT_SCHEDULE,
        "enabled": bool(ov.get("enabled", True)),
        "overridden": schedule != DEFAULT_SCHEDULE,
    }


WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def schedule_parts(expr: str) -> dict:
    """Read a cron back into the Schedule page's presets.

    "M H * * *" is daily, "M H * * D" (one weekday) is weekly, anything else
    is custom. Minutes and hours must be plain numbers for a preset.
    """
    fields = (expr or "").split()
    if len(fields) == 5 and fields[0].isdigit() and fields[1].isdigit() and fields[2:4] == ["*", "*"]:
        minute, hour = int(fields[0]), int(fields[1])
        if minute < 60 and hour < 24:
            time = f"{hour:02d}:{minute:02d}"
            if fields[4] == "*":
                return {"mode": "daily", "time": time, "weekday": 1}
            if fields[4].isdigit() and int(fields[4]) <= 7:
                return {"mode": "weekly", "time": time, "weekday": int(fields[4]) % 7}
    return {"mode": "custom", "time": "01:00", "weekday": 1}


def build_cron(mode: str, time: str = "", weekday: str = "", custom: str = "") -> str:
    """The cron for a preset; custom passes through. Raises ValueError."""
    if mode == "custom":
        return (custom or "").strip()
    try:
        hour, minute = (int(x) for x in (time or "").split(":")[:2])
    except ValueError:
        raise ValueError("Choose a time") from None
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("Choose a valid time")
    if mode == "daily":
        return f"{minute} {hour} * * *"
    if mode == "weekly":
        if not (weekday or "").isdigit() or not 0 <= int(weekday) <= 6:
            raise ValueError("Choose a day of the week")
        return f"{minute} {hour} * * {int(weekday)}"
    raise ValueError("Choose daily, weekly or custom")


def describe_schedule(expr: str) -> str:
    """"Every day at 1:00 AM", "Every Monday at 9:30 PM", or the cron itself."""
    parts = schedule_parts(expr)
    if parts["mode"] == "custom":
        return f"Custom schedule: {expr}"
    hour, minute = (int(x) for x in parts["time"].split(":"))
    at = f"{hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"
    if parts["mode"] == "daily":
        return f"Every day at {at}"
    return f"Every {WEEKDAYS[parts['weekday']]} at {at}"


def validate_cron(expr) -> tuple[bool, str]:
    """Validate a 5-field cron expression using APScheduler's own parser.

    Accepts any type: a non-string (e.g. an unquoted YAML number) is a
    validation failure, not a crash. Using CronTrigger rather than a hand-rolled
    regex means the UI accepts exactly what the scheduler accepts.
    """
    if not isinstance(expr, str):
        return False, "Schedule must be a text value in quotes"
    if not expr.strip():
        return False, "Enter a cron expression"
    parts = expr.strip().split()
    if len(parts) != 5:
        return False, f"Needs 5 fields, got {len(parts)}"
    try:
        CronTrigger.from_crontab(expr.strip())
    except Exception as exc:
        return False, str(exc) or "Invalid cron expression"
    return True, ""


def next_fires(expr: str, count: int = 5, now: datetime = None) -> list[datetime]:
    """The next `count` fire times, for the schedule editor's preview.

    Each iteration passes the previous fire as `previous_fire_time` AND nudges
    `now` past it. Feeding the result straight back as `now` with previous=None
    makes APScheduler return the same timestamp forever.
    """
    if not validate_cron(expr)[0]:
        return []
    tz = local_tz()
    trigger = CronTrigger.from_crontab(expr.strip(), timezone=tz)
    current = now or datetime.now(tz)
    out: list[datetime] = []
    previous = None
    for _ in range(count):
        try:
            current = trigger.get_next_fire_time(previous, current)
        except Exception:
            # Some valid-looking expressions have no reachable next fire
            # (e.g. "0 0 30 2 *"). Return what we found rather than crash the
            # preview, so the UI can show "no upcoming runs".
            break
        if current is None:
            break
        out.append(current)
        previous = current
        current = current + timedelta(microseconds=1)
    return out


def save_override(schedule: str = None, enabled: bool = None,
                  overrides_path: str = None) -> None:
    """Merge the job's override into the file, leaving other keys untouched."""
    overrides_path = overrides_path or OVERRIDES_PATH
    if schedule is not None:
        ok, reason = validate_cron(schedule)
        if not ok:
            raise ValueError(reason)

    data = _read_overrides(overrides_path)
    entry = data.get(JOB_NAME)
    entry = dict(entry) if isinstance(entry, dict) else {}
    if schedule is not None:
        entry["schedule"] = schedule.strip()
    if enabled is not None:
        entry["enabled"] = bool(enabled)
    data[JOB_NAME] = entry

    os.makedirs(os.path.dirname(os.path.abspath(overrides_path)), exist_ok=True)
    tmp = f"{overrides_path}.tmp"
    with open(tmp, "w") as fh:
        yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=True)
    os.replace(tmp, overrides_path)
