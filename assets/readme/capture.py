"""Render the panel with sample data and screenshot it for the README.

    python assets/readme/capture.py --browser "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"

Pages are rendered through Flask's test client from a throwaway state folder
seeded with made-up repositories, saved as static HTML next to a copy of
web/static, and captured with a headless Chromium (Chrome or Edge) in light and
dark. Writes assets/readme/<page>-<theme>.png.
"""

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

PAGES = {"rack": "/", "runs": "/runs"}


def seed(state: Path) -> None:
    """Made-up repositories and runs. Everything here is sample data."""
    random.seed(7)
    job = state / "repos-backup-daily"
    job.mkdir(parents=True)
    names = sorted(["games/merge-kingdom", "sdk/easy-mediation", "tools/release-dashboard", "games/idle-farm",
                    "infra/backups", "art/shared-ui-kit", "games/block-puzzle-3d", "games/car-parking",
                    "sdk/analytics", "games/word-quest", "games/bus-escape", "tools/aso-toolkit",
                    "sdk/payments", "games/solitaire-garden", "infra/compose-stacks", "web/website"])
    now = datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc)
    repos = []
    for n in names:
        status = "err" if n == "games/merge-kingdom" else "new" if n in ("sdk/easy-mediation", "infra/backups") else "ok"
        kept = 5 if random.random() > .25 else random.randint(1, 4)
        latest = now - timedelta(days=0 if status == "new" else random.randint(1, 30), hours=random.randint(1, 20))
        size = random.choice([3e6, 48e6, 410e6, 890e6, 1.9e9])
        repos.append({"full_name": n, "branch": "main", "status": status,
                      "error": "git-lfs pull failed for games/merge-kingdom" if status == "err" else None,
                      "archives": [{"name": (latest - timedelta(days=7 * k)).strftime("%Y_%m_%d_%H_%M_%S") + ".tar.gz",
                                    "size": int(size)} for k in range(kept)]})
    (state / "repos-summary.json").write_text(json.dumps({"retention": 5, "repos": repos}))
    for d in range(40):
        start = now - timedelta(days=d)
        end = start + timedelta(minutes=random.randint(6, 14), seconds=random.randint(0, 59))
        stem = start.strftime("%Y-%m-%dT%H-%M-%S.000Z")
        (job / f"{stem}.json").write_text(json.dumps({
            "job_name": "repos-backup-daily", "started_at": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "finished_at": end.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "status": "error" if d == 23 else "success",
            "error": "Failed to fetch repo list" if d == 23 else None, "trigger": "manual" if d == 4 else "scheduled"}))
        t = f"{start:%Y-%m-%d %H:%M:%S}"
        (job / f"{stem}.log").write_text(newline="", data=
            f"{t} [repos] INFO  Found 16 repositories.\n"
            f"{t} [repos] INFO  [1/16] Processing art/shared-ui-kit (branch: main)\n"
            f"{t} [repos] INFO  [art/shared-ui-kit] Up-to-date (2026_11_19_10_30_02.tar.gz exists). Skipping.\n"
            f"{t} [repos] INFO  [7/16] Processing games/merge-kingdom (branch: main)\n"
            f"{t} [repos] WARN  batch response: HTTP 413 Request Entity Too Large (attempt 1/3)\n"
            f"{t} [repos] ERROR [games/merge-kingdom] Backup failed: git-lfs pull failed for games/merge-kingdom\n"
            f"{t} [repos] INFO  Backed up sdk/easy-mediation → 48.20 MB\n"
            f"{end:%Y-%m-%d %H:%M:%S} [repos] INFO  Discord notification sent.\n")


def render(tmp: Path) -> dict:
    state, site = tmp / "state", tmp / "site"
    seed(state)
    os.environ.update(UI_PASSWORD="capture", ENV_FILE=str(tmp / ".env"),
                      OVERRIDES_CONFIG=str(tmp / "overrides.yaml"))
    import shared.last_run
    shared.last_run.STATE_DIR = str(state)
    import web.config
    web.config.OVERRIDES_PATH = str(tmp / "overrides.yaml")
    from web.app import create_app

    client = create_app().test_client()
    client.post("/login", data={"password": "capture"})
    shutil.copytree(ROOT / "web" / "static", site / "static")
    files = {}
    for name, path in PAGES.items():
        html = client.get(path).get_data(as_text=True).replace('"/static/', '"static/')
        files[name] = site / f"{name}.html"
        files[name].write_text(html, encoding="utf-8", newline="")  # no CRLF doubling on Windows
    return files


def shoot(browser: str, page: Path, out: Path, dark: bool) -> None:
    subprocess.run([
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1440,900",
        "--force-device-scale-factor=1", "--virtual-time-budget=4000",
        f"--blink-settings=preferredColorScheme={0 if dark else 1}",
        f"--screenshot={out}", page.as_uri(),
    ], check=True, capture_output=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", required=True, help="path to Chrome, Chromium or Edge")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for name, page in render(Path(tmp)).items():
            for theme in ("light", "dark"):
                out = OUT / f"{name}-{theme}.png"
                shoot(args.browser, page, out, theme == "dark")
                print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
