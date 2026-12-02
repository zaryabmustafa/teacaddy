"""Rail footer (Gitea connection, version), always-listed settings, local 12-hour time."""
from datetime import datetime, timezone

import pytest

from tests.web.test_app import app, auth_client, client  # noqa: F401  (fixtures)


def test_times_show_as_12_hour_in_tz(monkeypatch):
    from web.app import clock, day, stamp, tz_label

    monkeypatch.setenv("TZ", "Asia/Karachi")
    utc = "2026-12-01T20:00:00.000Z"          # 20:00 UTC = 01:00 PKT next day
    assert clock(utc) == "1:00 AM"
    assert day(utc) == "Dec 2"
    assert stamp(utc) == "Dec 2, 1:00 AM"
    assert clock(datetime(2026, 12, 2, 12, 5, tzinfo=timezone.utc)) == "5:05 PM"
    assert tz_label() == "PKT"


def test_unknown_tz_falls_back_to_utc(monkeypatch):
    from web.app import clock, tz_label

    monkeypatch.setenv("TZ", "Not/AZone")
    assert clock("2026-12-01T00:30:00Z") == "12:30 AM"
    assert tz_label() == "UTC"


def test_schedule_preview_uses_the_schedulers_zone(monkeypatch):
    """The preview used UTC while the scheduler fired in TZ."""
    from web.config import next_fires

    monkeypatch.setenv("TZ", "Asia/Karachi")
    fires = next_fires("0 1 * * *", count=1, now=datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc))
    assert fires[0].utcoffset().total_seconds() == 5 * 3600
    assert (fires[0].hour, fires[0].minute) == (1, 0)


def test_environment_page_always_lists_gitea_settings(auth_client):
    body = auth_client.get("/env").get_data(as_text=True)
    for key in ("GITEA_URL", "GITEA_USERNAME", "GITEA_TOKEN"):
        assert f'name="env_{key}"' in body or f'id="e-{key}"' in body


@pytest.mark.parametrize("env, word", [
    ({}, "Not set up"),
    ({"GITEA_URL": "https://git.example", "GITEA_TOKEN": "tok-SECRET-9f3a"}, "Not checked"),
])
def test_rail_shows_gitea_connection(auth_client, monkeypatch, env, word):
    for k in ("GITEA_URL", "GITEA_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    body = auth_client.get("/").get_data(as_text=True)
    assert word in body
    if env:
        assert 'href="https://git.example"' in body and 'rel="noopener noreferrer"' in body
        assert "tok-SECRET-9f3a" not in body  # never the token


def test_rail_shows_version(auth_client, monkeypatch):
    monkeypatch.setenv("TEACADDY_VERSION", "0.1.3")
    assert ">v0.1.3<" in auth_client.get("/").get_data(as_text=True)
