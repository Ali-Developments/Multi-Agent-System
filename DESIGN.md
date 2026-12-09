---
name: DevSim AI
description: An AI-powered platform where juniors work real tickets and get them reviewed. Blueprint direction: flat, precise, hairline-drawn, light and dark.
colors:
  ground: "#EEF1F4"
  surface: "#FFFFFF"
  ink: "#0F1722"
  ink-muted: "#4A5565"
  ink-body: "#2B3544"
  line: "#C5CCD6"
  cobalt: "#2447D1"
  cobalt-ink: "#FFFFFF"
  cobalt-wash: "#E4E9FA"
  cobalt-wash-ink: "#1A339A"
  cobalt-wash-line: "#B8C4F0"
  role-client: "#9A6722"
  role-pm: "#0F6B63"
  role-senior: "#3D5A80"
  role-qa: "#B5524A"
  verdict-pass: "#1B5A37"
  verdict-changes: "#7A400B"
  verdict-fail: "#8E2A1F"
  ground-dark: "#0B1220"
  surface-dark: "#111B30"
  ink-dark: "#E8EDF7"
  ink-muted-dark: "#9AA7BD"
  ink-body-dark: "#C3CCDD"
  line-dark: "#2A3A5C"
  cobalt-dark: "#6C8CFF"
  cobalt-ink-dark: "#0B1220"
  cobalt-wash-dark: "#1A2850"
  cobalt-wash-ink-dark: "#BCCBFF"
  cobalt-wash-line-dark: "#34478A"
  role-client-dark: "#D9A04A"
  role-pm-dark: "#4DB6A8"
  role-senior-dark: "#8FB0E0"
  role-qa-dark: "#E08A80"
  verdict-pass-dark: "#8FE0B0"
  verdict-changes-dark: "#F7C27A"
  verdict-fail-dark: "#F6A79D"
typography:
  display:
    fontFamily: "IBM Plex Sans, IBM Plex Sans Arabic, system-ui, sans-serif"
    fontSize: "3.75rem"
    fontWeight: 700
    lineHeight: 1.02
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "IBM Plex Sans, IBM Plex Sans Arabic, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  title:
    fontFamily: "IBM Plex Sans, IBM Plex Sans Arabic, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  body:
    fontFamily: "IBM Plex Sans, IBM Plex Sans Arabic, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  body-sm:
    fontFamily: "IBM Plex Sans, IBM Plex Sans Arabic, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "IBM Plex Mono, ui-monospace, monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0.1em"
  code:
    fontFamily: "IBM Plex Mono, ui-monospace, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.6
rounded:
  sm: "4px"
  md: "6px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "36px"
  3xl: "56px"
components:
  button-primary:
    backgroundColor: "{colors.cobalt}"
    textColor: "{colors.cobalt-ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.sm}"
    padding: "12px 18px"
    height: "44px"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "12px 18px"
    height: "44px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "24px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "12px 14px"
    height: "44px"
  stage:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-muted}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
  stage-current:
    backgroundColor: "{colors.cobalt}"
    textColor: "{colors.cobalt-ink}"
  stage-done:
    backgroundColor: "{colors.cobalt-wash}"
    textColor: "{colors.cobalt-wash-ink}"
  evidence-ref:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.code}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
  avatar:
    textColor: "{colors.cobalt-ink}"
    rounded: "{rounded.sm}"
    size: "40px"
---

> **2026-12-09 update:** the frontend now follows a minimal, neutral direction (see `docs/CHANGELOG.md`, "Minimal UI redesign"). The authoritative tokens are the CSS variables at the top of `frontend/src/index.css`: `--bg`, `--text`, `--accent`, `--border`, role and verdict colours, Inter variable. The Blueprint values below (cobalt, hairline-drawn, IBM Plex Sans) are superseded and kept for history until this file is rewritten.

# Design System: DevSim AI

## Overview

**Creative North Star: "The Blueprint Desk"**

