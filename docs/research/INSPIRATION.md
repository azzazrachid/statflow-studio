# Inspiration — learning from well-known tools (ideas, never code)

**Method.** For each product we read its public documentation and common user feedback (forums, reviews,
teaching reports) and asked three questions: what do users love, what do they complain about, and what is
*our own* design for the idea. No code, icons, layouts or documentation text were copied (§2.1). The
"complaints" column summarises recurring themes, not measured statistics.

Status column: ✅ in v0.1 · 🔜 planned phase.

| Product | What users love | Common complaints | StatFlow design (our own) | Status |
|---|---|---|---|---|
| **Orange Data Mining** | Visual widgets, immediate previews, excellent for teaching | Large workflows get messy; limited classical inferential statistics and APA output | Canvas where each node shows a mini-preview of its result; live re-run on change; linked selection between charts later | ✅ canvas + previews · 🔜 linked views (P3) |
| **KNIME** | Explicit node lifecycle (configure → execute → reset), reusable components, reproducible | Steep learning curve, heavy UI, many configuration dialogs before a result | Node state badges (not run / running / up to date / needs attention / waiting); every node runs with defaults; components = grouped sub-workflows | ✅ states + defaults · 🔜 components (P3) |
| **jamovi / JASP** | Results update live, APA tables, spreadsheet feel, free | Workflow is implicit (hard to see what was done to data); limited data preparation; reproducibility via syntax only | Live results *plus* visible steps; APA tables and "Copy for Word"; every preparation step is a node | ✅ live results · 🔜 APA/Word (P1) |
| **SPSS** | Familiar menus for social-science users, trusted outputs | Cost, dated UI, outputs hard to reuse, point-and-click not reproducible without syntax | Optional "Classic menu" (Analyse → Compare means…) that *creates nodes*, so menu users still get a reproducible workflow | 🔜 P2 |
| **Excel** | Zero learning curve, direct manipulation | Silent errors, weak statistics, no audit trail | Data grid with Excel-like editing where edits become "Compute" nodes | 🔜 P1–P2 |
| **Tableau ("Show Me")** | Picks a reasonable chart from selected fields | Price; can suggest misleading charts | "Suggest chart" ranked by perceptual effectiveness (position > length > angle > area > colour) with honest-axis rules | 🔜 P3 |
| **Power BI** | Drag-and-drop dashboards, Q&A in natural language | Complex modelling layer; Q&A answers are opaque | Dashboard grid; the "Ask" box answers with an editable *workflow*, never an opaque number | 🔜 P2–P3 |
| **Google Sheets "Explore"** | Automatic insights | Insights are unexplained and untested | "Discoveries": 1–3 patterns, labelled exploratory, Benjamini–Hochberg corrected, each opening as a workflow | 🔜 P3 |
| **Jupyter / RStudio** | Code + narrative + results, full control | Requires programming; notebooks run out of order | Every node and workflow exportable to Python/R/Quarto; deterministic order enforced by the DAG | 🔜 P2 |
| **Notion** | Templates, `/` commands, calm interface | — (different domain) | Template gallery; `/` on the canvas to add a node | 🔜 P2–P3 |
| **VS Code / Linear / Raycast** | Command palette, keyboard speed, instant UI | — | `Ctrl+K` palette for every action; shortcuts for run/undo/save; < 100 ms UI feedback | ✅ shortcuts · 🔜 palette (P2) |
| **Figma** | Delightful onboarding on a real file, comments | — | Interactive tour on the sample dataset; comments on nodes later | 🔜 P3 |
| **Canva** | Beautiful results from templates in minutes | Template look can be generic | Report and story themes (Academic APA, Corporate, Minimal) that are professional by default | 🔜 P2–P3 |
| **Duolingo** | Bite-sized lessons, visible progress | Streak pressure, guilt notifications | "StatFlow Academy": 5-minute missions on real data, mastery badges earned by *doing*; streaks optional, off by default, no loss messages (§6.3) | 🔜 P3 |
| **Grammarly / GitHub Copilot** | Inline, contextual, dismissible suggestions | Over-eager suggestions interrupt | "Suggested next" (max 3) and suggestion chips on nodes, shown only when the user is idle | ✅ suggested next · 🔜 chips (P2) |
| **Datawrapper / Flourish** | Clean, honest, publication-ready charts | Online-only, limited statistics | Default chart theme: Okabe–Ito palette, zero-based bar axes, clear titles, export as SVG/PNG | ✅ histogram theme |

## What makes StatFlow different (the combination)
1. Every result — including those proposed by the AI — is a **visible, editable workflow**.
2. Numbers come only from **deterministic, reference-tested nodes**; explanations are templates filled with
   computed values.
3. **Reproducibility by content hash**, independent of file location.
4. **Arabic and French first-class** (RTL interface, encodings, glossary), offline by default.
