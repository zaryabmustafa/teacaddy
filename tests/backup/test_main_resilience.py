from unittest.mock import patch, MagicMock

import backup as app


def _repo(full_name):
    owner, name = full_name.split("/", 1)
    return {
        "full_name": full_name,
        "default_branch": "main",
        "clone_url": f"https://git.example/{full_name}.git",
    }


def test_one_repo_failure_does_not_abort_run():
    """A single repo blowing up must not stop the others from backing up."""
    repos = [_repo("ironbyte/252"), _repo("acme/good")]

    def fake_backup(clone_url, branch, dt_str, root):
        if "252" in clone_url:
            raise RuntimeError("boom: corrupt repo")
        return "/backups/acme/good/2026.tar.gz"

    with patch.object(app, "get_all_repos", return_value=repos), \
         patch.object(app, "get_last_commit_timestamp", return_value="2026-05-01T00:00:00+00:00"), \
         patch.object(app, "backup_repo", side_effect=fake_backup), \
         patch.object(app, "enforce_retention"), \
         patch.object(app, "send_discord_report") as report, \
         patch.object(app, "ping_healthcheck"), \
         patch("backup.os.makedirs"), \
         patch("backup.os.listdir", return_value=[]), \
         patch("backup.os.path.getsize", return_value=1234):
        app.main()

    # Run completed (did not raise) and the good repo was backed up.
    assert report.called, "Discord report should still be sent after a per-repo failure"
    kwargs = report.call_args.kwargs
    args = report.call_args.args
    successful = kwargs.get("successful_backups", args[1] if len(args) > 1 else None)
    names = [b["name"] for b in successful]
    assert "acme/good" in names
    assert "ironbyte/252" not in names


def test_failed_repos_are_reported():
    """The failing repo should be surfaced to the report as a failure."""
    repos = [_repo("ironbyte/252")]

    with patch.object(app, "get_all_repos", return_value=repos), \
         patch.object(app, "get_last_commit_timestamp", return_value="2026-05-01T00:00:00+00:00"), \
         patch.object(app, "backup_repo", side_effect=RuntimeError("boom")), \
         patch.object(app, "enforce_retention"), \
         patch.object(app, "send_discord_report") as report, \
         patch.object(app, "ping_healthcheck"), \
         patch("backup.os.makedirs"), \
         patch("backup.os.listdir", return_value=[]):
        app.main()

    # failed_backups is the 5th positional arg to send_discord_report.
    call = report.call_args
    failed = call.kwargs.get("failed_backups")
    if failed is None and len(call.args) >= 5:
        failed = call.args[4]
    assert failed is not None, "send_discord_report must receive a failed_backups argument"
    assert any("ironbyte/252" in f["name"] for f in failed)


def test_unreachable_gitea_fails_the_run_instead_of_exiting():
    """sys.exit used to bypass the run recorder and log the run as a success."""
    import pytest
    import requests

    with patch.object(app.requests, "get", side_effect=requests.exceptions.ConnectionError("down")):
        with pytest.raises(RuntimeError, match="Failed to fetch repo list"):
            app.get_all_repos("https://git.example", "token")


def test_missing_gitea_settings_fail_clearly(monkeypatch):
    import pytest

    monkeypatch.setattr(app, "GITEA_TOKEN", "")
    with pytest.raises(RuntimeError, match="GITEA_TOKEN"):
        app.main()


def test_credentials_never_reach_logs_summary_or_report(isolated_state, caplog):
    """A failed git command repeats its clone URL, which carries user:token@."""
    import json
    import subprocess

    url = "https://backup-bot:token@git.example/acme/leaky.git"
    err = subprocess.CalledProcessError(128, ["git", "clone", "--branch", "main", url, "/x"])
    with patch.object(app, "get_all_repos", return_value=[_repo("acme/leaky")]), \
         patch.object(app, "get_last_commit_timestamp", return_value="2026-05-01T00:00:00+00:00"), \
         patch.object(app, "backup_repo", side_effect=err), \
         patch.object(app, "send_discord_report") as report, \
         patch.object(app, "ping_healthcheck"), \
         patch("backup.os.makedirs"), patch("backup.os.listdir", return_value=[]):
        app.main()

    failed = report.call_args.args[4] if len(report.call_args.args) > 4 else report.call_args.kwargs["failed_backups"]
    summary = (isolated_state / "repos-summary.json").read_text()
    for text in (failed[0]["error"], summary, caplog.text):
        assert "token" not in text.replace('"token"', "")
    assert "https://***@git.example/acme/leaky.git" in failed[0]["error"]
    assert json.loads(summary)["repos"][0]["status"] == "err"


def test_redact_hides_token_even_without_url():
    assert app.redact("auth failed for token") == "auth failed for ***"
