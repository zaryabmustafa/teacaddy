<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/banner-dark.svg">
    <img src="assets/readme/banner-light.svg" alt="Teacaddy: nightly, tape-style backups for Gitea" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/zaryabmustafa/teacaddy/releases/latest"><img src="https://img.shields.io/github/v/release/zaryabmustafa/teacaddy?style=flat&labelColor=23272b&color=b08a4a&label=release" alt="Latest release"></a>
  <a href="https://github.com/zaryabmustafa/teacaddy/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/zaryabmustafa/teacaddy/ci.yml?style=flat&labelColor=23272b&label=tests" alt="Test status"></a>
  <a href="https://github.com/zaryabmustafa/teacaddy/actions/workflows/image.yml"><img src="https://img.shields.io/github/actions/workflow/status/zaryabmustafa/teacaddy/image.yml?style=flat&labelColor=23272b&label=image&logo=docker&logoColor=white" alt="Image build status"></a>
  <br>
  <img src="https://img.shields.io/badge/Docker-amd64%20%2B%20arm64-b08a4a?style=flat&labelColor=23272b" alt="Docker image for amd64 and arm64">
  <img src="https://img.shields.io/badge/for-Gitea-b08a4a?style=flat&labelColor=23272b&logo=gitea&logoColor=white" alt="Works with Gitea">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/zaryabmustafa/teacaddy?style=flat&labelColor=23272b&color=b08a4a" alt="MIT license"></a>
</p>

<p align="center">
  <b><a href="#get-started">Get started</a></b> ·
  <a href="#how-a-backup-works">How it works</a> ·
  <a href="#settings">Settings</a> ·
  <a href="#restore-a-repository">Restore</a> ·
  <a href="#is-it-safe">Safety</a> ·
  <a href="#faq">FAQ</a>
</p>

**Teacaddy** is a free, open-source backup service for **self-hosted Gitea**. It runs as one small container, and every night it:
- **Archives every repository** it can see, including Git LFS files, as a dated `.tar.gz`.
- **Skips repositories that haven't changed**, so a quiet night takes seconds.
- **Keeps the last five archives** of each repository and removes older ones.

A web panel shows the result as a rack of tape cartridges: one row per repository, its archives as coloured label blocks, and anything that failed pinned to the top.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/rack-dark.png">
    <img src="assets/readme/rack-light.png" alt="Teacaddy's Repositories page: last run, next run and a 90-run history strip above a failure banner and the tape rack, where each repository shows its most recent archive dates as coloured label blocks and the failed one is pinned first" width="100%">
  </picture>
</p>
<p align="center"><sub>Repositories: the tape rack, failures first. Sample data.</sub></p>

## Is Teacaddy for you?

**Yes, if** you run Gitea yourself and want a copy of every repository's files outside Gitea, refreshed every night, that you can browse and restore without Gitea running.

**Probably not, if** you need full server restores (users, issues, pull requests, wikis, settings). For that, use Gitea's own [`gitea dump`](https://docs.gitea.com/administration/backup-and-restore); Teacaddy can run alongside it.

## How a backup works

1. **List.** Teacaddy asks the Gitea API for every repository the token can read.
2. **Check.** For each one it reads the latest commit on the default branch. If an archive named after that commit's time already exists, the repository is skipped.
3. **Archive.** Otherwise it fetches the repository (cloning it the first time), pulls its Git LFS objects, and writes `<owner>/<repo>/<YYYY_MM_DD_HH_MM_SS>.tar.gz`.
4. **Trim.** It keeps the newest five archives per repository, then posts an optional Discord report and pings an optional health check.

One repository failing (a broken LFS object, a corrupt clone) never stops the others; a corrupt local clone is wiped and cloned again.

## Get started

### You need

- A Gitea server and a **token** for a user who can read every repository you want backed up. An admin's token covers all of them; a dedicated read-only user is better.
- **Docker** with Compose, on any machine that can reach Gitea, with disk space for a few copies of your repositories.

### Install

1. Make a folder for Teacaddy and download [`compose.yml`](compose.yml) and [`.env.example`](.env.example) into it.

2. Create the folders and the settings file. The container runs as an unprivileged user (uid 1000), so give it the folders, then fill in at least `GITEA_URL`, `GITEA_USERNAME`, `GITEA_TOKEN` and `UI_PASSWORD` in `config/.env`:

   ```sh
   mkdir -p config state logs backups && cp .env.example config/.env && chmod 600 config/.env
   ```
   ```sh
   sudo chown -R 1000:1000 config state logs backups
   ```

3. Start it:

   ```sh
   docker compose up -d
   ```

4. Open <http://127.0.0.1:8080> on that machine and sign in with `UI_PASSWORD`. Press **Run backup now** for a first run, or wait for the nightly run at 01:00.

The panel listens on `127.0.0.1` only. To open it from another computer, use an SSH tunnel (`ssh -L 8080:127.0.0.1:8080 you@server`), or change the `ports` line in `compose.yml` to a private address such as a LAN or tailnet IP.

Archives land in `./backups/` next to `compose.yml`; run history and logs are in `./state/` and `./logs/`.

The image has a Docker health check: the container reports *healthy* while its scheduler is running with the backup job on it (`GET /healthz`, no sign-in needed). A failed backup doesn't make it unhealthy; the panel and the Discord report show those.

