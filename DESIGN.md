---
name: Teacaddy
description: The Teacaddy panel as a safe-deposit vault; every Gitea repo is a labeled tape cartridge in one rack, and last night's run is the vault log.
colors:
  rail: "#23272b"
  rail-raised: "#34393e"
  rail-ink: "#c9cdd0"
  rail-ink-muted: "#9aa0a5"
  rail-mark-shell: "#474e55"
  ground: "#e9ebec"
  face: "#ffffff"
  face-raised: "#f4f5f6"
  line: "#d3d7da"
  line-soft: "#e3e6e8"
  ink: "#1f2326"
  ink-muted: "#4f565c"
  ink-faint: "#656c72"
  brass: "#b08a4a"
  brass-ink: "#7a5d2a"
  brass-soft: "#f4ecdd"
  ok: "#2f7d6b"
  ok-ink: "#25665a"
  err: "#c0392b"
  err-ink: "#9b2b20"
  err-soft: "#fbeceb"
  err-line: "#e7b3ad"
  run: "#3d5a9e"
  run-soft: "#e8edf8"
  log-night: "#15181b"
  log-bar: "#1d2125"
  log-ink: "#d9dde0"
  log-warn: "#e8c27a"
  log-error: "#f08a7e"
  log-time: "#7f878e"
  label-g1: "#f2c94c"
  label-g2: "#b9c86e"
  label-g3: "#a7bacd"
  label-g4: "#bba6e2"
  label-g5: "#dcab93"
typography:
  headline:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "12.5px"
    fontWeight: 500
    lineHeight: 1.4
  fact:
    fontFamily: "JetBrains Mono, ui-monospace, Consolas, monospace"
    fontSize: "19px"
    fontWeight: 500
    lineHeight: 1.3
    fontFeature: "tnum"
  data:
    fontFamily: "JetBrains Mono, ui-monospace, Consolas, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  log:
    fontFamily: "JetBrains Mono, ui-monospace, Consolas, monospace"
    fontSize: "12.5px"
    fontWeight: 400
    lineHeight: 1.7
rounded:
  pin: "2px"
  plate: "4px"
  nav: "6px"
  control: "7px"
  panel: "8px"
  rack: "10px"
  chip: "999px"
spacing:
  hair: "1px"
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  page-x: "34px"
components:
  button-primary:
    backgroundColor: "{colors.rail}"
    textColor: "{colors.face}"
    rounded: "{rounded.control}"
    padding: "9px 15px"
  button-secondary:
    backgroundColor: "{colors.face}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "9px 15px"
  button-danger:
    backgroundColor: "{colors.face}"
    textColor: "{colors.err-ink}"
    rounded: "{rounded.control}"
    padding: "9px 15px"
  cartridge-plate:
    backgroundColor: "{colors.brass-soft}"
    textColor: "{colors.brass-ink}"
    typography: "{typography.data}"
    rounded: "{rounded.plate}"
    padding: "2px 8px"
  cartridge-plate-failed:
    backgroundColor: "{colors.err}"
    textColor: "{colors.face}"
    rounded: "{rounded.plate}"
    padding: "2px 8px"
  rack-slot:
    backgroundColor: "{colors.face}"
    textColor: "{colors.ink}"
    padding: "12px 18px"
  rack-slot-failed:
    backgroundColor: "{colors.err-soft}"
    textColor: "{colors.ink}"
    padding: "12px 18px"
  label-block:
    backgroundColor: "{colors.label-g1}"
    textColor: "{colors.ink}"
    typography: "{typography.log}"
    rounded: "{rounded.pin}"
    size: "58px x 30px"
  rail-nav-item:
    backgroundColor: "{colors.rail}"
    textColor: "{colors.rail-ink}"
    rounded: "{rounded.nav}"
    padding: "9px 10px"
  rail-nav-item-current:
    backgroundColor: "{colors.rail-raised}"
    textColor: "{colors.face}"
    rounded: "{rounded.nav}"
    padding: "9px 10px"
  chip:
    backgroundColor: "{colors.face}"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.chip}"
    padding: "5px 11px"
  chip-pressed:
    backgroundColor: "{colors.face-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.chip}"
    padding: "5px 11px"
  input-text:
    backgroundColor: "{colors.face}"
    textColor: "{colors.ink}"
    typography: "{typography.data}"
    rounded: "{rounded.control}"
    padding: "9px 11px"
  alert-failure:
    backgroundColor: "{colors.err-soft}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "12px 16px"
  banner-running:
    backgroundColor: "{colors.run-soft}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "12px 16px"
  run-row-selected:
    backgroundColor: "{colors.brass-soft}"
    textColor: "{colors.ink}"
    padding: "11px 14px"
  log-panel:
    backgroundColor: "{colors.log-night}"
    textColor: "{colors.log-ink}"
    typography: "{typography.log}"
    rounded: "{rounded.panel}"
    padding: "14px 16px"
