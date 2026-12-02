"""Settings page (Gitea test) and the Schedule page's presets."""
from unittest.mock import MagicMock, patch

import pytest
import requests

from tests.web.test_app import app, auth_client, client  # noqa: F401  (fixtures)


@pytest.mark.parametrize("cron, parts, text", [
    ("0 1 * * *", {"mode": "daily", "time": "01:00"}, "Every day at 1:00 AM"),
    ("30 21 * * 1", {"mode": "weekly", "time": "21:30", "weekday": 1}, "Every Monday at 9:30 PM"),
    ("0 12 * * 7", {"mode": "weekly", "weekday": 0}, "Every Sunday at 12:00 PM"),
    ("*/15 * * * *", {"mode": "custom"}, "Custom schedule: */15 * * * *"),
    ("0 1 1 * *", {"mode": "custom"}, "Custom schedule: 0 1 1 * *"),
])
def test_schedule_parts_and_summary(cron, parts, text):
    from web.config import describe_schedule, schedule_parts

    got = schedule_parts(cron)
    assert {k: got[k] for k in parts} == parts
    assert describe_schedule(cron) == text


def test_build_cron_round_trips_and_validates():
    from web.config import build_cron

    assert build_cron("daily", "01:00") == "0 1 * * *"
    assert build_cron("weekly", "21:30", "1") == "30 21 * * 1"
    assert build_cron("custom", custom=" 5 4 * * * ") == "5 4 * * *"
    for args in (("daily", ""), ("daily", "25:00"), ("weekly", "01:00", "9"), ("hourly", "01:00")):
        with pytest.raises(ValueError):
            build_cron(*args)


def test_weekly_preset_saves_from_the_page(auth_client):
    from web.config import load_job

    auth_client.post("/schedule", data={"mode": "weekly", "time": "21:30", "weekday": "1"})
    assert load_job()["schedule"] == "30 21 * * 1"
    page = auth_client.get("/schedule").get_data(as_text=True)
    assert "Every Monday at 9:30 PM" in page


def test_settings_page_and_old_env_url(auth_client, tmp_path, monkeypatch):
    # No settings file: read-only, so nothing to test or save.
    monkeypatch.setattr("web.app.ENV_FILE", str(tmp_path / "missing.env"))
    body = auth_client.get("/settings").get_data(as_text=True)
    assert "Access token" in body and "Test connection" not in body

    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://git.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))
    for path in ("/settings", "/env"):
        body = auth_client.get(path).get_data(as_text=True)
        assert "Test connection" in body and "Access token" in body


def _resp(status, total="7"):
    r = MagicMock(status_code=status, ok=200 <= status < 300, headers={"X-Total-Count": total})
    r.json.return_value = []
    return r


@pytest.mark.parametrize("result, ok, words", [
    (_resp(200), True, "7 repositories visible"),
    (_resp(401), False, "rejected the token"),
    (_resp(404), False, "No Gitea API"),
    (requests.exceptions.ConnectionError("x"), False, "Can't reach"),
])
def test_check_gitea_messages(result, ok, words):
    from web.app import check_gitea

    with patch("requests.get", side_effect=[result] if isinstance(result, Exception) else None,
               return_value=None if isinstance(result, Exception) else result):
        got_ok, msg = check_gitea("https://git.example", "bot", "secret-token-123")
    assert got_ok is ok and words in msg and "secret-token-123" not in msg


def test_check_gitea_needs_url_and_token():
    from web.app import check_gitea

    assert check_gitea("git.example", "", "t")[0] is False
    assert check_gitea("https://git.example", "", "")[0] is False


def test_test_connection_uses_typed_values_and_saves_nothing(auth_client, tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://old.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))
    with patch("web.app.check_gitea", return_value=(True, "Connected to new.example: 3 repositories visible.")) as check:
        body = auth_client.post("/settings/test-gitea", data={
            "env_GITEA_URL": "https://new.example", "env_GITEA_TOKEN": "typed-token-xyz"}).get_data(as_text=True)
    assert check.call_args.args[0] == "https://new.example"
    assert check.call_args.args[2] == "typed-token-xyz"
    assert "3 repositories visible" in body
    assert "typed-token-xyz" not in body                       # never echoed back
    assert 'value="https://new.example"' in body               # typed URL kept in the form
    assert env_file.read_text(encoding="utf-8") == "GITEA_URL=https://old.example\n"


def test_compose_values_are_shown_locked(auth_client, tmp_path, monkeypatch):
    """A value set under compose environment: (not in the file) can't be edited:
    compose wins over env_file, so a saved value would never apply."""
    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://git.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))
    monkeypatch.setenv("GITEA_TOKEN", "from-compose-123")
    body = auth_client.get("/settings").get_data(as_text=True)
    assert "From compose" in body
    assert 'name="env_GITEA_TOKEN"' not in body and "from-compose-123" not in body
    assert 'name="env_GITEA_URL"' in body
