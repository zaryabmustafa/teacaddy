#!/usr/bin/env python3
import os
import re

import requests
from shared.logger import get_logger
from typing import Optional, List, Tuple
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse
import shutil
import subprocess
import tempfile
import time
import json
from pathlib import Path
from shared import last_run

# ─── Configuration ─────────────────────────────────────────────────────────────

GITEA_URL = os.environ.get('GITEA_URL', '')
GITEA_USERNAME = os.environ.get('GITEA_USERNAME', '')
GITEA_TOKEN = os.environ.get('GITEA_TOKEN', '')
BACKUP_DIR = os.environ.get('BACKUP_DIR', '/backups/repositories')
PER_PAGE = 50
RETENTION_COUNT = int(os.environ.get('KEEP_ARCHIVES', '5'))

DISCORD_WEBHOOK_URL = os.environ.get('DISCORD_WEBHOOK_URL', '')
HC_REPOS_URL = os.environ.get('HC_REPOS_URL', '')

# Transient Gitea API hiccups (read timeouts, 5xx) get a few quick retries
# before the repo is given up on, so one blip doesn't lose it for the run.
API_MAX_RETRIES = 3
API_RETRY_DELAY = 5


logger = get_logger("repos", "repos.log")


# ─── Data Helpers ──────────────────────────────────────────────────────────────

def format_bytes(size: float) -> str:
    """Bytes as a readable string, e.g. '48.20 MB'."""
    for unit in ("", "K", "M", "G"):
        if size < 1024:
            return f"{size:.2f} {unit}B"
        size /= 1024
    return f"{size:.2f} TB"


def send_discord_report(webhook_url: str, successful_backups: List[dict], total_scanned: int, skipped_count: int, failed_backups: Optional[List[dict]] = None):
    """Sends a formatted Embed report to Discord."""
    if not webhook_url or "YOUR_DISCORD" in webhook_url:
        return

    # Clean the URL
    webhook_url = webhook_url.strip().strip("[]'\"")

    failed_backups = failed_backups or []
    new_count = len(successful_backups)
    failed_count = len(failed_backups)

    # Color: red (15548997) if anything failed, otherwise green (5763719).
    if failed_count:
        embed_color = 15548997
        title_text = "⚠️ Teacaddy: nightly report"
    else:
        embed_color = 5763719
        title_text = "✅ Teacaddy: nightly report"

    # Build Description (The Table)
    description = ""
    if new_count > 0:
        description += "```text\n"
        # Define column headers
        description += f"{'Repository':<25} {'Size':<10} {'Time':<8}\n"
        description += "-" * 45 + "\n"

        for item in successful_backups:
            name = item['name']
            # Truncate name if too long to maintain grid
            if len(name) > 24:
                name = name[:21] + "..."

            row = f"{name:<25} {item['size']:<10} {item['time']:<8}\n"

            # Discord description limit check
            if len(description) + len(row) > 4000:
                description += f"... (+{new_count - successful_backups.index(item)} more)\n"
                break
            description += row
        description += "```"
    elif not failed_count:
        description = "No new changes found. All repositories are up to date."

    # Failures section (red embed) so a broken repo is visible, not silent.
    if failed_count:
        description += "\n**Failed:**\n```text\n"
        for item in failed_backups:
            description += f"{item['name']}: {item.get('error', 'unknown error')}\n"
            if len(description) > 4000:
                description += "... (truncated)\n"
                break
        description += "```"

    # Construct Embed
    embed = {
        "title": title_text,
        "color": embed_color,
        "description": description,
        "footer": {
            "text": f"Scanned: {total_scanned}  •  New: {new_count}  •  Skipped: {skipped_count}  •  Failed: {failed_count}"
        },
        "timestamp": datetime.now().isoformat()
    }

    try:
        requests.post(webhook_url, json={"embeds": [embed]}, timeout=10)
        logger.info("Discord notification sent.")
    except Exception as e:
        logger.error(f"Failed to send Discord notification: {e}")


