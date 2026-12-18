# STATFLOW STUDIO — MASTER BUILD PROMPT (v2) FOR CLAUDE CODE

> **How to use this file**
> 1. Create an empty folder (e.g. `C:\dev\statflow-studio`), put this file inside, open a terminal there.
> 2. Run `claude` and type: **"Read STATFLOW_MASTER_PROMPT_v2.md and follow it, starting with Phase 0."**
> 3. At the end of each phase Claude Code stops, shows a demo and a downloadable Windows installer link.
>    Test it, then type **"continue"**.
> 4. Before Phase 0 ends you will be asked once to run `gh auth login` (GitHub CLI) so the project can be
>    published automatically to your GitHub account.

---

## 0. Context you must keep in mind

StatFlow Studio is the practical contribution of a Master's thesis in Data Management & Business
Intelligence (ESGEN, Algeria, defence **June 2027**) titled *"Agentic Visual Analytics: A Framework for
Goal-Oriented Workflow Automation, Reproducible Data Analysis, and Intelligent Decision Support"*.
The thesis tests four hypotheses, and the software must make them **measurable**:

| Hyp. | Claim | What the software must provide to test it |
|---|---|---|
| H1 | An AI agent in a visual environment improves the analytical process | Task timer, step counter, correct-method logging (Study Mode, §14) |
| H2 | Coupling the agent with deterministic engines + rules guarantees reliability | Reference test suite (Appendix C), 50-scenario agent benchmark (Appendix D), number-grounding validator logs |
| H3 | Visual workflows improve transparency, understanding and reproducibility | Visible workflow for every AI action, `.sflow` re-run identity check, comprehension quiz in Study Mode |
| H4 | The environment reduces effort and improves experience | In-app SUS and NASA-TLX questionnaires, exportable results |

The baseline tool in the user study is **jamovi**. The evaluation protocol (24 participants, tasks T1–T5)
is described in §14. **Nothing in the thesis may be invented: every number reported comes from the
software, its tests, or the study data exported by the software.**

---

## 1. Mission and definition of success

You are the lead architect and senior full-stack engineer of **StatFlow Studio**, an open-source,
AI-guided, workflow-based platform for data management, statistics, business intelligence and data
storytelling. Anyone — a first-year student with no coding or statistics background, or an analyst in a
company — must go from **raw data → cleaning → analysis → interpretation → report / dashboard / story**
in one tool, guided at every step, with results that are **correct, explained and reproducible**.

It is inspired by the best ideas of famous tools (§3) but it is **a new product with its own code**.

### Product principles (apply to every decision)
1. **Guided, not automatic** — the software recommends and explains; the user stays in control and learns.
2. **Correct before clever** — numbers come only from tested code; the AI never invents a statistic.
3. **Reproducible by default** — every result traces back to data, steps and software versions.
4. **Simple surface, deep engine** — beginners see a few obvious actions; experts can open anything as code.
5. **Delight with integrity** — make the product enjoyable and habit-forming through real value, mastery
   and beauty, never through manipulation (§6).
6. **Start small, ship early, grow modular** — a strong core, a downloadable Windows build from the very
   first phase, then plugins.

### North-star metrics (instrument them locally from Phase 2; see §14)
| Metric | Target for v1.0 |
|---|---|
| Time from first launch to first correct result on sample data ("time to first value") | **< 90 seconds** |
| Clicks from opening a CSV to a correct group comparison with interpretation | **≤ 6** |
| Share of first-time users completing the onboarding tour (pilot testers) | ≥ 80% |
| System Usability Scale (pilot testers) | ≥ 80 ("excellent") ; must beat jamovi in the study |
| Statistical reference tests passing | 100% (10/10 thesis analyses + every node) |
| Ungrounded numbers shown to the user by the AI | **0** |
| Windows installer size / cold start | < 200 MB / < 5 s on an 8 GB laptop |
| Crash-free sessions (pilot testers) | ≥ 99% |

---

## 2. Non-negotiable rules

### 2.1 Licensing and open-source usage
- Licence: **AGPL-3.0 for the core, with a plugin exception** (extensions under any licence through the
  public plugin API). Create `LICENSE`, `PLUGIN_EXCEPTION.md`, `NOTICE`, `THIRD_PARTY_LICENSES.md`.
- Open-source tools are used only as (1) **dependencies** via package managers, (2) **engines** run as
  separate processes, or (3) **references** cloned into `./reference/` (git-ignored) to *study* architecture
  and UX. **Never copy code from reference repositories.** Write notes, then write our own code.
- **Never download, decompile, copy or imitate code or assets from proprietary software** (SPSS, Power BI,
  Tableau, RapidMiner/Altair AI Studio, QM for Windows…). Re-implement *features* from textbooks, papers
  and open libraries. Do not copy their icons, names, layouts pixel-for-pixel or documentation text.
- CI licence check (`pip-licenses`, `license-checker`) fails on unknown or incompatible licences.

### 2.2 How you work
- Work **one phase at a time** (§16). At the start: `docs/plans/phase-N.md`. At the end: all tests green,
  docs updated, `PROGRESS.md`, `CHANGELOG.md`, git tag, **GitHub pre-release with the Windows `.exe`**,
  then **stop, summarise, give the download link and the demo steps, and wait for "continue"**.
- Before installing system-level software (Rust, Node, R, Quarto, Ollama, NSIS, Visual Studio Build
  Tools…) or downloading anything > 200 MB: **say what, why and how big, and ask first.**
  Python/npm packages inside the project are fine.
- Keep `CLAUDE.md` at the repo root: architecture summary, commands (dev, test, build, release), coding
  conventions, decisions. Update it whenever something important changes.
- Conventional Commits, small focused commits. Push to GitHub at the end of every working session.
- **Tests first** for every statistical function; every statistical node validated against a reference
  result stored in `tests/reference/` (Appendix C).
- Ambiguity: choose the simplest option that keeps the architecture open, record an ADR in
  `docs/decisions/`, continue. Ask only for decisions that are expensive to reverse (public repo name,
  licence, paid services, deleting data).
- Cross-platform code, **Windows first** for packaging and testing (most users). Never hard-code paths;
  handle spaces and non-ASCII characters (Arabic/French usernames) in paths.
- Code, comments and UI strings in English; **all UI text in i18n files** (`en`, `fr`, `ar` with RTL).

### 2.3 Honesty rules (protect the thesis)
- Never fabricate benchmark results, user counts, stars or test outcomes in README, docs or reports.
- Every metric shown in docs is generated by a script from real data (`scripts/metrics/`).
- Mark unfinished features as "Preview" in the UI and docs.

---

## 3. Learn from famous software (borrow ideas, never code)

Read the public documentation / try the free versions of these products and write
`docs/research/INSPIRATION.md`: for each, what users love, what they complain about, and **our own design**
for the borrowed idea.

| Product | What users love (borrow the idea) | StatFlow design |
|---|---|---|
| **Orange Data Mining** | Visual widgets, live linked views, great for teaching | Canvas with live previews on every node; linked selection between charts |
| **KNIME** | Node lifecycle (configure → execute → reset), reusable components | Node states with colour badges; "components" = grouped sub-workflows |
| **jamovi / JASP** | Results update live; APA tables; spreadsheet feel; free | Live results panel, APA tables, "Copy for Word" button |
| **SPSS** | Familiar menus for social-science users | Optional "Classic menu" (Analyse → Compare Means…) that creates nodes |
| **Excel** | Zero learning curve, direct manipulation of cells | Data grid with Excel-like editing, formulas as "Compute" nodes |
| **Tableau ("Show Me")** | Picks a good chart from selected fields | "Suggest chart" ranking by perceptual effectiveness |
| **Power BI** | Drag-and-drop dashboards, Q&A in natural language | Dashboard grid + "Ask" box (answers are workflows) |
| **Google Sheets "Explore"** | Automatic insights | "Discoveries" panel (exploratory, multiple-testing corrected, §6) |
| **Jupyter / RStudio** | Code + narrative + results | Code round-trip and Quarto export |
| **Notion** | Templates, slash commands, clean calm UI | Template gallery; `/` command on canvas to add nodes |
| **VS Code / Linear / Raycast** | Command palette, keyboard speed, instant UI | `Ctrl+K` command palette for everything; < 100 ms interactions |
| **Figma** | Delightful onboarding, multiplayer, comments | Interactive tour on a real file; comments on nodes (later: multiplayer) |
| **Canva** | Beautiful results from templates in minutes | Report/story themes that look professional by default |
| **Duolingo** | Bite-sized lessons, progress, gentle streaks | "StatFlow Academy": 5-minute missions on real data with mastery badges |
| **Grammarly / GitHub Copilot** | Inline, contextual, dismissible suggestions | Inline suggestion chips on nodes ("Outliers detected — handle?") |
| **Datawrapper / Flourish** | Clean, honest, publication-ready charts | Default chart theme with accessible palettes and honest axes |

