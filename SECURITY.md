# Security

Teacaddy holds a Gitea token that can read every repository it backs up, writes archives of all of them to disk, and serves a web panel that can start backups and rewrite its own settings file. A security bug in it matters, so please report one privately.

## Reporting a vulnerability

Use [GitHub's private vulnerability reporting](https://github.com/zaryabmustafa/teacaddy/security/advisories/new): on the repository's **Security** tab, choose **Report a vulnerability**. Please don't open a public issue for it.

Say what an attacker can do and what they need for it (access to the server, to the browser, a position on the network, control of Gitea, and so on), and how to reproduce it. You'll get an answer within a week, and a fix or a plan once the report is confirmed. Reporters are credited in the release notes unless they'd rather not be.

## Supported versions

Only the [latest release](https://github.com/zaryabmustafa/teacaddy/releases/latest) gets fixes.

## Most worth looking at

- **The panel's password.** Nothing but the sign-in page is served before the `UI_PASSWORD` check, and without `UI_PASSWORD` the panel doesn't start at all. A way past it is in scope.
- **Cross-site requests.** The session cookie is `SameSite=Strict`, and any form post whose `Origin` or `Referer` names another site is refused. A way to make a signed-in browser change something from another site is in scope.
- **The settings file.** The Environment page only writes the documented settings (`EDITABLE` in `web/envfile.py`). Writing any other variable, or injecting a line into the file, is in scope: it would run code at the next restart.
- **Secrets.** `GITEA_TOKEN`, `UI_PASSWORD` and `UI_SECRET_KEY` must never reach the page or the logs: the Environment page masks secrets and never lists the panel's own two. Clone URLs carry the token, so it must not appear in run logs either. A leak is in scope.
- **Commands and archives.** `git` runs as argument lists (no shell), and clone URLs are built from `GITEA_URL`, never from the API. Repository names must look like `owner/name`. Injection into those commands, a name that reaches outside `BACKUP_DIR`, or a repository whose archive picks up files from outside it (symlinks are stored as links) is in scope.
- **Paths.** Run log paths come from request values and are confined to the job's own state folder. A way to read other files is in scope.
- **Redirects.** After sign-in and form posts, Teacaddy only redirects to paths on its own site. An open redirect is in scope.
- **The page.** Log lines and repository data are untrusted text and are never rendered as markup. Script injection through them is in scope.
- **The browser.** Every response sets a Content-Security-Policy (this origin plus Google Fonts, no framing), `X-Frame-Options: DENY`, `nosniff` and `Referrer-Policy: same-origin`.
- **The container.** It runs as uid 1000, and `compose.yml` publishes the panel on `127.0.0.1` only.