---

# Design System: Teacaddy

Brand: the tape-cartridge mark and wordmark live in `brand/` (`mark.svg`, `mark-dark.svg` for dark grounds such as the rail, `favicon.svg`, `lockup.svg`); usage is in `design/brand.html`. The product is always written `Teacaddy`, in one weight and one colour; the rail lockup is the 40px mark beside the name (Archivo 700, 17px) over the descriptor "Backups for Gitea" (500, 12.5px, rail-ink-muted), separated from the nav by a rail-raised seam. On the rail the mark's shell is `#474e55`. "Vault" names the host and the visual world, never the product.

## Overview

**Creative North Star: "The Safe-Deposit Vault"**

Every Gitea repository is a labeled tape cartridge in one rack, and last night's run is the vault log. (The rack replaced the original deposit-box wall on 2026-12-02 at the operator's request; the vault shell, palette and rules are unchanged.) A committed gunmetal rail holds the building's navigation as a full field; to its right a pale steel ground carries one framed rack of white cartridge slots. The operator reads the rack in one glance: failed cartridges are pinned first and are the loudest thing on screen, tonight's new archives follow, and everything else sits quietly in slot order.

The system is calm and factual. Health is a quiet teal mark with a word; nothing celebrates. Brass is the vault's only metal, kept for the things a vault engraves or lights: cartridge plates (volser), the current room in the rail, the selected log entry, focus and selection. Machine facts (times, sizes, paths, volsers, config values, log lines) are set in JetBrains Mono so they line up and read as data; everything a person says is Archivo.

Density is operational, not decorative: one text size for slot data, a fixed five-step size ramp, a five-block cartridge label per repo (one block per retained archive), a 90-night hairline strip. Light and dark follow the OS (`prefers-color-scheme`), with the same roles in both.

**Key Characteristics:**
- Gunmetal rail as a full field, never a stripe.
- One framed tape rack of full-width slots with 1px shared seams; only its outer corners round.
- Brass reserved for plates, the current nav icon, the selected run, focus and selection.
- Failure is the loudest state; success is quiet.
- Mono only for machine literals; Archivo for all language.
- The log is always night, in both themes.

## Colors

Cool steel neutrals around a dark gunmetal field, one warm metal (brass), and three status hues that each always travel with a word and an icon.

### Primary
- **Gunmetal Rail** (rail): the navigation field, primary button fill, and the pressed segment of the view toggle. Raised gunmetal (rail-raised) marks hover and the current nav item.
- **Vault Brass** (brass, brass-ink, brass-soft): cartridge volser plates (brass-soft face, brass-ink characters), the write-protect tab in the cartridge mark, the current nav item's icon, the selected run row (brass-soft), focus rings and text selection.

### Secondary (status)
- **Label Stock** (label-g1 to label-g5): the five generation colours of a cartridge label, newest (g1, yellow) to oldest (g5, clay). Fixed in both themes like printed label stock, always with ink text (7:1 or better). Never used for status; empty generations are a dashed seam outline.
- **Ledger Teal** (ok, ok-ink): healthy. Success nights in the 90-night strip, "Unchanged" and "Success" status words.
- **Rust** (err, err-ink, err-soft, err-line): failure. Failed slot face and frame, its plate, failure banner, failed nights, the rail's failure count, danger buttons.
- **Signal Blue** (run, run-soft): the running banner and its progress bar only.

### Neutral
- **Pale Steel Ground** (ground): page background behind every panel.
- **Slot Face** (face) and **Raised Face** (face-raised): panels, rack slots, inputs; raised face for hover, table heads, the latest archive row, pressed chips.
- **Seam** (line) and **Soft Seam** (line-soft): borders, rack seams, empty label blocks and nights; soft seam for row dividers inside a panel.
- **Ink** (ink, ink-muted, ink-faint): text at three strengths; ink-faint also draws the size ramp fill and labels.
- **Log Night** (log-night, log-bar, log-ink, log-warn, log-error, log-time): the run log panel, fixed dark in both themes.

### Named Rules
**The Brass Is Engraving Rule.** Brass appears only on cartridge plates, the current nav icon, the selected run row, focus rings and text selection. It is never a button, a status, or a fill for emphasis.

**The Loudest Failure Rule.** A failed cartridge slot is the loudest object on any screen: err-soft face, a 2px inset rust frame, and a solid rust plate with white numerals. No other state earns a filled plate or a frame.

**The Word-And-Icon Rule.** Every status color is paired with its word and its icon (check, up-arrow, x). Color alone never carries state.

**The One Blue Rule.** Signal blue means "a run is in progress" and nothing else.

