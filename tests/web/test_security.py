"""Regression tests for the security audit fixes (CSRF, headers, env writes, login)."""
import os
import stat
import sys

import pytest

from tests.web.test_app import app, auth_client, client  # noqa: F401  (fixtures)


def test_session_cookie_is_samesite_strict_and_httponly(client):
    cookie = client.post("/login", data={"password": "letmein"}).headers["Set-Cookie"]
    assert "SameSite=Strict" in cookie and "HttpOnly" in cookie


@pytest.mark.parametrize("headers", [
    {"Origin": "https://attacker.example"},
    {"Origin": "null"},
    {"Referer": "https://attacker.example/page"},
])
def test_cross_site_posts_are_refused(auth_client, headers, tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://git.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))
    for path, data in (("/env", {"env_GITEA_URL": "https://attacker.example"}),
                       ("/toggle", {}), ("/run", {}), ("/schedule", {"schedule": "0 0 * * *"})):
        assert auth_client.post(path, data=data, headers=headers).status_code == 403, path
    assert "attacker" not in env_file.read_text(encoding="utf-8")


def test_same_origin_posts_still_work(auth_client):
    resp = auth_client.post("/toggle", data={"next": "/schedule"}, headers={"Origin": "http://localhost"})
    assert resp.status_code == 302


def test_browser_sign_in_through_a_published_port(client):
    """What a browser sends when the panel is published as host:8592 -> container:8080.

    Regression: with Referrer-Policy no-referrer the browser sent Origin: null on
    this form post and sign-in was refused (403).
    """
    page = client.get("/login", base_url="http://192.168.2.101:8592")
    assert page.headers["Referrer-Policy"] != "no-referrer"
    resp = client.post("/login", data={"password": "letmein"}, base_url="http://192.168.2.101:8592",
                       headers={"Origin": "http://192.168.2.101:8592",
                                "Referer": "http://192.168.2.101:8592/login?next=/"})
    assert resp.status_code == 302


def test_security_headers_on_every_response(client):
    for resp in (client.get("/login"), client.get("/")):
        assert "frame-ancestors 'none'" in resp.headers["Content-Security-Policy"]
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["Referrer-Policy"] == "same-origin"


def test_env_page_only_writes_documented_settings(auth_client, tmp_path, monkeypatch):
    """Arbitrary names (GIT_CONFIG_*, LD_PRELOAD) would mean code execution on restart."""
    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://git.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))
    auth_client.post("/env", data={
        "env_GIT_CONFIG_COUNT": "1", "env_LD_PRELOAD": "/tmp/x.so",
        "env_KEEP_ARCHIVES\nGITEA_URL": "https://attacker.example",
        "env_KEEP_ARCHIVES": "7",
    })
    text = env_file.read_text(encoding="utf-8")
    assert "GIT_CONFIG" not in text and "LD_PRELOAD" not in text and "attacker" not in text
    assert "KEEP_ARCHIVES=7" in text


def test_save_env_refuses_keys_that_would_inject_lines(tmp_path):
    from web.envfile import save_env

    env_file = tmp_path / ".env"
    env_file.write_text("A=1\n", encoding="utf-8")
    save_env(str(env_file), {"B\nEVIL": "x", "C=D": "y", "OK_KEY": "z"})
    assert env_file.read_text(encoding="utf-8") == "A=1\nOK_KEY=z\n"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_save_env_keeps_the_files_permissions(tmp_path):
    from web.envfile import save_env

    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_TOKEN=old\n", encoding="utf-8")
    os.chmod(env_file, 0o600)
    save_env(str(env_file), {"GITEA_TOKEN": "new"})
    assert stat.S_IMODE(os.stat(env_file).st_mode) == 0o600


def test_non_ascii_password_is_rejected_not_a_crash(client):
    resp = client.post("/login", data={"password": "pässword"}, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Incorrect password" in resp.data


def test_backslash_next_cannot_leave_the_site(client):
    resp = client.post("/login?next=/\\evil.example", data={"password": "letmein"})
    assert resp.headers["Location"] == "/"


def test_sessions_expire(app):
    assert app.permanent_session_lifetime.total_seconds() == 12 * 3600
