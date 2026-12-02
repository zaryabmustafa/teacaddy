import pytest


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Keep the job's panel summary out of the repo's real state/ directory,
    and give every test a configured (fake) Gitea."""
    monkeypatch.setattr("shared.last_run.STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr("backup.GITEA_URL", "https://git.example")
    monkeypatch.setattr("backup.GITEA_USERNAME", "backup-bot")
    monkeypatch.setattr("backup.GITEA_TOKEN", "token")
    return tmp_path / "state"