DevSim AI is a workplace, not a chatbot. The interface should feel like a drafting desk in a well-run engineering office: flat paper, fine drawn lines, and one confident blue. Structure comes from hairline borders and type, never from shadow, gradient or decoration. It is precise and a little cold; the warmth comes from clear, human copy, not from the surface. The AI is never personified.

Both light and dark themes are first-class. They share one structure and differ only in their token values. The old dark "hacker IDE" look is a rejected anti-reference, as are neon accents, purple gradients, glow, glassmorphism, grid or pattern backgrounds, and pill badges.

**Key Characteristics:**
- Flat ground, hairline borders, no shadows, no background patterns.
- One accent (cobalt) used for the single main action per view and the current pipeline stage.
- Four fixed role colors, held in reserve for internal role views (logs), never reused for status. Status colors never reused for roles.
- Mono for labels, stages and evidence; sans for everything a person reads.
- No badges or pills: status is plain colored text plus an icon.

## Colors

A cool-paper neutral ground, one cobalt accent, and two small semantic families (roles, verdicts).

### Primary
- **Cobalt** (#2447D1 light, #6C8CFF dark): the one accent. Main button, current pipeline stage, links, focus ring, the "AI" in the wordmark. Text on it is white in light, near-black in dark.
- **Cobalt Wash** (#E4E9FA light, #1A2850 dark): completed pipeline stages and selected rows. Always with Cobalt Wash Ink for text.

### Neutral
- **Ground** (#EEF1F4 light, #0B1220 dark): the page. Never patterned, never gradient.
- **Surface** (#FFFFFF light, #111B30 dark): panels, cards, inputs.
- **Ink** (#0F1722 light, #E8EDF7 dark): primary text and icons.
- **Ink Body** (#2B3544 light, #C3CCDD dark): long-form reading text.
- **Ink Muted** (#4A5565 light, #9AA7BD dark): labels, secondary text. Meets 4.5:1 on Ground and Surface.
- **Line** (#C5CCD6 light, #2A3A5C dark): every border and divider, 1px.

### Agent roles (identity, never status)
The learner-facing product does not show the agents. These colors exist for internal views that must tell roles apart, such as the team log viewer.
- **Client** (#9A6722 light, #D9A04A dark): brown-gold.
- **Project manager** (#0F6B63 light, #4DB6A8 dark): teal.
- **Senior engineer** (#3D5A80 light, #8FB0E0 dark): steel blue.
- **QA** (#B5524A light, #E08A80 dark): clay red.

### Verdicts (status, never identity)
- **Passed** (#1B5A37 light, #8FE0B0 dark), **Changes requested** (#7A400B light, #F7C27A dark), **Not passed** (#8E2A1F light, #F6A79D dark). Always paired with an icon (check, pencil, cross) and a text label.

### Named Rules
**The One Voice Rule.** Cobalt appears on at most one primary action per view plus the current stage. If two things are cobalt and filled, one of them is wrong.

**The No Shared Meaning Rule.** A color never means both a role and an outcome. Role colors are for role marks and labels in internal views only; verdict colors are for verdict text and icons only.

**The No Color Alone Rule.** Role is always monogram plus name; verdict is always icon plus label. Senior's steel blue sits close to cobalt, so hue alone must never separate them.

## Typography

**Display / Body Font:** IBM Plex Sans (with IBM Plex Sans Arabic for Arabic, then system-ui)
**Label / Code Font:** IBM Plex Mono

**Character:** One family, two voices. Sans is the calm human voice; mono is the system voice for anything that is a label, a stage, a file path or evidence. IBM Plex Sans Arabic pairs natively, which matters for voice transcripts and names.

### Hierarchy
- **Display** (700, 3.75rem, 1.02): landing hero and README titles only, tracking -0.02em.
- **Headline** (700, 2rem, 1.1): page titles.
- **Title** (700, 1.375rem, 1.25): panel and task titles.
- **Body** (400, 1rem, 1.55): reading text; cap lines at 70ch.
- **Body Small** (400, 0.875rem, 1.5): dense UI, secondary text.
- **Label** (Mono 500, 0.75rem, 0.1em, uppercase): eyebrows, stage names, section labels.
- **Code** (Mono 500, 0.8125rem, 1.6): evidence refs, code blocks, file paths.

### Named Rules
**The 12px Floor Rule.** Nothing is smaller than 12px (0.75rem). The old UI used 10 to 11px; that is banned.

**The Mono Means System Rule.** Mono is reserved for labels, stages, paths, code and evidence. Never set a paragraph in mono.

## Layout

An app workspace on a 4px base grid. Content max-width is 1320px, centered, with 56px outer padding on desktop and 16px on phones. Panels sit on Ground, separated by 24px gaps; inside panels the rhythm is 12, 16, 24. Density is moderate: this is a reading and working tool, not a wall of widgets. Breakpoints at 390, 768, 1024 and 1440; layouts must hold with zero horizontal overflow at each. The primary workspace is two columns (brief, then work area) collapsing to one under 1024px. Use logical CSS properties (margin-inline, padding-inline-start, text-align: start) so Arabic and RTL content renders correctly.

## Elevation & Depth

Flat. There are no shadows. Depth is a single step from Ground to Surface, drawn by a 1px Line border. Overlays (menus, dialogs) use the same Surface plus a 1px Line border and a scrim of Ink at 40% opacity behind a dialog. Hover and pressed states change background or border color, never lift.

## Shapes

Two radii only: **4px** (buttons, inputs, avatars, stages, code chips) and **6px** (panels, cards, dialogs). No pills, no circles for UI chrome, no fully rounded shapes. The wordmark mark is the one exception (four seats around a table).

## Components

### Buttons
Primary is Cobalt fill with Cobalt Ink text, 44px high, 4px radius, 600 weight. Secondary is Surface with a 1px Line border and Ink text. Hover steps the fill or border one tone; focus shows a 2px Cobalt outline with 2px offset; disabled drops to 50% and sets `cursor: not-allowed`. One primary per view.

### Panels
Surface, 1px Line border, 6px radius, 24px padding. No shadow, no nested panels deeper than two levels.

### Inputs
Surface, 1px Line border, 4px radius, 44px high, 12px by 14px padding. Focus: 1px Cobalt border plus a 2px Cobalt outline. Errors: Verdict Fail text and icon under the field, never color alone.

### Pipeline Stages
Five equal stages in a row: Request review, Hidden tests, QA and Senior review, Merge, Completed. Numbered in Label type. Pending is Surface with Line border and Ink Muted text; current is Cobalt fill; done is Cobalt Wash with Cobalt Wash Ink. On phones they stack vertically.

### Role mark (internal views only)
A 40px square (4px radius) mark in the role color with a bold mono initial, always followed by the role name in text. Never use a colored dot alone, and never give a role a person's name.

### Verdicts
Plain text in a verdict color with a 14px icon to its left. No background, no border, no pill. Placed inline next to the thing judged.

### Evidence References
Mono chip: Surface, 1px Line border, 4px radius, 2px by 6px padding, for file paths and line numbers such as `cache.py:58`. Evidence is always shown with its type (static analysis, document evidence, executed test).

## Do's and Don'ts

### Do:
- **Do** use Cobalt for exactly one primary action per view and the current stage.
- **Do** keep every border 1px Line and every surface flat.
- **Do** pair every role color with a monogram and name, and every verdict color with an icon and label.
- **Do** keep light and dark on identical structure; swap tokens only.
- **Do** meet WCAG AA, show visible focus on every control, support reduced motion, and keep touch targets at 44px.
- **Do** use logical CSS properties so Arabic content mirrors correctly.

### Don't:
- **Don't** use badges, pills or tinted chips for status or roles.
- **Don't** add shadows, gradients, glow, glass blur, or grid, dot or noise backgrounds.
- **Don't** use violet or lavender anywhere in the brand.
- **Don't** reuse a role color for a verdict or a verdict color for a role.
- **Don't** personify the AI: no agent names, characters or avatars in the product.
- **Don't** set any text under 12px or any paragraph in mono.
- **Don't** put a second filled cobalt element next to the primary action.
- **Don't** carry over the old frontend's tokens, hex values or class names.
