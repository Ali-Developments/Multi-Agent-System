# Design System — Nile Software Systems ("Precision Engineering Studio")

Generated and persisted using **UI/UX Pro Max** ([`design-system/nile-software-systems/MASTER.md`](../design-system/nile-software-systems/MASTER.md)) and implemented in [`frontend/src/index.css`](../frontend/src/index.css) and [`frontend/src/design-system/tokens.ts`](../frontend/src/design-system/tokens.ts).

---

## 1. Aesthetic Direction & Domain Persona

- **Persona**: *Nile Software Systems — Virtual Engineering Workplace*
- **Design Paradigm**: Atmospheric Minimalism & High-Craft Dark UI blended with Kinetic Typography & Neo-Brutalist Swiss Grids (`1px solid` exposed structural hairlines, tabular numerals, explicit provenance badges).
- **Exemplars**: Linear (issue hierarchy & keyboard-centric command bar), Vercel (restrained dark surfaces & crisp status telemetry), Raycast (focused action panels), GitHub (commit SHA & file-path provenance).
- **Theme Polarity**: Intentional Dark Mode (`color-scheme: dark`).

---

## 2. Color & Atmospheric Tokens

| CSS Variable | Hex | Usage |
| :--- | :--- | :--- |
| `--color-canvas` | `#0A0D12` | Primary application background canvas |
| `--color-surface` | `#0F141C` | Cards, sidebar, sticky command bar, panels |
| `--color-elevated` | `#151C28` | Elevated buttons, active nav items, code badges |
| `--color-hover` | `#1C2536` | Interactive hover states |
| `--color-border` | `#1E293B` | Hairline structural dividers (`1px solid`) |
| `--color-border-strong` | `#334155` | Input borders, emphasized card outlines |
| `--color-fg` | `#F8FAFC` | Primary high-contrast text (AAA contrast on canvas) |
| `--color-fg-muted` | `#94A3B8` | Secondary descriptions and metadata (AA contrast) |
| `--color-fg-subtle` | `#64748B` | Subtle hints, disabled labels, decorative icons |
| `--color-accent` | `#22C55E` | Primary Emerald engineering action & verified state |
| `--color-accent-fg` | `#052E16` | High-contrast dark text on `#22C55E` primary buttons |

### Role Identity Accents ([`tokens.ts`](../frontend/src/design-system/tokens.ts))

Each of the four AI coworkers has a distinct semantic color token and Arabic/English job title:

| Role Key | Coworker Name | English Title | Arabic Title | Accent Hex |
| :--- | :--- | :--- | :--- | :--- |
| `client` | **Mohamed Mahmoud** | Product Stakeholder & Client Representative | ممثل العميل وصاحب المصلحة | `#F59E0B` (Amber) |
| `pm` | **Salma** | Engineering Project Manager | مديرة المشروع الهندسي | `#38BDF8` (Sky Blue) |
| `senior` | **Ali** | Principal / Senior Software Engineer | كبير مهندسي البرمجيات | `#22C55E` (Emerald) |
| `qa` | **Ziad** | Lead QA & Verification Engineer | مهندس ضمان الجودة والاختبار | `#F43F5E` (Rose) |

---

## 3. Typography & Scannable Hierarchy

- **UI & Prose (`--font-sans`)**: `'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif` — clean technical legibility across both English and Arabic script (RTL-safe line height `1.65–1.8`).
- **Code, Identifiers & Telemetry (`--font-mono`)**: `'JetBrains Mono', ui-monospace, SFMono-Regular, monospace` — used for commit SHAs, Evidence UUIDs, rubric weights, and code snippets.
- **Numeric Discipline**: `.tabular-nums` (`font-variant-numeric: tabular-nums`) is enforced on all scores, weights, timestamps, attempt counters, and timers.
- **Heading Balance**: `text-wrap: balance` on `h1, h2, h3, h4` prevents awkward single-word orphans.

---

## 4. Layout, Responsive Grid & Accessibility Guardrails

- **Desktop (`1920x1080`, `1440x900`)**: Persistent `256px` (`lg:w-64`) sidebar with primary workspace navigation and live AI coworker roster + `max-width: 1320px` main canvas with 2-column `.work-grid` (`minmax(0, 1.1fr) minmax(0, 1fr)`).
- **Tablet (`768x1024`)**: Collapsible overlay drawer sidebar (`mobileMenuOpen`), single-column `.work-grid` (`@media (max-width: 1100px)`), compact session selector (`sm:max-w-[180px]`).
- **Mobile (`390x844`)**: 2x2 coworker role tab grid (`@media (max-width: 600px)`), vertical 5-stage review pipeline with left border indicator, full-width touch targets (`min-height: 40px`, `touch-action: manipulation`).
- **Motion & Focus**: Visible `:focus-visible` ring (`2px solid #4ade80`, `outline-offset: 3px`), skip-to-content link (`#main-workspace-content`), and full `@media (prefers-reduced-motion: reduce)` support.