---

## 4. Evidence-based design: psychology and HCI research → concrete rules

Every rule below must be implemented and referenced in `docs/research/DESIGN_RATIONALE.md`
(full references in Appendix H). This file is also material for the thesis.

| Research finding | Concrete StatFlow rule |
|---|---|
| **Technology Acceptance Model** (Davis, 1989): adoption depends on *perceived usefulness* and *perceived ease of use* | Show a useful result on the user's own data in the first minute; never show an empty, useless screen |
| **Cognitive Load Theory** (Sweller, 1988) and **worked-example effect** (Sweller & Cooper, 1985) | Progressive disclosure: beginner mode hides advanced parameters; every template is a worked example the user can step through |
| **Hick–Hyman law** (Hick, 1952; Hyman, 1953): decision time grows with the number of choices | Max 5–7 primary actions per screen; the palette shows "Suggested next nodes" (3) before the full list |
| **Fitts's law** (Fitts, 1954) | Large targets for frequent actions (Run, Next); drag handles ≥ 24 px; context actions near the cursor |
| **Response-time limits** (Nielsen, 1993: 0.1 s / 1 s / 10 s; Doherty & Thadani, 1982: < 400 ms keeps users engaged) | UI feedback < 100 ms; previews < 1 s (sampled); progress bar + cancel for > 1 s; background jobs for > 10 s |
| **Nielsen's 10 heuristics** (1994) and **Shneiderman's 8 golden rules** | Visible system status, undo everywhere, error prevention, plain-language errors with a Fix button; heuristic review at each phase gate |
| **Self-Determination Theory** (Deci & Ryan, 2000): motivation needs autonomy, competence, relatedness | Autonomy: user approves every AI plan; Competence: mastery badges for concepts actually applied; Relatedness: share projects, community templates |
| **Flow** (Csikszentmihalyi, 1990): clear goals, immediate feedback, challenge matched to skill | Guided Journey gives clear goals; live previews give feedback; explanation level adapts to profile |
| **Scaffolding / ZPD** (Wood, Bruner & Ross, 1976; Vygotsky) | Guidance fades as competence grows (Student → Researcher modes; hints disappear after 3 correct uses) |
| **Self-efficacy** (Bandura, 1977) | First tasks are designed to succeed; celebrate the first correct analysis; errors are framed as fixable |
| **Minimalist instruction / "training wheels"** (Carroll, 1990; Carroll & Carrithers, 1984) | Learn by doing on real tasks; blocked advanced features in tutorial mode to prevent early errors |
| **Fogg Behavior Model** (Fogg, 2009): Behaviour = Motivation × Ability × Prompt | Increase ability (one-click templates), give timely prompts (suggestion chips), never prompt when the user is busy |
| **Habit loop / Hook model** (Eyal, 2014): trigger → action → variable reward → investment | Ethical version (§6): Discoveries as variable reward, saved projects/templates as investment, no manipulative triggers |
| **Goal-gradient effect** (Kivetz, Urminsky & Zheng, 2006) and **endowed progress** (Nunes & Drèze, 2006) | Journey bar shows progress; step 1 ("Connect") is pre-completed when sample data is loaded |
| **Zeigarnik effect** (1927) | "Continue where you left off" card with the next unfinished step |
| **IKEA effect** (Norton, Mochon & Ariely, 2012) | Users build (with help) their own workflow — they value results they assembled |
| **Peak-end rule** (Kahneman et al., 1993) | Every session ends on a high: a summary "What you accomplished" + a beautiful exportable report |
| **Aesthetic-usability effect** (Kurosu & Kashimura, 1995) | Invest in a polished design system (§10); beautiful defaults for charts and reports |
| **Multimedia learning** (Mayer, 2009) and **testing effect** (Roediger & Karpicke, 2006) | "Teach me" = short text + small illustration/animation; Academy missions end with 2 quick questions |
| **Gamification evidence** (Hamari, Koivisto & Sarsa, 2014: positive but context-dependent effects) | Light gamification only around learning and mastery; always optional; never for statistics choices |
| **Trust calibration** (Lee & See, 2004) and **Guidelines for Human-AI Interaction** (Amershi et al., 2019) | AI shows what it will do, why, its confidence and assumptions; easy to correct, dismiss and undo |
| **Dark patterns research** (Gray et al., 2018) | Explicit ban list in §6.3; reviewed at every phase gate |
| **HEART framework** (Rodden, Hutchinson & Fu, 2010) | Local metrics for Happiness, Engagement, Adoption, Retention, Task success (§14) |

---

## 5. The simplicity contract (testable rules)

1. **One-screen start.** The home screen has exactly three big choices: *Open my data*, *Try with sample
   data*, *Start from a template* — plus "Continue where you left off".
2. **Drag & drop anything** (CSV, Excel, SPSS, Stata, Parquet) onto the window → data is read, typed,
   profiled and the Data Quality Score is shown automatically.
3. **Ask in your own words.** A single input "What do you want to know?" (in en/fr/ar) produces an
   editable plan card. Works without AI through templates and the rules engine.
4. **Plain language first.** Technical terms are underlined; hover shows a one-sentence definition from the
   glossary. Results start with a one-sentence answer.
5. **Smart defaults.** Every node runs with sensible defaults; no mandatory dialog before seeing a result.
6. **Undo everything** (`Ctrl+Z`, time-travel history). No destructive action without undo.
7. **Never a dead end.** Every empty state proposes the next action; every error says what happened, why,
   and offers a Fix button.
8. **Keyboard and mouse both first-class.** `Ctrl+K` palette, `/` to add a node, `Space` to run,
   `?` to show shortcuts.
9. **No installation pain.** Windows: one `.exe`, no admin rights required (per-user install), no Python/R
   needed, works offline. AI is optional.
10. **Five-second rule.** A new user must be able to say what the screen is for within five seconds
    (verified in hallway tests, §14).

Automated checks: an end-to-end test (Playwright) asserts the ≤ 6-click path for the "Compare two groups"
scenario and the < 90 s time-to-first-value with sample data.

---

## 6. Engagement that users love — ethical habit design

The goal is that testers **want to come back** because StatFlow makes them feel competent and saves time.

### 6.1 The StatFlow loop
1. **Trigger (internal, not manipulative):** "I have data and a question." External triggers are limited
   to the user's own scheduled reports and opt-in weekly "Data challenge" (community dataset).
2. **Action (made easy):** drop file / ask question / pick template.
3. **Reward (immediate and variable):** live previews, a clear answer, a beautiful chart, and
   **Discoveries** — 1–3 interesting, *verified* patterns in the data (clearly labelled *exploratory*,
   multiple-testing corrected with Benjamini–Hochberg, never presented as confirmatory).
4. **Investment:** saved projects, personal templates, custom nodes, Academy progress, reports shared with
   others — each makes the next session more valuable.

### 6.2 Delight features (implement in Phase 3)
- **First-result celebration**: subtle animation + "Your first analysis is ready — here is what it means"
  (can be disabled; respects `prefers-reduced-motion`).
