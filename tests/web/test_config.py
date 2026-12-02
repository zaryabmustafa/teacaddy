from datetime import datetime, timezone

import pytest

from web.config import DEFAULT_SCHEDULE, JOB_NAME


@pytest.fixture
def ov(tmp_path):
    return tmp_path / "overrides.yaml"


def test_load_job_without_overrides(ov):
    from web.config import load_job

    job = load_job(str(ov))
    assert job["name"] == JOB_NAME == "repos-backup-daily"  # external readers depend on this name
    assert job["schedule"] == DEFAULT_SCHEDULE
    assert job["enabled"] is True and job["overridden"] is False


def test_override_replaces_schedule_and_can_disable(ov):
    from web.config import load_job

    ov.write_text(f"{JOB_NAME}:\n  schedule: 30 2 * * *\n  enabled: false\n")
    job = load_job(str(ov))
    assert job["schedule"] == "30 2 * * *" and job["overridden"] is True
    assert job["enabled"] is False


@pytest.mark.parametrize("body", [
    "not: [valid",                                  # broken YAML
    f"{JOB_NAME}:\n  schedule: 12345\n",           # unquoted number
    f"{JOB_NAME}:\n  schedule:\n    - 1\n",       # list
    f"{JOB_NAME}: just-a-string\n",                 # entry not a mapping
    "other-job:\n  schedule: 0 0 * * *\n",         # old multi-job entries are ignored
])
def test_bad_overrides_fall_back_to_default(ov, body):
    from web.config import load_job

    ov.write_text(body)
    assert load_job(str(ov))["schedule"] == DEFAULT_SCHEDULE


@pytest.mark.parametrize("expr", ["0 9 * * *", "*/5 * * * *", "0 */2 * * *", "30 2 1 1 0", "0 9 * * 1-5"])
def test_validate_cron_accepts_valid(expr):
    from web.config import validate_cron

    assert validate_cron(expr)[0] is True


@pytest.mark.parametrize("expr", ["", "0 9 * *", "0 9 * * * *", "99 9 * * *", "abc * * * *", "0 25 * * *"])
def test_validate_cron_rejects_invalid(expr):
    from web.config import validate_cron

    ok, reason = validate_cron(expr)
    assert ok is False
    assert reason


def test_next_fires_returns_requested_count():
    from web.config import next_fires

    now = datetime(2026, 8, 11, 18, 40, tzinfo=timezone.utc)
    fires = next_fires("0 9 * * *", count=3, now=now)
    assert len(fires) == 3
    assert all(f.hour == 9 and f.minute == 0 for f in fires)
    assert fires[0] > now
    assert fires[0] < fires[1] < fires[2]


def test_next_fires_invalid_expression_is_empty():
    from web.config import next_fires

    assert next_fires("nonsense") == []


def test_save_override_roundtrip(ov):
    from web.config import load_job, save_override

    ov.write_text("other-job:\n  enabled: false\n")
    save_override(schedule="15 3 * * *", overrides_path=str(ov))
    assert load_job(str(ov))["schedule"] == "15 3 * * *"

    save_override(enabled=False, overrides_path=str(ov))
    job = load_job(str(ov))
    assert job["schedule"] == "15 3 * * *"  # not clobbered
    assert job["enabled"] is False
    assert "other-job" in ov.read_text()   # unrelated keys left alone


def test_save_override_rejects_invalid_cron(ov):
    from web.config import save_override

    with pytest.raises(ValueError):
        save_override(schedule="not a cron", overrides_path=str(ov))


@pytest.mark.parametrize("bad", [12345, ["a"], {"x": 1}, True])
def test_validate_cron_rejects_non_strings(bad):
    from web.config import validate_cron

    ok, reason = validate_cron(bad)
    assert ok is False
    assert reason


def test_next_fires_handles_unreachable_schedule():
    """February 30th never occurs; the preview must not crash."""
    from web.config import next_fires

    assert next_fires("0 0 30 2 *", count=3) == []
