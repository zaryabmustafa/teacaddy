import json
from unittest.mock import patch

import backup as app


def _repo(full_name):
    return {"full_name": full_name, "default_branch": "main",
            "clone_url": f"https://git.example/{full_name}.git"}


def test_summary_records_status_and_archives_per_repo(isolated_state, tmp_path):
    backups = tmp_path / "backups"
    (backups / "acme" / "good").mkdir(parents=True)
    (backups / "acme" / "good" / "2026_04_01_00_00_00.tar.gz").write_bytes(b"x" * 10)
    (backups / "acme" / "bad").mkdir(parents=True)
    (backups / "acme" / "bad" / "2026_03_01_00_00_00.tar.gz").write_bytes(b"y" * 5)

    def fake_backup(clone_url, branch, dt_str, root):
        if "bad" in clone_url:
            raise RuntimeError("lfs exploded")
        path = backups / "acme" / "good" / f"{dt_str}.tar.gz"
        path.write_bytes(b"z" * 20)
        return str(path)

    with patch.object(app, "BACKUP_DIR", str(backups)), \
         patch.object(app, "get_all_repos", return_value=[_repo("acme/bad"), _repo("acme/good")]), \
         patch.object(app, "get_last_commit_timestamp", return_value="2026-05-01T00:00:00+00:00"), \
         patch.object(app, "backup_repo", side_effect=fake_backup), \
         patch.object(app, "send_discord_report"), patch.object(app, "ping_healthcheck"):
        app.main()

    data = json.loads((isolated_state / "repos-summary.json").read_text())
    rows = {r["full_name"]: r for r in data["repos"]}
    assert rows["acme/bad"]["status"] == "err"
    assert "lfs exploded" in rows["acme/bad"]["error"]
    assert [a["name"] for a in rows["acme/bad"]["archives"]] == ["2026_03_01_00_00_00.tar.gz"]
    assert rows["acme/good"]["status"] == "new"
    assert [a["name"] for a in rows["acme/good"]["archives"]] == [
        "2026_05_01_00_00_00.tar.gz", "2026_04_01_00_00_00.tar.gz"]
    assert rows["acme/good"]["archives"][0]["size"] == 20
    # Never inside the job's own run directory, which external readers glob.
    assert not (isolated_state / "repos-backup-daily").exists()
