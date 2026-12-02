import subprocess
from unittest.mock import patch, call

from backup import sync_repo


def _git_args(c):
    """Extract the git argument list from a mock subprocess.run call."""
    return c.args[0]


def test_fresh_clone_when_no_local_repo(tmp_path):
    """No .git present -> clone fresh, no update commands."""
    repo_dir = str(tmp_path / "_repo")
    with patch("backup.subprocess.run") as run:
        sync_repo(repo_dir, "https://git.example/owner/r.git", "main")

    git_cmds = [_git_args(c) for c in run.call_args_list]
    assert ["git", "clone", "--branch", "main",
            "https://git.example/owner/r.git", repo_dir] in git_cmds
    # never tried to reset an absent repo
    assert not any("reset" in g for g in git_cmds)


def test_corrupt_local_repo_triggers_reclone(tmp_path):
    """
    .git exists but the local repo is broken: `reset --hard HEAD` fails
    with exit 128. sync_repo must wipe _repo and clone fresh instead of
    crashing (the production ironbyte/252 exit-128 bug).
    """
    repo_dir = tmp_path / "_repo"
    (repo_dir / ".git").mkdir(parents=True)

    def fake_run(cmd, *a, **k):
        # First reset against HEAD blows up like a corrupt/unborn repo.
        if cmd[:5] == ["git", "-C", str(repo_dir), "reset", "--hard"] and cmd[-1] == "HEAD":
            raise subprocess.CalledProcessError(128, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    with patch("backup.subprocess.run", side_effect=fake_run) as run:
        sync_repo(str(repo_dir), "https://git.example/owner/r.git", "main")

    git_cmds = [_git_args(c) for c in run.call_args_list]
    # It must have fallen back to a fresh clone after the failed update.
    assert any(g[:2] == ["git", "clone"] for g in git_cmds), \
        f"expected a fresh clone after corrupt-repo failure, got: {git_cmds}"
    # And the corrupt directory must be gone before re-cloning.
    assert not repo_dir.exists()
