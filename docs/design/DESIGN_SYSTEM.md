# Design system

Calm, modern, professional. One accent colour. Defined in `apps/web/src/index.css` (`@theme` tokens + CSS
variables for light/dark). A Storybook of the components is planned for Phase 3.

## Tokens
| Token | Light | Dark | Use |
|---|---|---|---|
| `--color-accent` | `#1f6fb2` | `#1f6fb2` | Primary actions, focus ring, selection, handles |
| `--color-accent-soft` | `#e6f0f9` | `#1c3247` | Backgrounds of icons, "In words" box |
| `--surface` / `--surface-2` / `--surface-3` | `#fff` / `#f6f7f9` / `#eceef2` | `#16191d` / `#1d2126` / `#262b31` | Panels / canvas / hover & table headers |
| `--border` | `#d9dde3` | `#343a42` | All borders |
| `--text` / `--text-muted` | `#1b1f24` / `#5b6470` | `#e8eaed` / `#a0a8b3` | Text (WCAG AA on surfaces) |
| `--color-ok` / `--color-warn` / `--color-err` | `#009e73` / `#b7791f` / `#c0392b` | same | Node states, notes, errors |

**Data colours:** Okabe–Ito (colour-blind safe): `#0072B2` blue (default), `#E69F00`, `#56B4E9`, `#009E73`,
`#F0E442`, `#D55E00`, `#CC79A7`, `#000000`.

**Spacing:** 8-pt grid (Tailwind spacing scale; 4 px half-steps only inside dense controls).
**Radius:** 6 px inputs, 8 px buttons, 12 px node cards, 16 px home cards.
**Type:** Inter (Latin) and Noto Kufi Arabic (Arabic), bundled offline; 14 px base, 12 px secondary.

## Components
| Component | Rules |
|---|---|
| Button (`.btn`, `.btn-primary`) | ≥ 32 px high; icon + text label (or `aria-label` + tooltip when icon-only); one primary per area |
| Node card | Icon, name, state dot (+ screen-reader text), one-line preview or error; selected = accent ring |
| Inspector | Header (icon, name, summary, remove) → help (folded) → settings (beginner) → advanced (folded) → results → suggested next |
| Error box | Title = what happened; "Why"; "How to fix it"; never a stack trace for user errors |
| Toast | Bottom corner, auto-dismiss 6 s, Undo for destructive actions |

## Do / don't
- ✅ Use logical properties (`ms-`, `pe-`, `start`, `end`) — the UI mirrors in Arabic.
- ✅ Keep the canvas data flow left-to-right in every language (like reading an equation); node text follows the UI language.
- ✅ Respect `prefers-reduced-motion` (animations disabled globally).
- ❌ No colour as the only signal (state dots have text alternatives).
- ❌ No modal dialogs before showing a first result.
- ❌ No truncated axes on bar charts; no rainbow palettes.
