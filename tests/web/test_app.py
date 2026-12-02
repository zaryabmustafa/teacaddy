import pytest

JOB = "repos-backup-daily"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr("web.app.LOGIN_FAIL_DELAY", 0)
    monkeypatch.setenv("UI_PASSWORD", "letmein")
    monkeypatch.setenv("OVERRIDES_CONFIG", str(tmp_path / "overrides.yaml"))
    monkeypatch.setenv("ENV_FILE", str(tmp_path / ".env"))
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path / "state"))

    import web.config
    monkeypatch.setattr(web.config, "OVERRIDES_PATH", str(tmp_path / "overrides.yaml"))

    from web.app import create_app
    application = create_app()
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_client(app):
    c = app.test_client()
    c.post("/login", data={"password": "letmein"})
    return c


def test_should_start_requires_password(monkeypatch):
    from web.app import should_start

    monkeypatch.delenv("UI_PASSWORD", raising=False)
    assert should_start() is False
    monkeypatch.setenv("UI_PASSWORD", "x")
    assert should_start() is True


def test_dashboard_redirects_when_unauthenticated(client):
    resp = client.get("/")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_run_endpoint_rejects_unauthenticated(client):
    """The dangerous endpoints must not be reachable without a session."""
    resp = client.post("/run")
    assert resp.status_code in (302, 401)


def test_schedule_endpoint_rejects_unauthenticated(client):
    resp = client.post("/schedule", data={"schedule": "0 1 * * *"})
    assert resp.status_code in (302, 401)


def test_login_rejects_wrong_password(client):
    resp = client.post("/login", data={"password": "nope"}, follow_redirects=True)
    assert b"Incorrect password" in resp.data


def test_login_then_dashboard_lists_jobs(auth_client):
    resp = auth_client.get("/")
    assert resp.status_code == 200
    assert b"Nightly backup" in resp.data


def test_runs_page_renders(auth_client):
    resp = auth_client.get("/runs")
    assert resp.status_code == 200
    assert b"Nightly backup" in resp.data


def test_save_schedule_persists_and_rejects_bad_cron(auth_client):
    ok = auth_client.post("/schedule", data={"schedule": "15 3 * * *"},
                          follow_redirects=True)
    assert ok.status_code == 200

    from web.config import load_job
    assert load_job()["schedule"] == "15 3 * * *"

    bad = auth_client.post("/schedule", data={"schedule": "not cron"},
                           follow_redirects=True)
    assert load_job()["schedule"] == "15 3 * * *"  # unchanged
    assert b"Needs 5 fields" in bad.data or b"Invalid" in bad.data


def test_run_conflict_returns_409(auth_client, app, monkeypatch):
    runner = app.config["RUNNER"]
    monkeypatch.setattr(runner, "is_running", lambda name: True)
    assert auth_client.post("/run").status_code == 409


def test_run_query_arg_cannot_traverse(auth_client):
    """The ?run= query arg is not path-normalized by Werkzeug; guard it here."""
    resp = auth_client.get("/runs?run=../../../etc/passwd")
    assert resp.status_code in (200, 404)
    assert b"root:" not in resp.data


def test_log_api_cannot_traverse(auth_client):
    resp = auth_client.get("/api/runs/..%5c..%5cSECRET/log")
    assert resp.status_code in (200, 404)
    if resp.status_code == 200:
        assert resp.get_json()["text"] == ""


def test_log_api_returns_text_and_offset(auth_client, tmp_path):
    from pathlib import Path

    from shared.run_log import run_log_path

    started = "2026-08-11T10:00:00.000Z"
    p = Path(run_log_path(JOB, started))
    p.parent.mkdir(parents=True, exist_ok=True)
    # newline="" avoids platform newline translation: the log is read back in
    # binary mode, so the byte offset assertion below must match raw bytes
    # written, not what a text-mode write would produce on Windows (\r\n).
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write("hello log\n")

    resp = auth_client.get(f"/api/runs/{started}/log")
    assert resp.status_code == 200
    assert resp.get_json()["text"] == "hello log\n"
    assert resp.get_json()["offset"] == 10


def test_env_page_does_not_leak_secret_values(auth_client, tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "hunter2")
    resp = auth_client.get("/env")
    assert resp.status_code == 200
    assert b"hunter2" not in resp.data


