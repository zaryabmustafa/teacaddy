import pytest
import requests
from unittest.mock import patch, MagicMock

import backup as app


def _commit_response(date_str="2026-05-01T00:00:00+00:00"):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = [{"commit": {"author": {"date": date_str}}}]
    return resp


def test_commit_fetch_retries_then_succeeds():
    """A transient read timeout should be retried, not fatal."""
    timeout = requests.exceptions.ReadTimeout("read timed out")
    with patch("backup.time.sleep"), \
         patch("backup.requests.get",
               side_effect=[timeout, timeout, _commit_response()]) as get:
        ts = app.get_last_commit_timestamp("https://gitea", "tok", "owner", "204", "main")

    assert ts == "2026-05-01T00:00:00+00:00"
    assert get.call_count == 3


def test_commit_fetch_raises_not_systemexit_after_exhausting_retries():
    """
    After retries are exhausted it must raise a catchable Exception
    (NOT sys.exit/SystemExit), so main()'s per-repo handler can skip it
    instead of the whole run dying.
    """
    timeout = requests.exceptions.ReadTimeout("read timed out")
    with patch("backup.time.sleep"), \
         patch("backup.requests.get", side_effect=timeout):
        with pytest.raises(Exception) as exc:
            app.get_last_commit_timestamp("https://gitea", "tok", "owner", "204", "main")

    assert not isinstance(exc.value, SystemExit)


def test_one_repo_timeout_does_not_abort_run():
    """A commit-fetch timeout for one repo must not stop the others."""
    repos = [
        {"full_name": "bf/204", "default_branch": "main", "clone_url": "https://g/bf/204.git"},
        {"full_name": "bf/205", "default_branch": "main", "clone_url": "https://g/bf/205.git"},
    ]

    def fake_ts(host, token, owner, repo, branch):
        if repo == "204":
            raise requests.exceptions.ReadTimeout("read timed out")
        return "2026-05-01T00:00:00+00:00"

    with patch.object(app, "get_all_repos", return_value=repos), \
         patch.object(app, "get_last_commit_timestamp", side_effect=fake_ts), \
         patch.object(app, "backup_repo", return_value="/b/bf/205/x.tar.gz"), \
         patch.object(app, "enforce_retention"), \
         patch.object(app, "send_discord_report") as report, \
         patch.object(app, "ping_healthcheck"), \
         patch("backup.os.makedirs"), \
         patch("backup.os.listdir", return_value=[]), \
         patch("backup.os.path.getsize", return_value=10):
        app.main()

    call = report.call_args
    successful = call.args[1]
    failed = call.kwargs.get("failed_backups") or (call.args[4] if len(call.args) >= 5 else [])
    assert any(b["name"] == "bf/205" for b in successful)
    assert any(f["name"] == "bf/204" for f in failed)