def ping_healthcheck(url: str) -> None:
    if not url:
        return
    try:
        requests.get(url, timeout=10)
    except Exception as e:
        logger.error(f"Healthcheck ping failed: {e}")


# ─── API Helpers ───────────────────────────────────────────────────────────────

def get_all_repos(host: str, token: str, per_page: int = PER_PAGE):
    url = f"{host.rstrip('/')}/api/v1/repos/search"
    headers = {"Authorization": f"token {token}", "Accept": "application/json"}
    repos = []
    page = 1
    try:
        while True:
            resp = requests.get(url, headers=headers, params={"limit": per_page, "page": page}, timeout=30)
            resp.raise_for_status()
            batch = resp.json().get("data", [])
            if not batch: break
            repos.extend(batch)
            logger.debug(f"Fetched page {page} ({len(batch)} repos)")
            page += 1
    except requests.exceptions.RequestException as e:
        # Raise, never sys.exit: SystemExit slips past the run recorder's
        # `except Exception`, and an unreachable Gitea got logged as success.
        raise RuntimeError(f"Failed to fetch repo list: {e}") from e
    return repos


def get_last_commit_timestamp(host: str, token: str, owner: str, repo: str, branch: Optional[str]) -> str:
    headers = {"Authorization": f"token {token}", "Accept": "application/json"}
    commit_url = f"{host.rstrip('/')}/api/v1/repos/{owner}/{repo}/commits"
    params = {"limit": 1, "sha": branch} if branch else {"limit": 1}

    last_exc: Optional[Exception] = None
    for attempt in range(1, API_MAX_RETRIES + 1):
        try:
            resp = requests.get(commit_url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            commits = resp.json()
            return commits[0]["commit"]["author"]["date"]
        except Exception as e:
            last_exc = e
            logger.warning(
                f"[{owner}/{repo}] commit fetch failed (attempt {attempt}/{API_MAX_RETRIES}): {e}"
            )
            if attempt < API_MAX_RETRIES:
                time.sleep(API_RETRY_DELAY)

    # Exhausted retries: raise (caught per-repo in main) instead of aborting the run.
    logger.error(f"[{owner}/{repo}] could not fetch latest commit after {API_MAX_RETRIES} attempts")
    raise RuntimeError(f"commit fetch failed for {owner}/{repo}: {last_exc}")


# ─── Backup Function ───────────────────────────────────────────────────────────

def enforce_retention(repo_backup_path: str, retention: int) -> None:
    try:
        files = [f for f in os.listdir(repo_backup_path) if f.endswith(".tar.gz")]
        files.sort(reverse=True)
        if len(files) > retention:
            to_delete = files[retention:]
            for fn in to_delete:
                full_path = os.path.join(repo_backup_path, fn)
                logger.info(f"Retention limit ({retention}) exceeded. Deleting old: {fn}")
                os.remove(full_path)
    except Exception as e:
        logger.error(f"Failed to enforce retention on {repo_backup_path}: {e}")


def redact(text: str) -> str:
    """Strip credentials from text bound for logs, the panel or Discord.

    Clone URLs carry `user:token@`, and a failed git command repeats its
    arguments in the exception message.
    """
    text = re.sub(r"(https?://)[^/@\s]+@", r"\1***@", str(text))
    return text.replace(GITEA_TOKEN, "***") if GITEA_TOKEN else text


def _clone_fresh(repo_dir: str, repo_url: str, branch: str) -> None:
    """Remove any existing repo_dir and clone the branch from scratch."""
    if os.path.isdir(repo_dir):
        shutil.rmtree(repo_dir, ignore_errors=True)
    subprocess.run(["git", "clone", "--branch", branch, repo_url, repo_dir], check=True)


def sync_repo(repo_dir: str, repo_url: str, branch: str) -> None:
    """Bring repo_dir to a clean checkout of origin/branch.

    Clones fresh when there is no local repo. When a local repo exists but the
    update path fails (e.g. a half-cloned or corrupt repo whose HEAD is invalid,
    which makes `git reset --hard HEAD` exit 128), the corrupt directory is wiped
    and re-cloned instead of aborting the whole backup run.
    """
    if not os.path.isdir(os.path.join(repo_dir, ".git")):
        logger.info(f'Cloning {redact(repo_url)} to {repo_dir}')
        _clone_fresh(repo_dir, repo_url, branch)
        return

    try:
        logger.info(f'Fetching updates for {repo_dir}')
        subprocess.run(["git", "-C", repo_dir, "remote", "set-url", "origin", repo_url], check=True)
        subprocess.run(["git", "-C", repo_dir, "reset", "--hard", "HEAD"], check=True)
        subprocess.run(["git", "-C", repo_dir, "clean", "-fd"], check=True)
        subprocess.run(["git", "-C", repo_dir, "fetch", "--all", "--prune"], check=True)
        subprocess.run(["git", "-C", repo_dir, "reset", "--hard", f"origin/{branch}"], check=True)
    except subprocess.CalledProcessError as e:
        logger.warning(
            f"Update failed for {repo_dir} ({redact(e)}); local repo is likely corrupt — re-cloning fresh."
        )
        _clone_fresh(repo_dir, repo_url, branch)


SAFE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*")


def repo_dir_for(full_name: str, backup_root: str) -> str:
    """The repository's folder under backup_root, refusing names that escape it."""
    if not SAFE_NAME.fullmatch(full_name or "") or ".." in full_name:
        raise ValueError(f"Refusing unexpected repository name {full_name!r}")
    return os.path.join(backup_root, full_name)


def clone_url_for(full_name: str) -> str:
    """Clone URL on GITEA_URL's own host, with credentials.

    Built from GITEA_URL rather than the API's clone_url, so the token only ever
    goes to the server it was issued for, even if Gitea's ROOT_URL points elsewhere.
    """
    base = urlparse(GITEA_URL)
    netloc = f"{GITEA_USERNAME}:{GITEA_TOKEN}@{base.netloc.rsplit('@', 1)[-1]}"
    path = f"{base.path.rstrip('/')}/{full_name}.git"
    return urlunparse((base.scheme, netloc, path, "", "", ""))


def backup_repo(full_name: str, branch: str, datetime_str: str, backup_root: str) -> str:
    repo_url = clone_url_for(full_name)
    base_dir = repo_dir_for(full_name, backup_root)
    repo_dir = os.path.join(base_dir, "_repo")
    os.makedirs(base_dir, exist_ok=True)

    # 4. Git Operations (self-healing: re-clones if the local repo is corrupt)
    sync_repo(repo_dir, repo_url, branch)

    # 5. LFS Operations
    # FIX: Added --force to overwrite existing hooks without crashing
    subprocess.run(["git", "-C", repo_dir, "lfs", "install", "--local", "--force"], check=True)

    try:
        subprocess.run(["git", "-C", repo_dir, "lfs", "pull"], check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to pull LFS objects for {full_name}. Check logs.")
        raise RuntimeError(f"git-lfs pull failed for {full_name}") from e

    # 6. Archive Creation
    logger.info(f'Creating archive for {full_name} at {datetime_str}')
    archive_name = os.path.join(base_dir, datetime_str)

    with tempfile.TemporaryDirectory() as tmp:
        # symlinks=True stores links as links. Following them would copy whatever a
        # repository points at (/app/config/.env, /proc, /) into the archive.
        shutil.copytree(repo_dir, os.path.join(tmp, full_name), symlinks=True,
                        ignore=shutil.ignore_patterns(".git"))
        archive_path = shutil.make_archive(base_name=archive_name, format="gztar", root_dir=tmp, base_dir=full_name)

    return archive_path


# ─── Panel summary ─────────────────────────────────────────────────────────────

SUMMARY_FILE = "repos-summary.json"


def list_archives(repo_path: str) -> List[dict]:
    """Retained archives for one repo, newest first: [{name, size}]."""
    try:
        names = sorted((f for f in os.listdir(repo_path) if f.endswith(".tar.gz")), reverse=True)
        return [{"name": n, "size": os.path.getsize(os.path.join(repo_path, n))} for n in names]
    except OSError:
        return []


def write_summary(rows: List[dict]) -> None:
    """Write the per-repo state the web panel reads. Never raises.

    Lives at STATE_DIR/repos-summary.json, beside (not inside) the per-job run
    directories, because external tools may read every *.json in state/<job>/.
    """
    try:
        out = Path(last_run.STATE_DIR) / SUMMARY_FILE
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "retention": RETENTION_COUNT,
            "repos": rows,
        }))
        os.replace(tmp, out)
    except Exception as e:
        logger.error(f"Could not write panel summary: {e}")


