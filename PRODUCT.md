# Product

## Register

product

## Users

A single operator (the repo owner) plus, occasionally, one or two teammates
at Raven Games. They reach this panel from a browser over Tailscale, usually
in one of two states:

1. **Something broke.** A Discord alert fired, or a report didn't land in
   Pulse. They need to know which job failed, when, and what the log says,
   in that order, fast.
2. **A deliberate operation.** Forcing a backup before maintenance, changing a schedule, or flipping a config
   value before a run.

The job to be done: answer "did it run, did it work, and what happened?"
without SSH-ing into an Unraid box and running `docker exec`.

## Product Purpose

A web control panel for Teacaddy, which runs one job: nightly backups of
every Gitea repository (about 60 repos, 5 archives each, on the Vault host).
The other jobs moved to Pulse on 2026-12-02.

Today every operational question requires SSH. The panel makes job state,
run history, per-run logs, manual triggering, schedule changes, and
environment configuration reachable from a browser.

Success: an operator diagnoses a failed nightly job from their phone or
laptop in under a minute, and never opens a terminal to trigger a re-run.

## Brand Personality

**Calm, factual, unhurried.** The panel reports state; it does not editorialize
or celebrate. A successful run is a quiet green mark, not a confetti moment.

Voice: plain and specific. "Failed after 4m 12s" rather than "Oops! Something
went wrong." Errors state what happened and what to do. Numbers and timestamps
are exact. Nothing is hidden behind a friendly euphemism, because the reader
is the person who has to fix it.

Three words: **legible, honest, quiet.**

## Anti-references

- **Consumer SaaS cheer.** No celebratory empty states, no mascots, no
  exclamation marks. This is infrastructure.
- **The literal Vercel/Linear clone.** Pure black-and-white with an electric
  blue or violet accent is the saturated default for deploy dashboards. Use
  the vocabulary (status pills, run rows, log panes), not the palette.
- **Grafana density-for-its-own-sake.** Sixty repos is not a wall of panels.
  Don't build a monitoring cockpit for something that fits on one screen.
- **Status conveyed by color alone.** Every state carries a text label and a
  distinct shape/icon, never just red-vs-green.
- **Dashboards that bury the failure.** If something is broken, it is the
  first thing visible, not row six of a uniform grid.

## Design Principles

1. **Failure surfaces first.** The layout's job is to make a broken run
   impossible to miss. A healthy panel can be boring; a broken one must be
   loud. Sorting, color, and position all serve this.

2. **Never imply a capability that doesn't exist.** Env edits require a
   restart, runs cannot be cancelled, and a job's code path is not editable.
   The UI states these limits plainly rather than offering a button that
   quietly does nothing. Honesty about constraints beats a tidier-looking
   interface.

3. **Destructive actions look destructive.** Triggering a full backup run
   or rewriting credentials should feel materially different from
   viewing a log. Weight, confirmation, and color mark the difference.

4. **Density without noise.** Sixty repos, five archives each. Show real
   information at a glance, but resist borders and panels around every
   element. Whitespace and typographic hierarchy carry the structure.

5. **Legible before pretty.** The primary content is timestamps, status
   words, and monospace log text, often read while stressed. Contrast and
   type size serve reading first; decoration never competes with the log.

## Accessibility & Inclusion

- **WCAG 2.1 AA.** Body text ≥4.5:1, large text ≥3:1, verified rather than
  assumed. Log text in particular must not be low-contrast gray.
- **Never color alone.** Run status is always word + shape + color together,
  so red/green colorblindness never hides a failure.
- **Full keyboard operation.** Every action reachable without a mouse, with
  visible focus rings. The operator may be working over a slow remote link.
- **`prefers-reduced-motion` respected.** The only meaningful motion is the
  running-job pulse and log auto-scroll; both have static alternatives.
- **Light and dark themes** driven by `prefers-color-scheme`, each with its
  own verified contrast, not one inverted from the other.