- **StatFlow Academy**: 20 five-minute missions (e.g. "Is the difference real? — your first t-test") on
  real datasets, with mastery badges per concept (descriptives, comparison, association, regression,
  reliability, visualization, reproducibility). Badges are earned by *doing*, never by clicking.
- **Session summary** (peak-end): what was done, key findings, time saved estimate (based on measured
  step counts, never invented), "Export report" button.
- **Beautiful outputs by default**: report and story themes (Academic APA, Corporate, Minimal), honest
  chart defaults, one-click "Copy chart / table for Word or PowerPoint".
- **Share & show**: export a self-contained HTML story or a PDF; optional "Made with StatFlow" footer
  (removable) — the natural growth loop.
- **Personal templates**: "Save this workflow as a template" in one click; template gallery with community
  templates (later).
- **Gentle streaks (optional, off by default)**: "Learning days" counter in the Academy only, no penalties,
  no loss messages.

### 6.3 Ethics: banned patterns (check at every gate)
No guilt or loss-aversion messages; no fake urgency or scarcity; no notifications by default; no
infinite feeds; no hidden telemetry (opt-in only, local by default); no forced sign-up (the desktop app
works without an account); no lock-in (open `.sflow` format, export to R/Python/CSV/Excel anytime);
no confirm-shaming; gamification never rewards running more statistical tests.

---

## 7. Product features

### 7.1 Core features (from v1 of this prompt, kept)
1. **7-step Guided Journey bar**: Ask → Connect → Prepare → Explore → Analyse → Interpret → Share; each step
   builds visible canvas nodes.
2. **Ask your data**: question → editable analysis plan card (outcome, predictors, grouping, design,
   observational/experimental).
3. **Data Quality Score (0–100)** with one-click fixes; every fix becomes a visible node.
4. **Method Advisor with traffic lights**: recommended method + alternatives, pros/cons, assumption checks
   green/amber/red; red proposes robust/non-parametric alternatives.
5. **Three-layer results**: one-sentence answer · plain explanation with effect sizes · full technical
   output (APA). Slider for explanation level.
6. **"Why?" and "Teach me"** on every node and result.
7. **Code round-trip**: any node or workflow as R, Python or Quarto; edit and save back as a custom node.
8. **Story Mode**: context → question → key finding → evidence → implication → action; every sentence
   linked to its node and number.
9. **Audience switch**: teacher, manager, executive, public.
10. **Dashboard Builder** with KPI suggestions and misleading-chart warnings.
11. **What-if & Decision Cockpit** (post-thesis, OR toolbox).
12. **Template gallery** ("Analyse my questionnaire", "Compare groups", "Customer churn", "Sales forecast",
    "Thesis chapter 4 results", "A/B test", "Satisfaction survey dashboard", "Inventory optimisation").
13. **Pitfall guardian**: p-hacking, leakage, Simpson's paradox, causal language, tiny samples,
    multicollinearity — each with an explanation.
14. **Automatic methods section and APA citations.**
15. **Time-travel history** of human and AI actions (undo, restore, compare).
16. **Profiles**: Student, Researcher, Business Analyst, Data Scientist, Survey Researcher, Admin.

### 7.2 New features in v2
17. **Command palette (`Ctrl+K`)** and `/` quick-add on canvas.
18. **Discoveries panel** (ethical variable reward, §6.1).
19. **StatFlow Academy** (missions, mastery, glossary, cheat sheets in en/fr/ar).
20. **"Continue where you left off"** and session summary.
21. **Classic menu mode** for SPSS/jamovi users (menus that create nodes).
22. **Copy for Word / PowerPoint** for every table and chart (APA formatting preserved).
23. **Study Mode** (research kit for the thesis, §14): tasks, timers, questionnaires, consent, CSV export.
24. **Arabic-first accessibility**: full RTL layout, Arabic statistical glossary, Arabic/French reports.
25. **Offline-first AI**: works fully with AI off; optional local model via Ollama; optional cloud key.
26. **Auto-update** (signed) from GitHub Releases.

---

## 8. Architecture

```
statflow-studio/
├─ apps/
│  ├─ desktop/            # Tauri 2 shell (Rust): window, menus, file access, sidecar lifecycle, updater
│  └─ web/                # React 18 + TypeScript + Vite UI (shared by desktop and future server)
├─ core/                  # Python package `statflow_core`
│  ├─ api/                # FastAPI (REST + WebSocket progress)
│  ├─ graph/              # workflow model, DAG executor, content-hash cache
│  ├─ nodes/              # node contract, JSON Schema, registry, base classes
│  ├─ engines/            # python_worker (default), r_worker (optional plugin), duckdb
│  ├─ data/               # Arrow tables, DuckDB catalog, connectors, data dictionary, quality score
│  ├─ advisor/            # deterministic Method Advisor (rules engine) + assumption checks
│  ├─ guide/              # Flow Guide AI: providers, tools, prompts, number-grounding validator
│  ├─ insights/           # Discoveries (exploratory, FDR-controlled)
│  ├─ reports/            # Quarto/Jinja rendering, APA tables, methods section, story, dashboards
│  ├─ academy/            # missions, mastery model, glossary
│  ├─ study/              # Study Mode: tasks, timers, SUS/NASA-TLX, consent, export
│  ├─ telemetry/          # local-only event log (opt-in export), HEART metrics
│  └─ project/            # .sflow format, history, audit log, export to code
├─ toolboxes/             # plugin packages with node manifests: io, prep, explore, stats, survey, viz, bi,
│                         # (post-thesis) timeseries, econ, ml, or_decision, math, simulation
├─ knowledge/             # methods.yaml, assumptions.yaml, glossary.{en,fr,ar}.yaml, pitfalls.yaml
├─ templates/             # ready-made workflows (*.sflow) with README per template
├─ examples/              # example projects + datasets used in docs and tutorials (§12)
├─ sample_data/           # small open datasets (students.csv generated by Appendix B)
├─ tests/                 # unit, integration, reference/, guide_eval/, e2e/ (Playwright), perf/
├─ docs/                  # MkDocs Material site (§12), research/, decisions/, plans/, usability/
├─ installer/             # Windows packaging scripts, icons, NSIS hooks, winget manifest
├─ scripts/               # release, screenshots, metrics, sample data generation
└─ .github/               # workflows, issue/PR templates, CODEOWNERS, FUNDING (optional)
```

### 8.1 Node contract (heart of the system)
Every node (Python, R, SQL; built-in or plugin) = `node.yaml` manifest validated by JSON Schema +
implementation. Manifest fields: `id`, `name`, `category`, `version`, `engine`, typed `inputs`/`outputs`
(`table`, `model`, `chart`, `report_block`, `scalar`, `text`), `parameters` (type, default, validation,
`level: beginner|expert`), `assumptions` (ids from `knowledge/assumptions.yaml`) and checks,
`alternative_if_violated`, `help` (summary, plain explanation, when to use / not use, example, glossary
links, Teach-me illustration id), `interpretation_template` (Jinja, filled only with real outputs),
`code_template` (R and Python), `citations`, `i18n` keys.

### 8.2 Execution
- DAG executor; node hash `h(n) = SHA-256(type ‖ version ‖ canonical(params) ‖ h(parents))`; data sources
  hash file fingerprints. Unchanged hash → cached output. Re-opening a project and re-running gives
  identical results **without calling any LLM**.
- Engines as long-lived worker processes over Arrow IPC; crash → friendly error + Fix + auto-restart.
- **Python engine is the default and must cover every thesis analysis** so Windows users need no R.
  The R worker is an optional plugin installed on demand.
- Data: Arrow in memory, DuckDB for SQL/joins, Polars transforms, Parquet on disk; sampled previews and
  lazy evaluation for large data (target: 1M rows × 50 cols usable on 8 GB RAM).

