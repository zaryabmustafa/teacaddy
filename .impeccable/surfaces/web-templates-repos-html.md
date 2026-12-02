---
version: 1
slug: "web-templates-repos-html"
primary_target: "web/templates/repos.html"
related_targets: ["web/templates/base.html","web/templates/runs.html","web/templates/schedule.html","web/templates/env.html"]
---

# Backup panel

Scope: the cron-bot web panel, now a single-job Gitea backup console. Visitor mode: Operate. Audience: the repo owner plus one or two teammates, on a laptop over Tailscale, after a Discord alert or before maintenance. Task: did last night's backup run, which repos failed, what does the log say, run it again. Constraints: runs cannot be cancelled; env edits need a restart; per-repo data needs the job to write a per-run summary (not built yet).

## Direction contract

THESIS: Every Gitea repo is a labeled tape cartridge in one rack (rack replaced the deposit-box wall on 2026-12-02, user request; vault shell kept); last night's run is the vault log. Refuses the stat-tiles-plus-table admin default.

OWN-WORLD: Committed gunmetal rail (#23272b) as a full field; pale steel ground; white cartridge slots; label-stock generation colours (g1 to g5) only on cartridge labels; brass (#b08a4a) only for volser plates, selection and the current nav item; teal for healthy, rust red for failed, both with word and icon. Archivo for UI, JetBrains Mono only for timestamps, sizes and log text.

STORY: The operator sees in one glance whether last night worked, finds the failed cartridge pinned first, opens its log, and reruns without SSH.

FIRST VIEWPORT: Rail left (Repositories, Run history, Schedule, Environment). Header: title, repo/archive/disk totals, Pause and Run backup now at right. A four-cell facts strip: last run, result, next run, 90-night bar strip. Failure banner when a repo failed. Below, the tape rack (Rack/Table toggle, filter): failed cartridges first, then tonight's new archives, then by slot; each slot row has a volser plate, name over status word+icon, a five-block label of retained archive dates (newest first), and size over the ramp.

FORM: Safe-Deposit Vault, position 3 of 7 on the grounded list. seed:96d52474e8a5e2f9. Raises: stable volsers (Saville), fixed 5-step size ramp (star atlas), one text size for slot data (acetate manual), committed rail field (zoo map), 90-night hairline strip (datamatics).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