def test_log_text_is_escaped_not_rendered(auth_client, tmp_path):
    """Log content is attacker-influenced text; it must never become markup."""
    from pathlib import Path

    from shared.run_log import run_log_path

    started = "2026-08-11T10:00:00.000Z"
    p = Path(run_log_path(JOB, started))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<script>alert(1)</script>\n", encoding="utf-8")

    resp = auth_client.get(f"/runs?run={started}")
    assert b"<script>alert(1)</script>" not in resp.data
    assert b"&lt;script&gt;" in resp.data


def test_env_page_never_renders_panel_password(auth_client, monkeypatch):
    monkeypatch.setenv("UI_PASSWORD", "supersecretpw")
    resp = auth_client.get("/env")
    assert b"supersecretpw" not in resp.data
    assert b"UI_PASSWORD" not in resp.data


def test_env_save_ignores_panel_credentials(auth_client, tmp_path, monkeypatch):
    """A crafted POST must not be able to rewrite the panel's own password."""
    env_file = tmp_path / ".env"
    env_file.write_text("GITEA_URL=https://old.example\n", encoding="utf-8")
    monkeypatch.setattr("web.app.ENV_FILE", str(env_file))

    auth_client.post("/env", data={"env_UI_PASSWORD": "pwned", "env_GITEA_URL": "https://git.example"})

    text = env_file.read_text(encoding="utf-8")
    assert "UI_PASSWORD" not in text
    assert "pwned" not in text
    assert "GITEA_URL=https://git.example" in text


def test_job_detail_marks_placeholder_log(auth_client):
    """A job with no runs must mark its log body as placeholder text.

    The tailer seeds its byte offset from the body's length. If filler text is
    not marked, those characters count as already-read bytes and the first
    chunk of real log output is silently skipped.
    """
    resp = auth_client.get("/runs")
    assert b'data-placeholder="true"' in resp.data


def test_job_detail_marks_real_log_as_not_placeholder(auth_client):
    """A run with captured output must NOT be treated as placeholder."""
    from pathlib import Path

    from shared.run_log import run_log_path

    started = "2026-08-11T10:00:00.000Z"
    p = Path(run_log_path(JOB, started))
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write("real log output\n")

    resp = auth_client.get(f"/runs?run={started}")
    assert b'data-placeholder="false"' in resp.data
    assert b"real log output" in resp.data


def _write_summary(tmp_path, repos):
    import json
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    (state / "repos-summary.json").write_text(json.dumps({"retention": 5, "repos": repos}))


def test_dashboard_without_summary_shows_empty_state(auth_client):
    resp = auth_client.get("/")
    assert resp.status_code == 200
    assert b"No backup summary yet" in resp.data


def test_dashboard_renders_rack_data_and_failure_banner(auth_client, tmp_path):
    _write_summary(tmp_path, [
        {"full_name": "games/broken", "status": "err", "error": "git-lfs pull failed",
         "branch": "main", "archives": [{"name": "2026_11_28_17_42_10.tar.gz", "size": 2048}]},
        {"full_name": "sdk/fine", "status": "new", "error": None, "branch": "main",
         "archives": [{"name": "2026_12_01_18_20_00.tar.gz", "size": 100}]},
    ])
    resp = auth_client.get("/")
    body = resp.data.decode()
    assert "games/broken failed." in body
    assert "2026_11_28_17_42_10.tar.gz" in body
    assert '"vol": "RG001"' in body and '"label": "11-28"' in body
    assert 'aria-label="1 failed"' in body  # rail badge


def test_summary_text_is_escaped_in_rack_data(auth_client, tmp_path):
    _write_summary(tmp_path, [{"full_name": "x/</script><script>alert(1)", "status": "err",
                                "error": "<img src=x>", "archives": []}])
    body = auth_client.get("/").data
    assert b"</script><script>alert(1)" not in body
    assert b"<img src=x>" not in body


def test_named_pages_render(auth_client):
    for path in ("/runs", "/schedule", "/env"):
        assert auth_client.get(path).status_code == 200, path


def test_toggle_returns_to_requested_page_but_never_offsite(auth_client):
    ok = auth_client.post("/toggle", data={"next": "/schedule"})
    assert ok.headers["Location"].endswith("/schedule")
    evil = auth_client.post("/toggle", data={"next": "//evil.example/"})
    assert "evil.example" not in evil.headers["Location"]


def test_login_next_cannot_redirect_offsite(client):
    resp = client.post("/login?next=//evil.example/", data={"password": "letmein"})
    assert "evil.example" not in resp.headers["Location"]