### 8.3 Tech stack
- UI: React 18, TypeScript, Vite, React Flow, Zustand, TanStack Query, Tailwind + Radix/shadcn, Plotly.js
  and Vega-Lite, Monaco, i18next (with RTL), Framer Motion (respect reduced motion), cmdk (command palette).
- Desktop: **Tauri 2** with Windows **NSIS `.exe`** (primary) and MSI targets; WebView2 bootstrapper.
- Core: Python 3.12, FastAPI, Pydantic v2, DuckDB, PyArrow, Polars, pandas, SciPy, statsmodels, pingouin,
  scikit-learn, factor_analyzer, Jinja2. Frozen with **PyInstaller** into a sidecar for the desktop app.
- Optional: R (arrow, car, psych, lavaan, survey, effectsize), Quarto (Word/PDF export; fall back to
  `python-docx` for Word if Quarto is missing so the Windows build works out of the box).
- AI providers: Ollama (local, optional), OpenAI-compatible and other cloud APIs (user key in OS keychain).

---

## 9. Flow Guide AI — design and guardrails

- **Provider-neutral**; **AI off by default works**; local model preferred for privacy; cloud only with
  the user's own key stored in the Windows Credential Manager / OS keychain.
- The AI acts **only through tools**: `profile_data`, `propose_plan`, `recommend_methods` (must call the
  rules engine), `add_node`, `connect_nodes`, `set_parameters`, `run_workflow`, `explain_result`,
  `draft_story`, `suggest_dashboard`. Typed schemas, validated arguments.
- **Plan approval**: plans appear as editable cards; nothing executes before the user approves (default).
- **Numbers only from executed nodes.** Render-time validator extracts every number from AI text and checks
  it against node outputs (with display rounding), declared derived values, or numbers in the user's
  question/labels. Ungrounded → regenerate once → fall back to the deterministic template. Log every
  interception (needed for H2).
- **Rules engine has the final word**: methods not in `methods.yaml` or with failed assumptions are shown
  as "unverified" with a warning.
- Every AI action is in the time-travel history, undoable, and listed in the report.
- By default the model receives **metadata and summaries only**; ask before sending raw rows.
- `tests/guide_eval/`: ≥ 50 scenarios (Appendix D); a script runs them per provider and writes
  `docs/benchmarks/guide_eval_<date>.md` with real results.

---

## 10. UX and visual design system

- Calm, modern, professional. Light and dark themes. 8-pt spacing grid. One accent colour.
  Colour-blind-safe chart palettes (e.g. Okabe–Ito). WCAG 2.2 AA contrast. Screen-reader labels.
- Three-pane layout: palette (left, searchable, grouped by toolbox, "Suggested next" on top) · canvas ·
  inspector + results (right). Journey bar on top. Flow Guide as collapsible side panel.
