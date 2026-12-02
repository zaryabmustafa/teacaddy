# Contributing to Teacaddy

Thanks for helping. Bug reports, fixes and small improvements are all welcome.

## Before you start

- **Bugs:** [open a bug report](https://github.com/zaryabmustafa/teacaddy/issues/new?template=bug_report.yml). Include your Gitea version, how Teacaddy is installed, and what the run log says.
- **Ideas:** [open a feature request](https://github.com/zaryabmustafa/teacaddy/issues/new?template=feature_request.yml) before writing code for anything bigger than a small fix, so we can agree on the approach first.
- **Security problems:** don't open an issue; see [SECURITY.md](SECURITY.md).

Some things are left out on purpose. Please don't send pull requests that:

- delete an archive before a newer one for the same repository exists (retention only ever trims the oldest),
- let one failing repository stop the rest of the run,
- write into `state/<job>/` anything other than the run records (other tools read every `*.json` there),
- start the web panel without `UI_PASSWORD`, or let the panel show or edit `UI_PASSWORD` and `UI_SECRET_KEY`,
- add telemetry or a self-updater.

## Build and test

```bash
python -m venv .venv
```
```bash
.venv/bin/pip install -r requirements-dev.txt
```
```bash
.venv/bin/pytest
```
```bash
UI_PASSWORD=dev .venv/bin/python main.py
```

The last one runs the scheduler and the panel at <http://127.0.0.1:8080>. On Windows use `.venv\Scripts\` instead of `.venv/bin/`. To run one backup without the scheduler, set `GITEA_URL`, `GITEA_USERNAME` and `GITEA_TOKEN`, then `python -c "from backup import main; main()"` (archives go to `BACKUP_DIR`, `/backups/repositories` by default).

## Pull requests

- Keep each pull request to one change, and say what it fixes and how you tested it.
- Run `pytest` before you push. Changes to `backup.py` need a test in `tests/backup/`.
- UI changes follow [DESIGN.md](DESIGN.md): a failure is always the loudest thing on screen, status is a word plus an icon (never colour alone), brass is only for cartridge plates and the current selection. Include light and dark screenshots.
- Keep dependencies small. New ones need a good reason.
- Use LF line endings.

By contributing, you agree that your work is released under the [MIT License](LICENSE).