### Settings

All settings live in `config/.env`. The panel's **Settings** page shows and edits them (secrets masked) and can test the Gitea connection before you save; changes apply after a container restart.

| Setting | Default | What it does |
|---|---|---|
| `GITEA_URL` | *(required)* | Your Gitea server, e.g. `https://git.example.com` |
| `GITEA_USERNAME` | *(required)* | The user the token belongs to |
| `GITEA_TOKEN` | *(required)* | An access token that can read the repositories |
| `KEEP_ARCHIVES` | `5` | Archives kept per repository, newest first |
| `DISCORD_WEBHOOK_URL` | | Posts a report after each run |
| `HC_REPOS_URL` | | A URL pinged after each run, e.g. a [healthchecks.io](https://healthchecks.io) check |
| `TZ` | `UTC` | Time zone (e.g. `Asia/Karachi`) for the schedule and every time the panel shows, in 12-hour format. Set it in `compose.yml` |
| `UI_PASSWORD` | | The panel's password. Without it the panel doesn't start; backups still run |
| `UI_SECRET_KEY` | random | Signs sign-in cookies. Set it, or everyone is signed out on restart |

The schedule (a cron expression, in `TZ`) and pausing are set on the panel's **Schedule** page and kept in `config/overrides.yaml`, so an image update doesn't reset them.

## The panel

- **Repositories:** the last and next run, a strip of the last 90 runs, a banner for anything that failed, and the tape rack. Filter, sort, page through it, or switch to a plain table; click a cartridge for its archives and path.
- **Run history:** every run with its full log, live while a backup is running.
- **Schedule:** every day or once a week at a time you pick (or a custom cron), the next five runs, pause and resume.
- **Settings:** Gitea, backups and notifications, with secrets masked and a Test connection button for Gitea.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/runs-dark.png">
    <img src="assets/readme/runs-light.png" alt="Teacaddy's Run history page: a list of nightly runs beside the selected run's log, with warnings in amber and errors in red" width="100%">
  </picture>
</p>
<p align="center"><sub>Run history: every run and its log. Sample data.</sub></p>

## Restore a repository

Each archive is a plain `.tar.gz` of the default branch's files, with Git LFS files filled in:

```sh
tar -xzf backups/acme/website/2026_12_01_18_20_00.tar.gz -C /tmp/restore
```

Next to the archives, `backups/<owner>/<repo>/_repo/` is a normal Git clone with the default branch's full history. To put a repository back on a server, push from it:

```sh
git -C backups/acme/website/_repo push https://git.example.com/acme/website.git HEAD:main --tags
```

## Is it safe?

- **Read only.** Teacaddy only reads from Gitea; it never pushes, deletes or changes anything there. Give it a token for a read-only user.
- **Archives are only ever trimmed.** Retention removes a repository's oldest archives once there are more than `KEEP_ARCHIVES`; a failed backup removes nothing.
- **Secrets stay out of sight.** The token is stripped from logs, the panel and Discord reports, and only ever sent to `GITEA_URL`'s own host. The panel never shows or edits its own password, and it can only write the documented settings, never arbitrary variables.
- **The panel is locked down.** It doesn't start without a password, listens on `127.0.0.1` by default, refuses form posts from other sites, can't be framed, sends a strict Content-Security-Policy, and its sign-in expires after 12 hours.
- **Archives can't be used to read the server.** Symlinks in a repository are archived as links, never followed, and repository names that would reach outside the backup folder are refused.
- **It runs unprivileged,** as uid 1000 inside the container, with pinned dependencies that CI checks for known vulnerabilities.

Found a problem? See [SECURITY.md](SECURITY.md).

## FAQ

**Does it back up issues, pull requests or wikis?**
No, only repository contents. Use [`gitea dump`](https://docs.gitea.com/administration/backup-and-restore) for those.

**Does it back up every branch?**
The archives hold the default branch. The `_repo` clone fetches every branch into its remote-tracking refs, but only the default branch is archived.

**Does it work with Forgejo?**
It uses the Gitea API, which Forgejo also provides, so it should, but it is only tested against Gitea.

**Does it send my data anywhere?**
Teacaddy itself only talks to your Gitea, and to the Discord webhook and health check URL if you set them. There is no telemetry and no update check. The panel's page loads its two fonts from Google Fonts.

## Limitations

- Archives are file snapshots of the default branch. Git history is in the `_repo` clone, which follows the server: a force-push there rewrites it here too.
- Repositories are backed up one at a time. A first run over many large LFS repositories can take hours.
- The panel has one shared password and no user accounts. Keep it private, or put it behind your own HTTPS proxy. A proxy must pass the original `Host` header (`proxy_set_header Host $host;` in nginx), or the panel refuses its form posts as cross-site.

## Contributing

Bug reports and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately as described in [SECURITY.md](SECURITY.md). The panel's design system is in [DESIGN.md](DESIGN.md), and the brand in [`brand/`](brand) and [`design/brand.html`](design/brand.html).

## License

MIT; see [LICENSE](LICENSE). The panel uses the Archivo and JetBrains Mono fonts (SIL Open Font License), loaded from Google Fonts.

Teacaddy is an independent project, not made, endorsed or supported by the Gitea project. Gitea is a trademark of its owners and is used here only to say what Teacaddy works with.
