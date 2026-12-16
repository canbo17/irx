---
name: irExploitTool by CALE
description: Shared CALE instrument look, documented from InSAR Studio (../01_InSARProcTool/frontend, 2026-12-11)
colors:
  night: "#070b14"
  night-raised: "#0b1220"
  panel: "#0f172a"
  panel-raised: "#131d33"
  field: "#0b1324"
  control: "#111c31"
  hairline: "#1e293b"
  hairline-strong: "#2a3a52"
  ink: "#e2e8f0"
  ink-muted: "#8b9bb4"
  signal-sky: "#38bdf8"
  signal-violet: "#818cf8"
  gradient-sky: "#0284c7"
  gradient-violet: "#6d28d9"
  tab-blue: "#1d4ed8"
  ok-mint: "#34d399"
  warn-amber: "#fbbf24"
  err-coral: "#f87171"
  cale-green: "#347048"
  print-green: "#1f5f3a"
typography:
  body:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  brand:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    letterSpacing: "0.4px"
  title:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "13.5px"
    fontWeight: 600
    letterSpacing: "0.2px"
  label:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 400
  eyebrow:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "10.5px"
    fontWeight: 600
    letterSpacing: "1.2px"
  guide-body:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.6
  mono:
    fontFamily: "ui-monospace, Menlo, monospace"
    fontSize: "11px"
    fontWeight: 400
rounded:
  xs: "6px"
  sm: "7px"
  md: "8px"
  card: "10px"
  tabs: "12px"
  pill: "999px"
spacing:
  xxs: "4px"
  xs: "6px"
  sm: "8px"
  md: "12px"
  lg: "16px"
components:
  button:
    backgroundColor: "{colors.control}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "7px 12px"
  button-primary:
    backgroundColor: "{colors.gradient-sky}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "7px 12px"
  button-small:
    backgroundColor: "{colors.control}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "4px 9px"
  icon-button:
    backgroundColor: "#0e182b"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    size: "28px"
  input:
    backgroundColor: "{colors.field}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "5px 8px"
  tab:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.md}"
    padding: "6px 12px"
  tab-active:
    backgroundColor: "{colors.tab-blue}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "6px 12px"
  card:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "12px 14px"
  tag:
    backgroundColor: "#13213a"
    textColor: "#bae6fd"
    rounded: "{rounded.pill}"
    padding: "1px 8px"
  segmented:
    backgroundColor: "{colors.field}"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.md}"
    padding: "2px"
  topbar:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink}"
    height: "52px"
    padding: "0 14px"
---

# Design System: irExploitTool by CALE

> **Baseline, not a cage (user, 2026-12-11).** This file starts from InSAR Studio's look so the CALE apps feel related. Where a more independent design serves irExploitTool better (live optics stepper, knobs, image compare, PSF/MTF views), prefer that: change this file on purpose, note the date and the reason, and keep the brand lockup and print rules.

## Overview

**Creative North Star: "The Night Lab Bench"**