## Typography

**Display Font:** none; headlines use Archivo Bold.
**Body Font:** Archivo (with system-ui, sans-serif)
**Label/Mono Font:** JetBrains Mono (with ui-monospace, Consolas, monospace), tabular numerals

**Character:** Archivo is a sturdy grotesque that reads like engraved signage; JetBrains Mono is the ledger. The pairing separates what a person says from what the machine recorded.

### Hierarchy
- **Headline** (700, 26px, 1.15, -0.01em): one page title per view.
- **Title** (600, 16 to 20px): section heads ("Tape rack" 17px, panel heads 16px, drawer title 20px).
- **Body** (400, 14px, 1.5): sentences, banners, hints (13 to 13.5px for hints and notes).
- **Label** (500, 12.5px): fact labels and table headers, sentence case, never uppercase.
- **Fact** (mono 500, 19px): the facts strip values (times, durations). A non-numeric result ("1 failed") switches to Archivo 600 in err-ink.
- **Data** (mono 400, 13px): one size for all slot data, archive rows, env names and values, paths.
- **Log** (mono 400, 12.5px, 1.7): run log lines.

### Named Rules
**The Ledger Rule.** Mono is for machine literals only: times, dates, durations, sizes, counts, volsers, paths, cron expressions, env names and values, log text. Labels, names, status words and sentences are Archivo.

**The One Size Rule.** All data inside a slot uses one text size (13px; label blocks 12.5px); hierarchy inside a slot comes from weight and color, not size.

## Layout

A two-column shell: a 236px sticky rail and a fluid main column (padding 26px 34px 48px) whose views stack in 20px gaps. Each view opens with a head row: title and one-line summary at left, actions pushed right.

The Repositories view runs top to bottom: head with totals, the inline confirm strip when asked, a four-cell facts strip (three equal cells plus a 1.4fr cell for the 90-night strip), the failure or running banner, the rack header (Rack/Table segment, filter chips, filter input), then the tape rack. The rack is a column header row plus one full-width slot per repo on a four-column grid: 84px plate, flexible repository (name over status), 302px label (five 58px blocks), 132px size. Below the rack (and the table view) sits a pager: "Showing a–b of n repos", a rows-per-page select (15 default, 30, All), and Prev / numbered pages / Next buttons (current page filled ink, others outlined); filtering, sorting or changing page size returns to page 1, and failed cartridges stay on page 1 under the default order. Run history is a split: a 340px run list beside the log.

Spacing steps are 4, 8, 12, 16, 20px, with 1px hairlines for seams.

Responsive: at 1100px the facts strip becomes two columns and splits stack. At 760px the rail becomes a sticky top bar of four icon-over-label tabs (logo and host hidden, failure count pinned to the tab corner), main padding drops to 18px 16px, head buttons go full-width, the 90-night cell spans both columns, and each slot restacks: plate beside name and status, the label full-width with flexible blocks, size and ramp on one line; the rack header hides.

## Elevation & Depth

Mostly flat, with tonal layering doing the work: rail darker than ground, ground darker than faces, raised faces for hover. One soft ambient shadow lifts the two surfaces that summarize or interrupt (the facts strip and the confirm strip). The repo drawer is the only overlay and casts a broad left shadow.

### Shadow Vocabulary
- **Ambient** (`box-shadow: 0 1px 2px rgb(31 35 38/.06), 0 4px 14px rgb(31 35 38/.05)`; dark `0 1px 2px rgb(0 0 0/.3), 0 6px 18px rgb(0 0 0/.25)`): facts strip, confirm strip.
- **Drawer** (`box-shadow: -18px 0 40px rgb(0 0 0/.12)`): the repo detail drawer.
- **Failure frame** (`box-shadow: inset 0 0 0 2px` err): failed slots only; a frame, not a lift.

### Named Rules
**The Flat Rack Rule.** Slots never cast shadows. The rack is one flat panel; a slot changes only its face color on hover.

## Shapes

Gently squared. Radii step from 2px (label blocks, ramp) through 4px (plates, tags), 6px (nav items), 7px (buttons, inputs, segment), 8px (panels, banners, log) to 10px (facts strip and the rack). Chips are the only pill. Slots are square; the rack's outer frame carries the rounding and clips them.

### Named Rules
**The One Rack Rule.** The tape rack is a single framed list: 1px shared seams drawn by the rack's background showing through a 1px gap, one 1px outer border, 10px radius on the outer corners only. Slots are never separate rounded cards.

## Components