# ─── Main ──────────────────────────────────────────────────────────────────────

def main():
    missing = [k for k, v in (("GITEA_URL", GITEA_URL), ("GITEA_USERNAME", GITEA_USERNAME),
                              ("GITEA_TOKEN", GITEA_TOKEN)) if not v]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} before running a backup.")
    repos = get_all_repos(GITEA_URL, GITEA_TOKEN)
    repos.sort(key=lambda r: (r["full_name"].split("/")[0], r["full_name"].split("/")[1]))
    total = len(repos)
    logger.info(f"Found {total} repositories.")

    # Tracking lists for Discord report
    newly_backed_up = []
    failed_backups = []
    skipped_count = 0
    summary = []

    for idx, repo in enumerate(repos, start=1):
        full_name = repo["full_name"]
        owner, name = full_name.split("/", 1)
        default_branch = repo.get("default_branch")
        logger.info(f'[{idx}/{total}] Processing {full_name} (branch: {default_branch})')

        row = {"full_name": full_name, "branch": default_branch, "status": "ok", "error": None}
        summary.append(row)
        repo_path = None

        # One bad repo must not abort the whole run — log it, record it, move on.
        try:
            repo_path = repo_dir_for(full_name, BACKUP_DIR)
            ts = get_last_commit_timestamp(GITEA_URL, GITEA_TOKEN, owner, name, default_branch)
            dt_new = datetime.fromisoformat(ts).replace(tzinfo=None)
            datetime_str = dt_new.strftime("%Y_%m_%d_%H_%M_%S")
            current_archive = f"{datetime_str}.tar.gz"
            os.makedirs(repo_path, exist_ok=True)

            if current_archive in os.listdir(repo_path):
                logger.info(f"[{full_name}] Up-to-date ({current_archive} exists). Skipping.")
                skipped_count += 1
            else:
                start_time = datetime.now()
                archive_path = backup_repo(full_name, repo["default_branch"], datetime_str, BACKUP_DIR)

                # Gather stats
                size_bytes = os.path.getsize(archive_path)
                duration = datetime.now() - start_time
                readable_size = format_bytes(size_bytes)

                logger.info(f"Backed up {repo['full_name']} → {readable_size}")
                row["status"] = "new"

                # Add to report list
                newly_backed_up.append({
                    "name": full_name,
                    "size": readable_size,
                    "time": str(duration).split('.')[0]  # HH:MM:SS
                })

            enforce_retention(repo_path, RETENTION_COUNT)
        except Exception as e:
            error = redact(e)
            logger.error(f"[{full_name}] Backup failed: {error}")
            failed_backups.append({"name": full_name, "error": error})
            row.update(status="err", error=error)
        row["archives"] = list_archives(repo_path) if repo_path else []

    if failed_backups:
        logger.warning(f"⚠️ {len(failed_backups)} repositor(ies) failed; the rest were processed.")
    logger.info("✅ All repositories processed.")

    write_summary(summary)

    # Send Notifications
    send_discord_report(DISCORD_WEBHOOK_URL, newly_backed_up, total, skipped_count, failed_backups)
    ping_healthcheck(HC_REPOS_URL)


if __name__ == "__main__":
    main()