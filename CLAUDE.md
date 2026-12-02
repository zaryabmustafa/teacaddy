# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

Teacaddy: nightly backups of every Gitea repository, plus a small Flask
panel, in one long-lived Docker container. `main.py` schedules `backup.main`
(daily 01:00 UTC by default) with APScheduler. This repo used to be cron-bot
and ran other jobs; they moved to Pulse on 2026-12-02 and were deleted (see
git history before that date).

## Commands

```bash
pip install -r requirements-dev.txt
UI_PASSWORD=dev python main.py                  # scheduler + panel at http://127.0.0.1:8080
python -c "from backup import main; main()"     # one backup run
pytest                                          # tests/
docker build -t teacaddy:local .
```

## Architecture

- `main.py`: registers `backup.main` on a `BackgroundScheduler` wrapped in
  `record_wrapper` (per-run state JSON + log), then runs Flask on the main
  thread when `UI_PASSWORD` is set.
- `backup.py`: Gitea API → per repo, latest commit timestamp names the
  archive; skip if it exists, else `git clone/fetch` + `git-lfs pull` + tar.gz
  into `/backups/repositories/<owner>/<repo>/`; keep 5; write
  `state/repos-summary.json` for the panel; Discord report + `HC_REPOS_URL`
  ping. One repo failing never aborts the run; Gitea itself unreachable raises
  (never `sys.exit`, which would bypass the run recorder).
- `shared/last_run.py`: per-run state JSON in `state/<job>/`. **Pulse reads
  `state/repos-backup-daily/*.json`**: keep `JOB_NAME` (`web/config.py`) and the
  JSON shape stable.
- `shared/run_log.py`: per-run log capture via a thread-filtered ROOT handler.

### Web panel (`web/`)

Gated on `UI_PASSWORD`; `UI_PASSWORD` and `UI_SECRET_KEY` are environment-only
and never shown or edited by the panel.

- `web/config.py`: the job's name and default schedule, plus
  `configs/overrides.yaml` (mounted volume: schedule and enabled).
- `web/envfile.py`: reads/writes the mounted `config/.env`, masks secrets.
  Edits need a restart because the job binds env vars at import.
- `web/runner.py`: manual runs on a daemon thread through `record_wrapper`.
- Pages: `/` (tape rack from `state/repos-summary.json`), `/runs`, `/schedule`,
  `/env`; actions `POST /run`, `/schedule`, `/toggle`. Form posts return to a
  same-site `next`.
- Visual system: `DESIGN.md` (+ `.impeccable/design.json`); brand in `brand/`
  and `design/brand.html`. Keep templates and `web/static/style.css` in line.

## Deploy

CI (`.github/workflows/docker-build-push.yml`) pushes
`ghcr.io/zaryabmustafa/teacaddy` on `main`, then SSHes to the Unraid host
(Vault) and force-updates the stack in
`/boot/config/plugins/compose.manager/projects/teacaddy`. The image is
`python:3.11-slim-bookworm` + git + git-lfs + tini. Host appdata stays at
`/mnt/cache/appdata/cron-bot/` because Pulse reads `state/` there.