A dark, precise instrument workspace. The bench is near-black slate (#070b14) so that images, PSFs, wavefront maps and plots are the brightest, most saturated things on screen; the chrome around them is quiet, cool and compact. Every control is small, exact and close to the thing it changes, the way knobs sit next to a scope trace.

This look is shared by every CALE application (InSAR Studio first, irExploitTool second). It is an Operate-mode system: density and scanability over spectacle, known patterns (tabs, segmented controls, sliders, tables) over invention. The single flourish is the sky-to-violet gradient, reserved for the one thing that is "on" or "go" at any moment. The CALE green belongs to the brand mark and to printed documents, not to the working UI.

**Key Characteristics:**
- Dark slate layers separated by 1px hairlines, not shadows.
- 13px Inter body, compact controls (28px icon buttons, 7px 12px buttons).
- One gradient (#0284c7 -> #6d28d9 at 135deg) marks the primary action, the active tab and "on" switches.
- Status speaks through tinted pills: mint ok, amber running/warn, coral error.
- Data panels float overlays (headers, legends) on translucent night glass with a 6px blur.
- Printed manuals flip to a white page with CALE green headings.

## Colors

A cool slate night with a sky/violet signal and three status hues; colour is spent on data and state, never on decoration.

### Primary
- **Signal Sky** (#38bdf8): focus borders, hover borders, slider/checkbox/progress accent, icon tint in the brand area, active-option borders.
- **Gradient Sky -> Gradient Violet** (#0284c7 -> #6d28d9, 135deg): primary button, play button, switch "on" track. The active tab uses the deeper Tab Blue (#1d4ed8) -> #6d28d9 with a soft indigo glow.

### Secondary
- **Signal Violet** (#818cf8): secondary accent; guide chevrons, the violet end of the brand-name gradient (#38bdf8 -> #a78bfa).

### Neutral
- **Night** (#070b14): app background, the bench itself.
- **Night Raised** (#0b1220): side panels, docks, animator strips.
- **Panel / Panel Raised** (#0f172a / #131d33): card fill, as a top-to-bottom gradient (Panel Raised at the top).
- **Field** (#0b1324): inputs, selects, the tab tray, segmented controls.
- **Control** (#111c31): default button fill; hover rows sit near #0e1b30.
- **Hairline / Hairline Strong** (#1e293b / #2a3a52): every border; Strong for interactive edges (inputs, buttons).
- **Ink** (#e2e8f0): primary text. **Ink Muted** (#8b9bb4): labels, hints, eyebrows, inactive tabs.

### Status
- **Ok Mint** (#34d399), **Warn Amber** (#fbbf24), **Err Coral** (#f87171). As pills they become dark tinted fills with a matching border and a light text tint (ok: #0b2a22 / #065f46 / #6ee7b7; running: #2a230b / #78350f / #fcd34d; error: #2a1215 / #7f1d1d / #fca5a5).

### Brand
- **CALE Green** (#347048): the logo colour and the "by" in "Product by CALE". **Print Green** (#1f5f3a): headings in printed or PDF manuals (#2f7d4e for section rules).

### Named Rules
**The Brightest-Thing Rule.** The data is the brightest element on screen. Chrome stays in slate and muted ink; if a control outshines the image or plot it governs, tone the control down.

**The One Gradient Rule.** The sky-to-violet gradient appears only on what is primary or switched on right now (one primary button per panel, the active tab, "on" switches, play). Never on cards, headers, or decoration.

**The Green-Stays-Home Rule.** CALE green is for the brand mark and print. It is not an accent, a success colour, or a button colour in the app.

## Typography

**Body Font:** Inter, falling back to the system UI stack. One family for everything; hierarchy comes from size, weight and tracking, not from a second face.
**Mono:** ui-monospace / Menlo, for paths, IDs, codes and numeric dumps.
**Brand "by":** Avenir Next / Century Gothic / Futura, weight 800 at 0.72em, in CALE green; used only inside the brand lockup.

### Hierarchy
- **Brand** (700, 15px, 0.4px tracking): product name in the top bar; the name itself is a #38bdf8 -> #a78bfa text gradient.
- **Title** (600, 13.5px, 0.2px tracking): card headings.
- **Body** (400, 13px, line-height 1.45): everything by default.
- **Label** (400, 12px, muted): slider labels, hints, table text, small buttons.
- **Eyebrow** (600, 10.5px, uppercase, 1.2px tracking, muted): side-panel section headings.
- **Tag** (11.5px): status pills and small print.
- **Guide body** (14px, line-height 1.6, max width 980px): the User Guide, the only long-reading surface.

## Layout

- Full-window app: the shell is a column (52px top bar + one view) and never scrolls the page; each view fits the window and scrolls internally only if it cannot.
- Workspace pattern: a fixed left side panel (268px, Night Raised, 12px padding, 16px gap between groups) + a main area of plot panels in a CSS grid with 6px gaps.
- Split views use fixed side columns (360px or 520px) beside a flexible main column, with 8px gutters.
- Docked strip at the bottom for traces/time series (about 290px tall).
- Spacing rhythm is tight: 4, 6, 8, 12, 16px. Controls in a row use 6px gaps; card padding is 12px 14px.
- Desktop first; the top bar scrolls horizontally instead of wrapping on narrow windows.

## Elevation & Depth

Flat, layered by tone. Depth comes from the slate steps (Night -> Night Raised -> Panel -> Panel Raised) and 1px hairlines. Shadows are reserved for things that truly float above the bench.

**Shadow Vocabulary:**
- `0 10px 30px rgba(0,0,0,.5)`: popovers and floating menus.
- `0 8px 24px rgba(0,0,0,.4)`: small dropdown menus.
- `0 2px 12px rgba(99,102,241,.35)`: the active tab's glow (the only coloured shadow).
- Overlay glass: `rgba(8,13,25,.82)` + `backdrop-filter: blur(6px)` + Hairline Strong border, for panel headers and legends on top of plots.
- Modal scrim: `rgba(0,0,0,.55)`.

**The Hairline-First Rule.** Separate with a 1px hairline before reaching for a shadow. A shadow means "this floats and will go away".

## Shapes

Gently rounded, never pill-shaped except where pills mean something: inputs 7px, buttons and segmented controls 8px, cards and plot frames 9-10px, the tab tray 12px, status tags and the job pill fully round (999px), switches fully round, the play button a circle. Legend colour bars use 3px. Borders are always 1px; a 3px left border in the series colour marks a series card.

## Components

### Buttons
Compact and quiet until primary.
- **Default:** Control fill (#111c31), Hairline Strong border, 8px radius, 7px 12px padding, icon + label with a 6px gap. Hover: border turns Signal Sky. Disabled: 45% opacity.
- **Primary:** the gradient (135deg, #0284c7 -> #6d28d9), no border, white 600 text; hover brightens 10%.
- **Ghost:** transparent fill, same border. **Small:** 4px 9px, 12px text.
- **Icon button:** 28px square, 7px radius, #0e182b fill; hover or "on" turns border and icon Signal Sky. **Play:** 32px gradient circle.

### Tabs (top bar)
A Field-coloured tray (12px radius, 4px padding, hairline border) holding icon + label buttons in Ink Muted. Hover: Ink on #111c31. Active: white text on the #1d4ed8 -> #6d28d9 gradient with the indigo glow.

### Inputs and selects
Field fill (#0b1324), Hairline Strong border, 7px radius, 5px 8px padding, no outline; focus turns the border Signal Sky. Range sliders, checkboxes and progress bars use Signal Sky as `accent-color`. A slider is a label (12px muted) stacked over the range with a 3px gap.

### Segmented control and switch
- **Segmented:** Field tray with 2px padding; options in Ink Muted; the selected option gets a #1e293b fill and white text.
- **Switch:** 34x19px track, Hairline fill when off, gradient when on; 13px knob slides 15px.

### Cards
Panel Raised -> Panel vertical gradient, 1px hairline, 10px radius, 12px 14px padding. Header row: Title on the left, tags or muted meta on the baseline. Warning card: amber border and amber text. Key-value lists: two-column grid, muted keys, right-aligned 500-weight values.

### Tags (status pills)
Full round, 1px 8px padding, 11.5px. Default info: #13213a fill, #1e3a5f border, #bae6fd text; ok/done, running/queued and bad/failed use the status triplets in Colors.

### Plot panels (signature component)
A plot or image fills a 9px-radius hairline frame. Overlays float in the corners on night glass: a panel header (top-left) with a borderless select for the layer and a one-line amber subtitle, a legend (bottom-right, 190px, 9px colour bar, 11px ticks), and settings in a popover (220px, Field fill, deep shadow). Plotly is the plotting library.

### Tables
12px text, sticky header on #0e182b in muted 500 weight, hairline row rules, hover row #0e1b30, selected row dark amber (#2a230b).

### Job pill
Top-bar pill (#0c1a2e fill, #1e3a5f border, #bae6fd text) showing the running job, a 70px progress bar and a spinning icon; click to open the job.

### User Guide and printed manual
Collapsible sections on #0c1527 with hairline borders; h4 in #c7d2fe; links #7dd3fc; inline code on #1e293b. Print or PDF switches to a white page: section rules in #2f7d4e, headings in Print Green, links #1d4ed8, figures never split.

### Brand lockup
"Product name" in the sky-to-violet text gradient, "by" in CALE green (geometric heavy face), then the CALE wordmark image at 0.78x the text size. The name comes from `irx/_branding.py` / `frontend/src/lib/brand.ts`, never hard-coded.

## Do's and Don'ts

### Do:
- **Do** keep data the brightest thing on screen; chrome lives in the slate neutrals (#070b14 to #131d33) and muted ink (#8b9bb4).
- **Do** use the sky-to-violet gradient (#0284c7 -> #6d28d9) for exactly one primary action per panel, the active tab and switched-on states.
- **Do** separate surfaces with 1px hairlines (#1e293b, #2a3a52 for interactive edges) before using any shadow.
- **Do** show focus with a Signal Sky (#38bdf8) border on every focusable control.
- **Do** put plot headers and legends on night glass (rgba(8,13,25,.82), 6px blur) inside the plot frame.
- **Do** use status pills with the mint / amber / coral triplets for job and result state.
- **Do** switch to the white print theme with CALE green headings for any printed or PDF output.

### Don't:
- **Don't** use CALE green (#347048) as a UI accent, success colour or button fill.
- **Don't** put the gradient on cards, headers, panels or decorative elements.
- **Don't** add a second typeface to the app UI; Inter plus monospace only.
- **Don't** let the page itself scroll; views fit the window and scroll inside their own panes.
- **Don't** use drop shadows to separate resting surfaces.
- **Don't** hard-code the product name; read it from the branding module.
