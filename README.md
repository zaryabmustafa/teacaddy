<img src="brand/lockup.svg" alt="Teacaddy" height="56">

# Teacaddy

Nightly, tape-style backups for [Gitea](https://about.gitea.com): every repository (with Git LFS) archived on a schedule, the last five kept, and a small web panel to watch it. Not affiliated with the Gitea project. Brand assets and usage: [`brand/`](brand) and [`design/brand.html`](design/brand.html).

One long-lived `main.py` process runs the backup job on a cron schedule
(APScheduler) and, when `UI_PASSWORD` is set, serves the panel on port 8080.
Everything else this repo used to run (store reports, app-ads.txt, SKAdNetwork,
app-live checks, database dumps) moved to Pulse.

## What a run does (`backup.py`)

1. Lists every repo through the Gitea API (`GITEA_URL`, `GITEA_TOKEN`).
2. For each repo, reads the latest commit on the default branch. If an archive
   named after that commit's timestamp already exists, the repo is skipped.
3. Otherwise `git clone`/`fetch` + `git-lfs pull`, then writes
   `/backups/repositories/<owner>/<repo>/<YYYY_MM_DD_HH_MM_SS>.tar.gz`.
4. Keeps the newest 5 archives per repo.
5. Posts a Discord report and pings `HC_REPOS_URL`.

One repo failing (a corrupt clone, an LFS error) is recorded and the run moves
on; a corrupt local clone is wiped and re-cloned.

## Layout

- `main.py`: scheduler + panel entrypoint; wraps each run to record state
- `backup.py`: the backup job
- `shared/`: logger, per-run state (`last_run.py`) and log capture (`run_log.py`)
- `web/`: Flask panel
- `tests/`: `pytest`

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:UI_PASSWORD = "dev"; python main.py      # panel at http://127.0.0.1:8080
python -c "from backup import main; main()"   # one backup run, no scheduler
pytest
```

## Docker

The image is `python:3.11-slim-bookworm` plus `git` and `git-lfs`. CI builds and
pushes `ghcr.io/zaryabmustafa/teacaddy` on every push to `main`, then
force-updates the stack on the Unraid host (Vault).

```bash
docker build -t teacaddy:local .
docker exec -it teacaddy python -c "from backup import main; main()"
```

[`docker-compose.yml`](docker-compose.yml) is the deployed stack. It has three
values to edit (panel password, session key, tailnet IP) and these mounts:

| Host | Container | Purpose |
|---|---|---|
| `/mnt/cache/appdata/cron-bot/config` | `/app/config` | `.env` the panel edits |
| `/mnt/cache/appdata/cron-bot/state` | `/app/state` | per-run JSON + logs; **Pulse reads these** |
| `/mnt/cache/appdata/cron-bot/logs` | `/app/logs` | rolling job log |
| `/mnt/user/Backups/repositories` | `/backups/repositories` | the archives |

Pulse reads `state/repos-backup-daily/*.json`, so keep the job name and that
mount path unchanged.

## Configuration

See [`.env.example`](.env.example): `GITEA_URL`, `GITEA_USERNAME`, `GITEA_TOKEN`,
`DISCORD_WEBHOOK_URL`, `HC_REPOS_URL`, and the `UI_*` panel settings.

## Web panel

Four pages: **Repositories** (every repo as a tape cartridge, newest-first
archive dates on its label, failures pinned first, paginated, with a Table
view and a detail drawer), **Run history** (live-tailing logs), **Schedule**
(cron, next runs, pause/resume) and **Environment**. The design is recorded in
[DESIGN.md](DESIGN.md).

The Repositories page reads `state/repos-summary.json`, which the backup job
writes at the end of each run (per-repo status, error and retained archives).
It sits beside, not inside, `state/repos-backup-daily/`, so Pulse never sees
it. Until the first run writes it, the page says so. The last 90 runs are kept.

- It does not start without `UI_PASSWORD`; the scheduler runs either way.
  `UI_PASSWORD` and `UI_SECRET_KEY` are environment-only and never editable in
  the panel.
- Schedule edits persist to `configs/overrides.yaml` on the mounted volume, so
  an image pull does not revert them.
- Environment edits need a container restart: the job reads env vars at import.
- A running backup cannot be cancelled from the panel; restart the container.