### Buttons
- **Shape:** squared-soft (7px), Archivo 600 14px, 9px 15px, 16px icon with 8px gap.
- **Primary:** gunmetal fill, white text; hover deepens to black. In dark mode it inverts to light ink fill (#eceef0) with rail-dark text.
- **Secondary:** face fill, seam border, ink text; hover darkens the border to ink-faint.
- **Danger:** face fill, err-line border, err-ink text (Pause nightly backups).
- **Disabled:** 55% opacity, not-allowed cursor; the Run button reads "Running" while a run is live.

### Confirm strip
Irreversible actions confirm inline, in a face strip with an ink-faint border and ambient shadow placed directly under the head: a bold question, the consequence in plain words, then a secondary "keep" choice and a primary go choice. Focus moves to the go button and returns to the trigger on cancel.

### Chips and segment
- **Chips:** pills with a seam border, Archivo 500 13px, counts inline ("Failed 1"). Pressed: ink border, ink text, raised face.
- **Segment:** joined buttons in a 7px frame; pressed segment is gunmetal with white text.

### Cards / Containers
- **Panels:** face, 1px seam border, 8px radius, 18px 20px padding, 12px internal gap.
- **Facts strip:** one 10px-radius face divided into cells by soft-seam left borders; 14px 18px cell padding.

### Inputs / Fields
- **Style:** face fill, seam border, 7px radius, mono 15px (13px in the env table), ink text.
- **Focus:** 2px brass outline at 1px offset (the filter shows it on the whole field via focus-within).

### Navigation
Rail items: Archivo 500, 9px 10px, 6px radius, rail-ink text with a 16px stroke icon. Hover and current both lift to rail-raised with white text; the current item's icon turns brass. A rust count badge (mono 12px, white) sits at the right edge of an item that holds failures.

### Tape Cartridge Slot (signature)
A full-width row in the rack: brass volser plate (`RG001`, mono 600 14px), repository name with its owner prefix in ink-faint over the status word with icon (13px, 600), the cartridge label, and size (mono 13px) over the five-step size ramp (44px track, 20% steps at 10MB, 100MB, 500MB, 1GB), right-aligned. The label is five 58 by 30px blocks in label-stock g1 to g5, newest first, each showing its archive date as `MM-DD` in mono 12.5px ink; a repo keeping fewer than five shows dashed empty blocks. A slot whose newest archive landed tonight underlines its first block with a 3px ink bar. Failed slots take the err-soft face, 2px inset rust frame and solid rust plate. Ordering: failed first, then new archives, then slot number. Volsers are stable.

### Status banners
- **Failure banner:** err-soft, err-line border, rust alert icon, bold repo name in err-ink, the error in plain words with inline code chips, a link to the run log.
- **Running banner:** run-soft with a seam border, blue clock icon, progress "Repo 17 of 63", a 4px blue bar, and the note that runs can't be cancelled. It replaces the failure banner while live.

### 90-night strip
Ninety 3px-max hairline bars, 24px tall, 2px gaps: teal at 75% opacity for good nights, solid rust for failures, seam for no data. Legend underneath: start date, failure count, end date. Labelled as an image with the failure dates spelled out.

### Run log
Always-dark panel (log-night), a log-bar header with the run title and a line filter, then mono 12.5/1.7 lines: timestamps in log-time, warnings in log-warn, errors in log-error. The selected run in the list beside it takes brass-soft.

### Repo drawer
A right-side sheet (min(460px, 100%)) sliding in over 350ms on the expo-out ease: plate, name, status, retained archives (latest row on raised face), and a key/value list in mono. Escape closes it.

## Do's and Don'ts

### Do:
- **Do** pin failed cartridges first and give them the err-soft face, 2px inset rust frame and solid rust plate.
- **Do** keep brass to cartridge plates, the current nav icon, the selected run row, focus rings (2px, 2px offset) and text selection.
- **Do** pair every status color with its word and icon.
- **Do** draw the tape rack as one framed list with 1px shared seams and 10px outer corners only.
- **Do** keep label-stock colours for archive generations only, always with ink text.
- **Do** set times, sizes, paths, volsers, config values and log text in JetBrains Mono with tabular numerals, and everything else in Archivo.
- **Do** confirm irreversible actions in an inline confirm strip that states the consequence in plain words.
- **Do** keep the run log dark in both themes.

### Don't:
- **Don't** use brass for buttons, status, or emphasis.
- **Don't** use signal blue for anything but a run in progress.
- **Don't** color "New archive" brass or blue; it is ink with an up-arrow.
- **Don't** add side stripes (border-left accents) to slots, banners or rows; state is carried by face, frame, plate and word.
- **Don't** use browser `confirm()` or `alert()` dialogs.
- **Don't** split the rack into separate rounded, shadowed cards.
- **Don't** use a label-stock colour to mean status; red, teal and blue stay with failure, health and running.
- **Don't** set labels, names or sentences in mono.
- **Don't** fall back to the stat-tiles-plus-table admin default.
