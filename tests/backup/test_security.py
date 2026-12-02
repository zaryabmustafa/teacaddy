"""Regression tests for the backup job's security fixes."""
import os
import tarfile
from unittest.mock import patch

import pytest

import backup


def test_clone_url_always_uses_gitea_url_host(monkeypatch):
    """The token must only go to the server it was issued for."""
    monkeypatch.setattr(backup, "GITEA_URL", "https://git.example/sub/")
    url = backup.clone_url_for("acme/site")
    assert url == "https://backup-bot:token@git.example/sub/acme/site.git"


@pytest.mark.parametrize("name", ["../etc", "acme/..", "/etc/passwd", "acme/site/extra", "acme", "", "-x/y"])
def test_unsafe_repository_names_are_refused(name, tmp_path):
    with pytest.raises(ValueError):
        backup.repo_dir_for(name, str(tmp_path))


def test_unsafe_name_fails_that_repo_only(isolated_state, tmp_path):
    repos = [{"full_name": "../escape", "default_branch": "main"},
             {"full_name": "acme/ok", "default_branch": "main"}]
    with patch.object(backup, "BACKUP_DIR", str(tmp_path / "b")), \
         patch.object(backup, "get_all_repos", return_value=repos), \
         patch.object(backup, "get_last_commit_timestamp", return_value="2026-05-01T00:00:00+00:00"), \
         patch.object(backup, "backup_repo", return_value=str(tmp_path / "x.tar.gz")), \
         patch("backup.os.path.getsize", return_value=1), \
         patch.object(backup, "send_discord_report") as report, \
         patch.object(backup, "ping_healthcheck"):
        backup.main()
    failed = report.call_args.args[4]
    assert [f["name"] for f in failed] == ["../escape"]
    assert not (tmp_path / "escape").exists()


def test_archives_keep_symlinks_as_links(tmp_path):
    """Following a link would copy whatever it points at (/app/config/.env, /) into the archive."""
    secret = tmp_path / "secret.env"
    secret.write_text("GITEA_TOKEN=hunter2\n")
    repo_dir = tmp_path / "root" / "acme" / "site" / "_repo"
    repo_dir.mkdir(parents=True)
    (repo_dir / "README.md").write_text("hello\n")
    try:
        os.symlink(secret, repo_dir / "leak.env")
    except (OSError, NotImplementedError):
        pytest.skip("this platform can't create symlinks without privileges")

    with patch.object(backup, "sync_repo"), patch("backup.subprocess.run"):
        archive = backup.backup_repo("acme/site", "main", "2026_05_01_00_00_00", str(tmp_path / "root"))

    with tarfile.open(archive) as tar:
        member = tar.getmember("acme/site/leak.env")
        assert member.issym()
        assert all(b"hunter2" not in (tar.extractfile(m).read() if m.isfile() else b"") for m in tar.getmembers())