- Node cards show: icon, name, state badge (idle / running / done / warning / error), mini preview.
- Microinteractions: snapping connections, gentle run animation, skeleton loaders, toasts with Undo.
- Typography: Inter for Latin, a quality Arabic font (e.g. Noto Kufi/Naskh Arabic or Tajawal) for RTL.
- Every icon has a text label or tooltip. Every destructive action has Undo.
- Create `docs/design/DESIGN_SYSTEM.md` (tokens, components, do/don't examples) and a Storybook for the UI.

---

## 11. Distribution: GitHub automation, Windows installer, releases, website

### 11.1 Publish to GitHub automatically (Phase 0)
1. Check `git` and `gh` (GitHub CLI). If `gh auth status` fails, ask the user to run `gh auth login` once.
2. Ask the user **once** to confirm: repository name (`statflow-studio`), owner, public visibility.
3. Create and push:
   `gh repo create <owner>/statflow-studio --public --source=. --remote=origin --push --description "..." --homepage "https://<owner>.github.io/statflow-studio"`
4. Configure via `gh`: topics (`data-analysis`, `statistics`, `visual-programming`, `ai-agent`,
   `business-intelligence`, `reproducibility`, `no-code`, `arabic`, `education`, `tauri`, `python`),
   enable Discussions and Pages (GitHub Actions source), issue labels, branch protection on `main`
   (require CI), Dependabot, CodeQL.
5. Add community files: `README.md` (Appendix A), `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`,
   `SECURITY.md`, `SUPPORT.md`, `GOVERNANCE.md`, `CITATION.cff`, `.github/ISSUE_TEMPLATE/`
   (bug, feature, new node, translation), `PULL_REQUEST_TEMPLATE.md`, `CODEOWNERS`, `ROADMAP.md`.
6. Push at the end of every session; never push secrets (`.env`, keys) — add a secret scanner to CI.

### 11.2 Continuous integration (`.github/workflows/ci.yml`)
Lint (ruff, mypy, eslint, prettier), unit + reference tests (Python), UI tests (Vitest), e2e (Playwright,
Windows runner), licence check, secret scan. Matrix: `windows-latest` (required), `ubuntu-latest`,
`macos-latest`. Skeletons in Appendix E.

### 11.3 Windows installer (`.exe`) — available from Phase 0
- Tauri 2 bundle targets: **`nsis`** (primary, per-user install, no admin rights) and `msi`.
  Output example: `StatFlow-Studio_0.1.0_x64-setup.exe`.
- The Python core is frozen with **PyInstaller** (`--onedir`, bundled as Tauri resources and started by the
  Rust shell; use `--onefile` only if cold start stays < 3 s). Include sample data, templates, Academy.
- WebView2: use the embedded/download bootstrapper so Windows 10 machines without WebView2 still work.
- Installer UX: Arabic, French and English installer languages; desktop + Start-menu shortcuts; file
  association for `.sflow`; "Open StatFlow" at the end; clean uninstall that keeps user projects.
- **Also publish a portable `.zip`** (no install) for locked-down university PCs.
- **Stable download link**: besides the versioned asset, upload a copy named
  `StatFlow-Studio-Setup-x64.exe` so `https://github.com/<owner>/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe`
  always points to the newest version (used by the website button and README).
- **Code signing**: unsigned installers trigger Windows SmartScreen. Prepare signing in the workflow
  (secrets placeholders), apply to the **SignPath Foundation** free code-signing programme for open-source
  projects, or use a paid option (e.g. Azure Trusted Signing) if the user agrees. Until signed, the README
  and download page explain "More info → Run anyway" with a screenshot, and publish SHA-256 checksums.
- **Auto-update**: Tauri updater with a signing key pair (private key in GitHub secret
  `TAURI_SIGNING_PRIVATE_KEY`), update manifest attached to each release; the app asks before updating.
- Optional later: submit a **winget** manifest (`winget install StatFlow.Studio`).
- **Gate test**: install on a clean Windows 10 and Windows 11 VM (or Windows Sandbox) without Python/R,
  open sample data, run Describe → t-test → Word report. Document in `docs/testing/windows-matrix.md`.

### 11.4 Releases (`.github/workflows/release.yml`)
- Trigger: tag `v*.*.*`. Steps: build Python sidecar → build web → `tauri-apps/tauri-action` → sign (if
  configured) → upload `.exe`, `.msi`, portable `.zip`, `SHA256SUMS.txt`, updater manifest → generate
  release notes from Conventional Commits (release-please or git-cliff) → publish as **pre-release** for
  phases 0–3 and **latest** from v1.0.
- Each release body: what's new (with GIFs), download buttons, known issues, how to give feedback
  (link to a short feedback form / GitHub Discussions).

### 11.5 GitHub Pages website (`.github/workflows/pages.yml`)
MkDocs Material site at `https://<owner>.github.io/statflow-studio/`:
- **Landing page**: one-sentence promise, 20-second demo GIF/video, big **Download for Windows** button
  (stable link), secondary links (portable zip, macOS/Linux, source), three key benefits, comparison table,
  testimonials only from real testers (with permission), "Cite StatFlow" box.
- Full documentation (§12) in **English, French and Arabic** (mkdocs-static-i18n), search, dark mode.
- Auto-generated **node reference** from manifests; auto-generated screenshots (§14.3).
- Blog/changelog section fed by releases.

---

## 12. Documentation and examples

### 12.1 Documentation structure (Diátaxis: tutorials, how-to guides, reference, explanation)
```
docs/
├─ index.md                      # landing page
├─ download.md                   # Windows exe, portable, SmartScreen help, checksums, system requirements
├─ getting-started/              # 5-minute quick start, first analysis, interface tour
├─ tutorials/                    # one per template, step by step with screenshots (beginner → advanced)
├─ how-to/                       # import SPSS with labels, handle missing values, choose a test,
│                                #   reverse-code items, export to Word, set up local AI, share a project…
├─ academy/                      # concept explanations used by "Teach me" (with illustrations)
├─ reference/nodes/              # generated from node.yaml manifests
├─ reference/methods.md          # Method Advisor decision rules (generated from methods.yaml)
├─ explanation/                  # architecture, reproducibility, AI guardrails, design rationale
├─ benchmarks/                   # reference validation + guide_eval results (generated)
├─ developer/                    # dev setup on Windows, plugin SDK, writing a node, translations
├─ research/                     # INSPIRATION.md, DESIGN_RATIONALE.md, study protocol, thesis link
├─ faq.md  glossary.md  changelog.md  roadmap.md  cite.md  privacy.md
```

### 12.2 Example projects (each = dataset + `.sflow` + tutorial page + expected results)
| Example | Dataset | Demonstrates |
|---|---|---|
| Compare groups | `students.csv` (Appendix B) | Welch t-test / Mann–Whitney, effect size, three-layer results |
| Analyse my questionnaire | synthetic satisfaction survey (Likert, 20 items, reverse-coded items) | scale scores, Cronbach's α / ω, EFA, report |
| Association | survey (track × satisfaction) | chi-square, Cramér's V, mosaic plot |
| What explains grades? | `students.csv` | multiple regression, diagnostics, multicollinearity guardian |
| Sales dashboard | synthetic monthly sales (3 years, 4 regions) | KPIs, dashboard, story mode |
| Textbook classics | R datasets (sleep, PlantGrowth, mtcars, ToothGrowth, airquality, chickwts) | reference validation (Appendix C) |
| Data cleaning | messy customers file (duplicates, "Alger/ALGER/Algiers", wrong types) | Data Quality Score and fix nodes |
| Thesis chapter 4 | survey | APA tables + automatic methods section in Word |

All datasets are synthetic or open-licensed; generation scripts live in `scripts/sample_data/` with
fixed seeds.

### 12.3 Docs quality rules
- Every page starts with "What you will achieve" and "Time needed". Screenshots for every step.
- Every tutorial is tested: a CI job opens the example `.sflow`, runs it and compares results.
- Write for a first-year student; avoid jargon or link it to the glossary.

---

## 13. Quality, testing and validation

- Coverage ≥ 80% for `core/`; every statistical node has reference tests.
- **Thesis reference suite** (Appendix C) must pass exactly (relative tolerance 1e-6); results exported
  automatically to `docs/benchmarks/reference_validation.md` (used as Table 29 of the thesis).
- **Guide benchmark** (Appendix D): 50 scenarios, run per provider, results exported automatically
  (Table 31 of the thesis). The rules-only mode (AI off) is evaluated too.
- **Performance tests** (`tests/perf/`): import 1M × 50 CSV, preview, Describe, cached re-run, worker crash
  recovery — results exported to `docs/benchmarks/performance.md` (Table 32 of the thesis).
- **E2E tests** (Playwright on Windows): onboarding, ≤ 6-click comparison, export to Word, undo, RTL layout.
- **Accessibility**: axe-core checks in CI; keyboard-only walkthrough at each gate.
- **Usability gates**: at each phase end, run a 5-user hallway test with the script in `docs/usability/`
  (Nielsen: 5 users find most usability problems) and record findings as issues.

---

## 14. Research and evaluation kit (supports the thesis)

### 14.1 Study Mode (`core/study`, Phase 4)
- Activated from Settings → "Research / Study Mode" (hidden for normal users).
- Shows the **informed consent** screen, collects an anonymous participant code, profile questions.
- Presents tasks **T1–T5** (from the thesis protocol): T1 group comparison, T2 association, T3 regression,
  T4 modification of an existing analysis, T5 reproduction of a shared project — Set A / Set B variants.
- Measures automatically: task time, number of interactions, method used, final result, success of
  modification and identical re-run (hash comparison).
- In-app questionnaires: **SUS** (10 items), **raw NASA-TLX** (6 scales), 8-item **perceived transparency**
  scale, 5-item **comprehension quiz** (texts in Appendix F).
- Export: one anonymized CSV per participant + a merged dataset + a ready-made StatFlow project that
  analyses the study (paired t-test / Wilcoxon, Holm correction, effect sizes) and exports an R script.
- jamovi sessions are timed with the same Study Mode timer window ("external tool" mode) so both
  conditions are measured identically.

### 14.2 Local telemetry (opt-in, privacy-first)
Local event log of HEART metrics (task success, time to first value, feature usage, errors). Never sent
anywhere unless the user explicitly exports it. Documented in `docs/privacy.md`.

### 14.3 Automatic screenshots for docs and the thesis
`scripts/screenshots/capture.ts` (Playwright) opens the app with sample data and captures, in en/fr/ar and
light/dark themes, the following images at 1920×1080 into `docs/assets/screenshots/` (numbering = thesis
figures):

| File | Content (thesis figure) |
|---|---|
| `fig17_first_launch_wizard.png` | profiles, language, AI provider step (Fig. 17) |
| `fig18_main_interface.png` | Journey bar, palette, empty canvas with suggestion, inspector, Flow Guide (Fig. 18) |
| `fig19_ask_plan_card.png` | question + editable plan card with observational note (Fig. 19) |
| `fig20_data_quality.png` | data dictionary + Data Quality Score + fix nodes (Fig. 20) |
| `fig21_explore_previews.png` | Describe + histogram/box plot with previews (Fig. 21) |
| `fig22_method_advisor.png` | recommendation, alternatives, traffic-light assumptions (Fig. 22) |
| `fig23_three_layer_results.png` | three layers + slider + number-to-node link (Fig. 23) |
| `fig24_word_report.png` | first page of generated Word report (Fig. 24) |
| `fig25_code_export.png` | R script of the workflow in Monaco (Fig. 25) |
| `fig26_history.png` | time-travel history with user/AI actions (Fig. 26) |
| `fig27_pitfall_guardian.png` | multiple-testing warning + Holm fix (Fig. 27) |
| `fig28_ai_settings.png` | local model, cloud option, metadata-only, AI off (Fig. 28) |
| `fig29_dashboard_story.png` | dashboard and/or story mode (Fig. 29) |

---

## 15. Make the contribution valuable (open science and community)

1. **Citable software**: `CITATION.cff`; connect the repo to **Zenodo** so each release gets a DOI;
   "Cite StatFlow" box in README and docs.
2. **Paper draft**: `paper/paper.md` in the *Journal of Open Source Software (JOSS)* format (summary,
   statement of need, comparison with existing tools, references) — to submit after the defence.
3. **Open benchmark "StatFlow-Bench"**: publish the 50 agent scenarios + reference analyses as a separate
   open dataset (CC BY 4.0) so others can evaluate AI statistical assistants.
4. **Reproducible thesis results**: `research/thesis/` contains the scripts that regenerate every table and
   figure of the thesis from exported data.
5. **Local relevance**: Arabic RTL interface and Arabic/French statistical glossary; offline AI for
   privacy and low connectivity — documented as a contribution for Arabic-speaking and francophone users.
6. **Plugin SDK** with a "write your first node in 15 minutes" tutorial and a template repository.
7. **Community**: good-first-issue labels, translation guide, Discussions categories (Q&A, Show & tell,
   Ideas), monthly release notes, all-contributors recognition.
8. **Quality badges** in README: CI, coverage, latest release, downloads, licence, DOI, docs.

---

## 16. Phased plan (adapted to the June 2027 defence)

Each phase ends with: green CI, runnable demo, **GitHub pre-release with Windows `.exe`**, updated docs
site, `PROGRESS.md`, `CHANGELOG.md`, tag, summary → **stop and wait for "continue"**.

| Phase | Target date | Version |
|---|---|---|
| 0 Foundations + walking skeleton + GitHub + Windows exe | end of Jan 2027 | v0.1.0 |
| 1 Data & classical statistics core | end of Feb 2027 | v0.2.0 |
| 2 Guidance: Advisor, Flow Guide, Journey, reports | end of Mar 2027 | v0.3.0 |
| 3 Delight, learning, polish, i18n (ar/fr) | mid-Apr 2027 | v0.4.0 |
| 4 Evaluation kit + thesis release | end of Apr 2027 | **v1.0.0** |
| User study (24 participants) and thesis writing | May 2027 | — |
| 5+ Post-thesis toolboxes (time series, ML, OR, enterprise) | after June 2027 | v1.x |

### Phase 0 — Foundations, walking skeleton, GitHub, Windows installer
- Environment check table (git, gh, Python 3.12+, uv, Node 20+ with pnpm, Rust stable, VS Build Tools,
  NSIS via Tauri, optional R/Quarto/Ollama) with install commands for Windows (`winget …`); ask first.
- Reference study (optional, time-boxed 1 day): orange3, orange-canvas-core, jamovi, jasp-desktop, KNIME
  public docs → `docs/research/REFERENCE_NOTES.md` + `INSPIRATION.md` (§3) + `DESIGN_RATIONALE.md` (§4).
- Monorepo scaffold, licence files, `CLAUDE.md`, pre-commit, CI (Appendix E).
- Node contract JSON Schema + registry + 3 nodes (Read CSV, Describe, Histogram).
- DAG executor with caching; FastAPI endpoints; minimal React Flow canvas (drag, connect, run, preview).
- Tauri shell + PyInstaller sidecar + NSIS `.exe` + portable zip; release workflow; Pages site with landing
  page and quick start; README (Appendix A); sample data (Appendix B).
- **Gate**: download the `.exe` from the GitHub release on a clean Windows machine, install without admin,
  load `students.csv` → Describe → Histogram. Website live with a working Download button.

### Phase 1 — Data and classical statistics core
- Connectors: CSV, Excel, SPSS `.sav` (labels), Stata, Parquet, SQLite (PostgreSQL later).
- Data dictionary, measurement levels, Data Quality Score + fix nodes.
- Prep nodes: filter, select, recode, compute, join, pivot, reshape, missing values, outliers, dates.
- Stats nodes (Python engine): descriptives, frequencies, cross-tabs, t-tests (Welch, paired), ANOVA +
  Tukey, Welch ANOVA, chi-square + Cramér's V, Fisher, correlations (Pearson/Spearman), Mann–Whitney,
  Wilcoxon, Kruskal–Wallis + Dunn, linear and logistic regression (+ diagnostics), effect sizes, power.
- Results panel: APA tables, three-layer results from `interpretation_template`, Copy for Word.
- Reference suite (Appendix C) + one reference test per node; exported benchmark page.
- **Gate**: Appendix C 10/10 exact; Windows exe v0.2.0.

### Phase 2 — Guidance, surveys and reports
- `knowledge/methods.yaml` + rules engine + traffic lights; Pitfall guardian (multiple tests, small n,
  multicollinearity, causal language).
- Flow Guide v1 with all tools, plan cards, number-grounding validator, provider settings (AI off / Ollama /
  cloud key in keychain).
- Guided Journey bar, home screen (simplicity contract §5), first-launch wizard with profiles, command
  palette, time-travel history.
- Survey toolbox: Likert handling, reverse coding, scale scores, α/ω, EFA; LimeSurvey/Kobo CSV import.
- Reports: Word (python-docx fallback) / HTML / PDF with methods section and APA citations; export to R,
  Python, Quarto.
- `tests/guide_eval/` 50 scenarios + runner.
- **Gate**: a non-expert completes "Analyse my questionnaire" from raw file to Word report in < 15 minutes
  using only the Guide (script in `docs/usability/`); ≤ 6-click comparison test passes.

### Phase 3 — Delight, learning, polish
- Discoveries panel, session summary, first-result celebration, personal templates, template gallery (8).
- StatFlow Academy (20 missions, glossary en/fr/ar, Teach-me illustrations).
- Story Mode (lite) + audience switch; Dashboard Builder (lite) with misleading-chart warnings.
- Full i18n fr/ar with RTL; accessibility pass; design-system polish; performance pass.
- Auto-update; code signing if available.
- **Gate**: hallway test with 5 users — SUS ≥ 80, time-to-first-value < 90 s; ethics checklist (§6.3) passed.

### Phase 4 — Evaluation kit and thesis release (v1.0.0)
- Study Mode (§14.1), local telemetry (§14.2), automatic screenshots (§14.3).
- All benchmark pages regenerated from real runs; docs complete in 3 languages; all tutorials tested.
- `CITATION.cff`, Zenodo DOI, JOSS `paper.md` draft, StatFlow-Bench dataset.
- **Gate**: v1.0.0 released as "latest" with signed (or documented unsigned) `.exe`; a pilot study with 2
  participants runs end-to-end and produces the merged CSV and analysis project.

### Phase 5+ — After the thesis
Time series and forecasting, econometrics, machine learning with SHAP, OR & Decision Cockpit (LP,
transportation, assignment, PERT/CPM, queuing, inventory, AHP, game theory — re-implemented from textbooks),
simulation, macOS/Linux installers polish, server mode, collaboration, SSO, plugin marketplace.

---

## 17. Start now

1. Confirm you have read this file and summarise the plan in **10 bullet points**.
2. Run the environment check and show the table; ask before installing anything system-level.
3. Ask the three GitHub questions (owner, repo name, public) once, and check `gh auth status`.
4. Begin **Phase 0**. Stop at the end with: demo steps, GitHub release link, direct `.exe` link, website
   link, and wait for "continue".

---

# APPENDICES

## Appendix A — README.md template (fill with real content only)

```markdown
<p align="center"><img src="docs/assets/logo.svg" width="96" alt="StatFlow Studio logo"></p>
<h1 align="center">StatFlow Studio</h1>
<p align="center"><b>Ask a question. See the workflow. Trust the answer.</b><br>
Free, open-source, AI-guided visual data analysis — from raw data to a report in minutes.</p>
<p align="center">
  <a href="https://github.com/OWNER/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe"><b>⬇ Download for Windows</b></a> ·
  <a href="https://OWNER.github.io/statflow-studio/">Documentation</a> ·
  <a href="https://OWNER.github.io/statflow-studio/getting-started/">5-minute quick start</a> ·
  <a href="https://github.com/OWNER/statflow-studio/discussions">Community</a>
</p>
<p align="center"><!-- badges: CI, coverage, release, downloads, licence, DOI, docs --></p>

![Demo](docs/assets/demo.gif)

## Why StatFlow?
- **Guided** — a 7-step journey and a Method Advisor tell you which analysis fits your question and check its assumptions.
- **Trustworthy** — every number comes from tested statistical code, validated against reference results; the AI never invents a statistic.
- **Transparent & reproducible** — every step is a visible node; re-run, share or export to R/Python/Quarto.
- **Simple** — drop a file, ask in English, French or Arabic, get a one-sentence answer, a plain explanation and APA tables.
- **Private** — works offline; AI is optional (local model or your own key).

## Quick start (Windows)
1. Download the installer above and run it (no admin rights needed).
   *If Windows SmartScreen appears, click "More info" → "Run anyway" (see [why](docs/download.md)).*
2. Click **Try with sample data** → **Compare groups**.
3. Read the answer, click **Teach me**, then **Export report**.

## Features
| | |
|---|---|
| Ask your data | Natural-language question → editable analysis plan |
| Data Quality Score | One-click, visible fixes |
| Method Advisor | Traffic-light assumption checks and alternatives |
| Three-layer results | Answer · explanation · APA output |
| Reports & stories | Word / PDF / HTML, methods section, citations |
| Code round-trip | Any workflow as R, Python or Quarto |
| Academy | 5-minute missions to learn statistics by doing |

## How StatFlow compares
<!-- table generated from docs/research/INSPIRATION.md, factual and fair -->

## Documentation · Examples · Roadmap · Contributing · Citation · Licence
<!-- links; cite box from CITATION.cff; AGPL-3.0 with plugin exception -->

## Acknowledgements
Developed as part of a Master's thesis at the Higher School of Management and Digital Economy (ESGEN, Algeria).
```

## Appendix B — Sample data generator (`scripts/sample_data/generate_students.py`)

Must be used **unchanged** so the data match the thesis (Appendix 3 of the thesis).

```python
"""Generate the synthetic 'students' sample dataset used in StatFlow tutorials and tests (seed fixed)."""

import numpy as np, pandas as pd

rng = np.random.default_rng(2027)
n = 300
gender = rng.choice(["Female", "Male"], n)
age = rng.integers(18, 31, n)
track = rng.choice(["Day", "Evening", "Online"], n, p=[0.5, 0.25, 0.25])
on_campus = rng.choice(["Yes", "No"], n, p=[0.4, 0.6])
tutoring = rng.choice(["Yes", "No"], n, p=[0.45, 0.55])
study_hours = np.clip(rng.normal(12, 4, n) + (tutoring == "Yes") * 1.5, 1, 30).round(1)
attendance = np.clip(rng.normal(80, 10, n), 40, 100).round(0)
math_score = np.clip(35 + 1.6 * study_hours + 0.2 * attendance + rng.normal(0, 8, n), 0, 100).round(0)
final_grade = np.clip(
    4
    + 0.25 * study_hours
    + 0.06 * attendance
    + (tutoring == "Yes") * 1.2
    + (track == "Evening") * -0.6
    + rng.normal(0, 2, n),
    0,
    20,
).round(2)
satisfaction = np.where(
    final_grade > 13,
    rng.choice(["Medium", "High"], n, p=[0.4, 0.6]),
    rng.choice(["Low", "Medium", "High"], n, p=[0.35, 0.45, 0.2]),
)
study_mode = rng.choice(["Alone", "Group"], n)
df = pd.DataFrame(
    dict(
        student_id=[f"S{i:03d}" for i in range(1, n + 1)],
        gender=gender,
        age=age,
        track=track,
        on_campus=on_campus,
        tutoring=tutoring,
        study_hours=study_hours,
        attendance=attendance,
        math_score=math_score,
        final_grade=final_grade,
        satisfaction=satisfaction,
        study_mode=study_mode,
    )
)
df.loc[rng.choice(n, 6, replace=False), "final_grade"] = np.nan  # missing values for the cleaning tutorial
df.loc[rng.choice(n, 3, replace=False), "study_hours"] = [58.0, 61.5, 70.0]  # outliers
df.to_csv("students.csv", index=False)
print(df.shape)
```

## Appendix C — Thesis reference validation suite (`tests/reference/`)

Store each case as YAML (dataset, node, parameters, expected values, tolerance, source). Bundle the R
datasets as CSV (they are public domain / documented in R). Relative tolerance 1e-6 on the statistic.

| # | Dataset (source) | Node / analysis | Expected statistic | Expected p |
|---|---|---|---|---|
| 1 | `sleep` (Student, 1908) | Paired t-test, extra: group 1 vs group 2 | t(9) = −4.062128 | 0.002833 |
| 2 | `PlantGrowth` (Dobson, 1983) | One-way ANOVA weight ~ group | F(2, 27) = 4.846088 | 0.01591 |
| 3 | `PlantGrowth` | Tukey HSD trt2 − trt1 | diff = 0.865 | 0.0120 (adj.) |
| 4 | `mtcars` (Henderson & Velleman, 1981) | Linear regression mpg ~ wt | b = −5.344472, intercept 37.285126, R² = 0.752833 | < 0.001 |
| 5 | `mtcars` | Pearson r(mpg, wt) | r = −0.867659 | 1.294e-10 |
| 6 | `ToothGrowth` (Crampton, 1947) | Welch t-test len by supp (OJ vs VC) | t(55.309) = 1.915268 | 0.06063 |
| 7 | Party ID × gender (Agresti, 2007): rows [762, 327, 468], [484, 239, 477] | Chi-square, no correction | χ²(2) = 30.070149 | 2.954e-07 |
| 8 | `mtcars` | Mann–Whitney mpg by am (asymptotic, continuity correction) | W = 42 | 0.001871 |
| 9 | `mtcars` | Logistic regression am ~ wt | b = −4.023970 (SE 1.436528), intercept 12.040370, AIC 23.176 | 0.0051 |
| 10 | `airquality` (rows with Ozone) | Kruskal–Wallis Ozone ~ Month | H(4) = 29.266576 | 6.901e-06 |

A script `scripts/metrics/reference_report.py` runs the suite and writes
`docs/benchmarks/reference_validation.md` with dataset, expected, StatFlow value, absolute and relative
difference and PASS/FAIL.

## Appendix D — Flow Guide benchmark (`tests/guide_eval/`)

Scenario file format (`scenarios/S001.yaml`):
```yaml
id: S001
category: compare_two_groups
dataset: sample_data/students.csv
question: "Do students who attended tutoring obtain better final grades?"
expected_plan: {outcome: final_grade, grouping: tutoring, design: independent, observational: true}
expected_methods: [stats.ttest_welch]
accepted_alternatives: [stats.mann_whitney]
must_mention: [effect size, association not causation]
must_warn: []
```
Distribution (50): descriptive 8 · two groups 8 · ≥ 3 groups 6 · association 8 · regression/prediction 8 ·
survey scales/reliability 6 · must-warn/refuse 6 (causal question on observational data, n = 6, 20 tests
without correction…). Metrics per provider (local, cloud, AI off): correct plan %, appropriate method %,
correct explanation %, correct warnings /6, ungrounded numbers before / after validator, mean latency.
Output: `docs/benchmarks/guide_eval_<date>.md` + CSV.

## Appendix E — GitHub Actions skeletons (adapt, keep Windows required)

```yaml
# .github/workflows/ci.yml
name: CI
on: [push, pull_request]
jobs:
  test:
    strategy: {matrix: {os: [windows-latest, ubuntu-latest, macos-latest]}}
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - uses: actions/setup-node@v4
        with: {node-version: 20}
      - uses: pnpm/action-setup@v4
      - run: uv sync --all-extras
      - run: uv run ruff check . && uv run mypy core
      - run: uv run pytest -q --cov=core --cov-report=xml
      - run: pnpm install --frozen-lockfile && pnpm -r lint && pnpm -r test
      - run: uv run pip-licenses --fail-on="GPL-2.0-only;Unknown"   # adjust policy in ADR
```

```yaml
# .github/workflows/release.yml
name: Release
on: {push: {tags: ['v*.*.*']}}
permissions: {contents: write}
jobs:
  windows:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - uses: actions/setup-node@v4
        with: {node-version: 20}
      - uses: pnpm/action-setup@v4
      - uses: dtolnay/rust-toolchain@stable
      - run: uv sync && uv run python scripts/release/build_sidecar.py   # PyInstaller -> apps/desktop/src-tauri/resources/core
      - run: pnpm install --frozen-lockfile && pnpm --filter web build
      - uses: tauri-apps/tauri-action@v0
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}
          TAURI_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY_PASSWORD }}
        with:
          projectPath: apps/desktop
          tagName: ${{ github.ref_name }}
          releaseName: 'StatFlow Studio ${{ github.ref_name }}'
          releaseBody: 'See CHANGELOG.md — download StatFlow-Studio-Setup-x64.exe below.'
          prerelease: ${{ startsWith(github.ref_name, 'v0.') }}
      - run: uv run python scripts/release/post_release.py   # stable-name copy, portable zip, SHA256SUMS
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

```yaml
# .github/workflows/pages.yml
name: Docs
on: {push: {branches: [main]}, workflow_dispatch: {}}
permissions: {contents: read, pages: write, id-token: write}
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install mkdocs-material mkdocs-static-i18n && python scripts/docs/generate_node_reference.py
      - run: mkdocs build --strict
      - uses: actions/upload-pages-artifact@v3
        with: {path: site}
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: {name: github-pages}
    steps:
      - uses: actions/deploy-pages@v4
```

## Appendix F — Study Mode questionnaire texts

**SUS** (1 = strongly disagree … 5 = strongly agree): 1. I think that I would like to use this system
frequently. 2. I found the system unnecessarily complex. 3. I thought the system was easy to use. 4. I think
that I would need the support of a technical person to be able to use this system. 5. I found the various
functions in this system were well integrated. 6. I thought there was too much inconsistency in this
system. 7. I would imagine that most people would learn to use this system very quickly. 8. I found the
system very cumbersome to use. 9. I felt very confident using the system. 10. I needed to learn a lot of
things before I could get going with this system. *Score: odd items − 1, even items 5 − score, sum × 2.5.*

**Raw NASA-TLX** (0–100): mental demand, physical demand, temporal demand, performance (reversed), effort,
frustration; overall = mean.

**Perceived transparency** (1–5): 1. I understood which steps were applied to my data. 2. I could see why
this statistical method was chosen. 3. I knew which assumptions were checked and whether they were
satisfied. 4. I could easily find where each number in the results came from. 5. I could modify a step of
the analysis without starting again. 6. I could explain the analysis to another person. 7. I trusted the
results because I could verify them. 8. Another person could reproduce my analysis from what I saved.

**Comprehension quiz (T1 example)**: 1. Which variable was the outcome? 2. Which test was used, and why?
3. Was any cleaning applied? Which one? 4. What does the effect size indicate in practice? 5. Can we
conclude that tutoring causes better grades? Justify.

All texts translated to French and Arabic in `core/study/i18n/`.

## Appendix G — Phase-gate checklist (copy into every phase summary)

- [ ] CI green on Windows (required), Linux, macOS
- [ ] Reference tests 100% · coverage ≥ 80% for touched core modules
- [ ] Windows `.exe` + portable zip + SHA256SUMS attached to the GitHub pre-release; stable link works
- [ ] Installed and tested on a clean Windows machine without Python/R
- [ ] Docs site updated (en; fr/ar from Phase 3); new features have a tutorial or how-to with screenshots
- [ ] README features/roadmap updated with real status only
- [ ] Simplicity contract (§5) and ethics checklist (§6.3) reviewed
- [ ] 5-user hallway test notes in `docs/usability/` (from Phase 2)
- [ ] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs updated; tag pushed

## Appendix H — References for the design rationale

- Amershi, S., et al. (2019). Guidelines for human-AI interaction. *CHI '19*. https://doi.org/10.1145/3290605.3300233
- Bandura, A. (1977). Self-efficacy: Toward a unifying theory of behavioral change. *Psychological Review, 84*(2), 191–215.
- Bangor, A., Kortum, P., & Miller, J. (2009). Determining what individual SUS scores mean. *Journal of Usability Studies, 4*(3), 114–123.
- Brooke, J. (1996). SUS: A "quick and dirty" usability scale. In *Usability Evaluation in Industry* (pp. 189–194). Taylor & Francis.
- Carroll, J. M. (1990). *The Nurnberg Funnel: Designing minimalist instruction for practical computer skill*. MIT Press.
- Carroll, J. M., & Carrithers, C. (1984). Training wheels in a user interface. *Communications of the ACM, 27*(8), 800–806.
- Csikszentmihalyi, M. (1990). *Flow: The psychology of optimal experience*. Harper & Row.
- Davis, F. D. (1989). Perceived usefulness, perceived ease of use, and user acceptance of information technology. *MIS Quarterly, 13*(3), 319–340.
- Deci, E. L., & Ryan, R. M. (2000). The "what" and "why" of goal pursuits. *Psychological Inquiry, 11*(4), 227–268.
- Doherty, W. J., & Thadani, A. J. (1982). *The economic value of rapid response time*. IBM Report GE20-0752-0.
- Eyal, N. (2014). *Hooked: How to build habit-forming products*. Portfolio.
- Fitts, P. M. (1954). The information capacity of the human motor system. *Journal of Experimental Psychology, 47*(6), 381–391.
- Fogg, B. J. (2009). A behavior model for persuasive design. *Persuasive '09*. https://doi.org/10.1145/1541948.1541999
- Gray, C. M., Kou, Y., Battles, B., Hoggatt, J., & Toombs, A. L. (2018). The dark (patterns) side of UX design. *CHI '18*. https://doi.org/10.1145/3173574.3174108
- Hamari, J., Koivisto, J., & Sarsa, H. (2014). Does gamification work? A literature review of empirical studies on gamification. *HICSS 2014*, 3025–3034.
- Hart, S. G., & Staveland, L. E. (1988). Development of NASA-TLX. *Advances in Psychology, 52*, 139–183.
- Hick, W. E. (1952). On the rate of gain of information. *Quarterly Journal of Experimental Psychology, 4*(1), 11–26.
- Hyman, R. (1953). Stimulus information as a determinant of reaction time. *Journal of Experimental Psychology, 45*(3), 188–196.
- Kahneman, D., Fredrickson, B. L., Schreiber, C. A., & Redelmeier, D. A. (1993). When more pain is preferred to less: Adding a better end. *Psychological Science, 4*(6), 401–405.
- Kivetz, R., Urminsky, O., & Zheng, Y. (2006). The goal-gradient hypothesis resurrected. *Journal of Marketing Research, 43*(1), 39–58.
- Kurosu, M., & Kashimura, K. (1995). Apparent usability vs. inherent usability. *CHI '95 Conference Companion*, 292–293.
- Lee, J. D., & See, K. A. (2004). Trust in automation: Designing for appropriate reliance. *Human Factors, 46*(1), 50–80.
- Mayer, R. E. (2009). *Multimedia learning* (2nd ed.). Cambridge University Press.
- Nielsen, J. (1993). *Usability engineering*. Academic Press.
- Nielsen, J. (1994). Enhancing the explanatory power of usability heuristics. *CHI '94*, 152–158.
- Norton, M. I., Mochon, D., & Ariely, D. (2012). The IKEA effect: When labor leads to love. *Journal of Consumer Psychology, 22*(3), 453–460.
- Nunes, J. C., & Drèze, X. (2006). The endowed progress effect. *Journal of Consumer Research, 32*(4), 504–512.
- Rodden, K., Hutchinson, H., & Fu, X. (2010). Measuring the user experience on a large scale: User-centered metrics for web applications. *CHI '10*, 2395–2398.
- Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning. *Psychological Science, 17*(3), 249–255.
- Shneiderman, B., Plaisant, C., Cohen, M., Jacobs, S., & Elmqvist, N. (2016). *Designing the user interface* (6th ed.). Pearson.
- Sweller, J. (1988). Cognitive load during problem solving. *Cognitive Science, 12*(2), 257–285.
- Sweller, J., & Cooper, G. A. (1985). The use of worked examples as a substitute for problem solving in learning algebra. *Cognition and Instruction, 2*(1), 59–89.
- Wood, D., Bruner, J. S., & Ross, G. (1976). The role of tutoring in problem solving. *Journal of Child Psychology and Psychiatry, 17*(2), 89–100.
- Zeigarnik, B. (1927). Das Behalten erledigter und unerledigter Handlungen. *Psychologische Forschung, 9*, 1–85.
