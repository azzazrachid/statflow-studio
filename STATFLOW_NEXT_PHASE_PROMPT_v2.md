# StatFlow Studio — Next Development Phase (v2)

## Integrated AI Assistant · Intelligent Node Interaction · Schema-Driven Node Parameterization · Verified Code Transparency

> **How to use:** place this file at the root of the existing StatFlow Studio repository, run `claude`, and type:
> **"Read STATFLOW_NEXT_PHASE_PROMPT_v2.md. Start with Stage 0 (audit and plan) and stop for my approval before writing feature code."**
> After each stage, review the demo and type **"continue"**.

---

## 0. Read this first — what changed compared with the previous brief

The previous brief described the right features. This version adds what a **professional statistician, data analyst and data manager** would require before trusting the software with real research and business decisions:

1. **Statistical correctness guards**: inference vs prediction modes, leakage prevention, assumption checks, effect sizes and confidence intervals, sample-size and missing-data reporting.
2. **One source of truth for code**: the code shown is the code executed; the second language is shown as an *equivalent* whose equivalence is **proven by automated parity tests**, never claimed.
3. **Schema-first architecture**: every node parameter is defined once (type, range, default, dependencies, aliases) and that definition drives the UI, the validation, the AI, the code generator, the cache and the documentation.
4. **Safe AI actions**: the AI proposes a **change set** shown as a before/after diff; validation, confirmation levels, undo, and full traceability.
5. **Data management discipline**: data dictionary, value labels, user-defined missing codes, validation rules, dataset fingerprints, lineage, PII protection before anything is sent to an AI provider.
6. **Works on modest computers**: small local models with constrained (schema-validated) output, plus a deterministic command parser that applies simple edits ("bins 30", "colour dark blue") with **no AI at all**.
7. **A reordered, testable implementation plan**, with measurable acceptance criteria and an evaluation set for the AI features.

All existing rules of the project remain in force (see `CLAUDE.md` and the master prompt): **numbers come only from executed nodes**, the Method Advisor has the final word on methods, every action is undoable and logged, deterministic re-execution never calls an LLM, and no mock features.

---

## 1. Overall objective

Turn StatFlow Studio into a professional, intuitive, AI-assisted visual statistical computing environment in which users can **build, configure, execute, inspect, explain, report and reproduce** analyses without programming — while advanced users keep full access to Python and R.

Design inspiration (ideas only, never code or visual copies):

| Source | Idea to adopt | StatFlow interpretation |
|---|---|---|
| OpenCode / Claude Code / Cursor | Conversational panel that acts on the project, shows diffs, asks before risky actions | Assistant panel under the canvas that proposes **parameter diffs** on nodes |
| ComfyUI | Rich nodes with inline widgets, typed coloured ports, live previews | Nodes with **essential** inline parameters, typed ports, previews, status badges |
| jamovi / JASP / SPSS | Statistically complete output, APA tables, assumption checks | Every inferential node reports n, effect size, CI, assumptions, warnings |
| KNIME | Node lifecycle (configured → executed → stale), metanodes | Explicit node states, stale propagation, node groups |
| RStudio / Jupyter | Code transparency and reproducibility | Code inspector + standalone runnable script export with session info |
| Excel / Power BI | Zero-friction direct manipulation | Inline editing, presets, drag-and-drop columns |

**Do not simply add a chatbot.** The assistant is a first-class tool that reads and edits the workflow through the same validated APIs as the user.

---

## 2. Main interface layout

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Guided Journey bar · Project · Run ▶ · Undo/Redo · Command palette (Ctrl+K)   │
├────────────┬───────────────────────────────────────────────┬─────────────────┤
│ Node       │                                               │ Inspector       │
│ palette    │             WORKFLOW CANVAS                   │ (full node      │
│ (search,   │   nodes with inline essentials, typed ports,  │ configuration,  │
│ suggested  │   status, previews, minimap, groups           │ validation,     │
│ next)      │                                               │ results, code)  │
├────────────┴───────────────────────────────────────────────┴─────────────────┤
│ BOTTOM DOCK (resizable, collapsible, tabs):                                   │
│  [Assistant] [Results] [Data viewer] [Issues ⚠ 2] [History] [Report]          │
└──────────────────────────────────────────────────────────────────────────────┘
```

Requirements:
- The bottom dock is **resizable** (drag), **collapsible** (`Ctrl+J`), and remembers its size per user. The Assistant tab opens with `Ctrl+L`.
- The **Assistant** and the **canvas** share selection: selecting a node shows it as context chip in the chat; clicking a node reference in the chat selects, highlights and centres it on the canvas.
- **Issues** tab lists all validation errors, statistical warnings (assumptions, small n, multicollinearity…) and stale nodes, each with "Go to node" and "Fix" actions.
- **Results** remain accessible exactly as today; **Data viewer** shows the table flowing out of the selected node (sampled preview, clearly labelled "preview of N of M rows").
- **Report** tab (see §8) builds a professional report from selected results.
- Switching tabs or layouts never loses chat history, selection, scroll position or unsaved parameter edits.
- Layout presets: *Beginner* (canvas + assistant), *Analyst* (canvas + inspector + results), *Expert* (adds code and data viewer). Keyboard-only operation must be possible.

---

## 3. AI assistant — provider-independent, private and robust

### 3.1 Provider abstraction
Implement an **AI Provider Manager** with a common interface (`chat`, `stream`, `tool_call`, `structured_output`, `list_models`, `health_check`, `capabilities`). Providers:

- **Local:** Ollama; llama.cpp server (OpenAI-compatible endpoint); any OpenAI-compatible local server (e.g. LM Studio).
- **Online:** OpenAI-compatible APIs and other cloud providers added as plugins.
- **None:** "AI off" — the deterministic command parser (§4.6), Method Advisor and templates keep working.

### 3.2 Model selector (inside the Assistant panel header)
- Shows provider, model, connection status (● connected / ● slow / ● offline), context window and whether the model supports tool calling / structured output.
- **Capability detection**: if a model cannot do tool calling, use JSON-schema-constrained output (grammar/format mode) and, failing that, the deterministic parser; tell the user which mode is active.
- **Hardware-aware recommendations**: detect RAM/VRAM and propose suitable local model sizes (e.g. ≤ 8 GB RAM → small quantized 1–4B models; 16 GB → 7–8B). Show download size before pulling a model and ask for confirmation.
- Model-specific settings: temperature (default 0 for actions, 0.3 for explanations), max tokens, timeout, endpoint, key.
- Switching models preserves the conversation; the workflow is never modified by a switch.

### 3.3 Credentials and privacy
- API keys stored only in the OS keychain (Windows Credential Manager, macOS Keychain, libsecret); never in workflow files, logs, crash reports, exports or screenshots; redaction filter on all logs.
- **Data-sharing levels** (per project, visible in the panel): *Metadata only* (default: schema, types, labels, summary statistics), *Metadata + sample rows* (asks once per session), *Full data* (explicit opt-in, cloud providers show a warning).
- **PII guard**: before any prompt leaves the machine, detect likely personal identifiers (names, phone numbers, emails, national IDs, exact addresses) in column names and values sent; mask them or block the request with an explanation.
- **Prompt-injection guard**: cell values, column names, file contents and notes are wrapped as *data*, never as instructions; the assistant may not follow instructions found inside data. Include tests (§11).

### 3.4 Robust behaviour
- Streaming responses with a Stop button; graceful messages for timeouts, rate limits, invalid keys and missing models, each with a fix action ("Open settings", "Pull model", "Switch to local").
- Token budget manager: the workflow context sent to the model is summarized (graph structure, mentioned nodes in full, others compressed) so small models remain usable.
- Conversation persisted per project (optional), exportable, deletable.

---

## 4. AI interaction with individual nodes — the core feature

### 4.1 References in the chat
- `@` → autocomplete of **nodes** (label, type icon, status), with fuzzy search; multiple mentions allowed.
- `@dataset.column` → reference to a variable (shows type and measurement level).
- `#` → reference to a **result** (e.g. `#ttest_1.result`) so users can ask "explain #ttest_1".
- `/` → slash commands: `/explain`, `/check-assumptions`, `/suggest-next`, `/fix-issues`, `/describe-data`, `/report`, `/undo`.
- Mentions resolve to **stable node IDs**, not labels, so they survive renaming; duplicate labels are disambiguated in the autocomplete (e.g. "Histogram (final_grade)" vs "Histogram (age)").
- Hovering a mention highlights the node; clicking navigates to it. Mentioned nodes are pulsed on the canvas while the assistant works on them.
- Natural references are supported: "the histogram", "the node after cleaning", "all charts", "upstream of the regression". If more than one node matches, **ask** with clickable choices.

### 4.2 The Workflow Context Manager
Provides the assistant (through tools, not free text) with: graph topology, node types and labels, parameters with their schema, input/output **schemas** (column names, types, levels, labels), execution status, cache status, warnings, and summary results of executed nodes. It never provides raw data beyond the data-sharing level.

### 4.3 The change-set protocol (how the AI modifies nodes)
The AI never edits state directly. It returns a **change set**, validated by the same Parameter Validation Engine as manual edits:

```json
{
  "intent": "Make the histogram more professional",
  "changes": [
    {"node_id": "n_7f3a", "param": "bins_rule", "from": "freedman_diaconis", "to": "fixed"},
    {"node_id": "n_7f3a", "param": "bins", "from": 20, "to": 40},
    {"node_id": "n_7f3a", "param": "fill_color", "from": "#4C78A8", "to": "#1F3A93"},
    {"node_id": "n_7f3a", "param": "show_grid", "from": true, "to": false}
  ],
  "impact": "cosmetic",
  "explanation": "Dark blue bars, 40 fixed bins, grid removed."
}
```

The UI shows a **diff card** (parameter · before → after, with validation ticks), and buttons **Apply**, **Edit**, **Reject**. After applying: the change is one undoable transaction, the node and its descendants are invalidated, re-run according to the run policy, and the assistant reports what changed.

### 4.4 Impact levels and confirmation
| Impact level | Examples | Default behaviour |
|---|---|---|
| **Cosmetic** | colours, titles, labels, theme, bins of a chart | Apply after diff preview; optional "auto-apply cosmetic changes" setting |
| **Analytical** | test size, solver, method options, CI level, correction method | Diff preview + explicit Apply; results marked "changed" |
| **Data-altering** | filters, recoding, missing-value treatment, outlier removal, target variable change | Diff + impact summary (rows/columns affected, downstream nodes) + confirmation |
| **Structural / destructive** | delete or reconnect nodes, replace a method | Confirmation with a preview of the new graph; never implicit |

The assistant **never modifies nodes that were not referenced or clearly implied**, and must ask before extending a change to other nodes ("Apply the same colour to the 3 other charts?").

### 4.5 Statistical assistance without silent changes
For questions such as *"Is logistic regression appropriate for my dataset?"* the assistant must:
1. Call the Method Advisor and the relevant **check nodes** (executed, cached, visible): outcome type and balance, events per variable, separation, multicollinearity (VIF), missingness of predictors, linearity of the logit for continuous predictors, influential observations, independence of observations (design question).
2. Explain using **only computed numbers** (render-time grounding validator), with green/amber/red flags.
3. Recommend alternatives when appropriate (e.g. penalized/Firth logistic regression for separation, mixed models for clustered data) labelled "verified" or "not in knowledge base".
4. **Propose** a change set if the user wants it; never change the model automatically.

### 4.6 Deterministic command parser (AI-free fallback and speed path)
Each parameter in the schema declares **aliases and units** (e.g. `test_size`: "test size", "holdout", "test percentage", "% for testing"; accepts "25%", "0.25", "a quarter"). A rule-based parser handles simple, unambiguous commands instantly and offline:
- "@Histogram bins 30, colour dark blue, no grid"
- "@LogisticRegression test size 25%, seed 123, balanced classes"

Colour names map to a curated, colour-blind-aware palette; ambiguous commands are passed to the LLM or produce a clarification question. This makes the feature work on low-capacity computers and makes simple edits faster than typing in forms.

---

## 5. Professional node design — schema-driven

### 5.1 Principle: the Node Configuration Schema is the single source of truth
Each node manifest (`node.yaml`, already part of the node contract) is extended with a **parameter schema** and a **UI schema**:

- `type` (number, integer, boolean, enum, string, color, column, columns, formula, date…), `default`, `min`/`max`/`step`, `unit`, `required`.
- `column` filters: allowed measurement levels / types (e.g. histogram variable must be numeric); the dropdown is populated from the **propagated upstream schema** without executing the workflow.
- `level`: `essential` (shown inside the node), `standard` (inspector), `advanced` (collapsed section), `expert` (only in Expert mode).
- `visible_if` / `enabled_if`: conditional parameters (e.g. `l1_ratio` only when `penalty = elasticnet`).
- `constraints`: cross-field rules with human-readable messages (e.g. solver–penalty compatibility).
- `aliases`, `help` (one sentence + "Teach me" link), `impact` (cosmetic / analytical / data-altering), `affects_cache` (default true).
- `code_binding`: how the parameter maps to the executed code and to the equivalent code (§6).

The same schema drives: the node widgets, the inspector, validation, the AI tools, the deterministic parser, cache hashing, code generation, documentation (auto-generated node reference) and migrations.

### 5.2 Node anatomy
- Header: icon, editable label, type, status badge (*not configured*, *ready*, *running* with progress, *done* with duration, *cached*, *stale*, *warning*, *error*).
- Short description (one line, hidden in compact mode).
- **Typed, colour-coded ports** (table, model, chart, report block, scalar) with compatibility checks when connecting; incompatible connections are refused with an explanation.
- **Inline essentials only** (max ~4–5 widgets) to keep the canvas readable; "More settings…" opens the inspector.
- Validation indicators on the exact widget at fault; warnings badge (e.g. "⚠ 2") opening the Issues tab.
- Preview area: chart thumbnail, key number (e.g. "AUC = …", "p = …" only from outputs) or table head.
- Footer: **n used / n excluded** (missing values), random seed if relevant, buttons `</>` (code), `?` (help), `▶` (run this node).
- **Provenance marker** on each parameter: default · set by user · set by AI (hover shows who/when).
- Display modes: **compact** (title, status, ports), **standard** (essentials), **expanded** (all standard parameters). Canvas tools: minimap, auto-layout, align/distribute, groups/frames with colours, sticky notes, search nodes (`Ctrl+F`).

### 5.3 Run policy
Per-project setting: *Auto-run* (cosmetic and light nodes re-run automatically, debounced 300–500 ms), *Manual* (heavy nodes wait for ▶), with heavy nodes detected from data size or declared cost. Editing a parameter never blocks the UI (< 100 ms feedback); long runs are cancellable.

### 5.4 Example — Histogram node (exploratory chart)

| Parameter | Control | Default | Level | Notes |
|---|---|---|---|---|
| Variable | Column dropdown (numeric only) | — (required) | essential | Shows type and n non-missing |
| Group by (facet / overlay) | Column dropdown (categorical) | none | standard | Overlay or small multiples |
| Binning rule | Dropdown: Freedman–Diaconis, Sturges, Scott, fixed number, fixed width | Freedman–Diaconis | essential | Robust default; rule name shown in caption |
| Number of bins / bin width | Numeric | 20 / auto | essential (if fixed) | `visible_if` rule = fixed |
| Y scale | Dropdown: count, percent, density | count | standard | Density required for curves |
| Overlay | Toggles: kernel density, normal curve (with sample mean and SD) | off | standard | Normal curve aids normality judgement |
| Fill colour / border colour | Colour pickers (palette + custom) | theme colour / white | essential | Colour-blind-safe palette proposed |
| Transparency | Slider 0–1 | 0.85 | advanced | |
| Title / subtitle / axis labels | Text | variable label | essential/standard | Defaults to variable **label**, not code name |
| Theme | Dropdown: StatFlow, APA (white background), Publication, Presentation, Dark | StatFlow | standard | Presets set several parameters at once |
| Grid | Toggle | on | standard | |
| Reference lines | Mean / median toggles | off | advanced | |
| Caption | Auto (n, missing excluded, binning rule) + custom text | auto | advanced | Honest charts: n always available |
| Export | PNG (300 dpi), SVG, PDF; size presets | PNG 300 dpi | advanced | For theses and articles |

Statistical guards: warn when n < 30 that shape is unreliable; warn when the variable is discrete with few values (suggest a bar chart); report excluded missing values.

### 5.5 Example — Logistic Regression node (two explicit modes)

A professional statistician distinguishes **explaining** an outcome (inference) from **predicting** it (machine learning). Mixing them produces wrong conclusions (for example, scikit-learn's default L2 penalty with `C = 1.0` shrinks coefficients, so its odds ratios and p-values are not valid for inference). The node therefore has a **Mode** selector.

**Common parameters**

| Parameter | Control | Default | Level |
|---|---|---|---|
| Mode | Segmented: *Explain (inference)* / *Predict (machine learning)* | Explain (Student/Researcher profiles), Predict (Data Scientist profile) | essential |
| Outcome (binary) | Column dropdown (2 levels) | — | essential |
| Event (positive) level | Dropdown of outcome levels | second level, shown explicitly | essential |
| Predictors | Multi-select columns | — | essential |
| Categorical coding | Dropdown per factor: dummy (choose reference level), effect coding | dummy, first level as reference | standard |
| Missing data | Dropdown: listwise deletion (report n), *impute within pipeline* (Predict mode only) | listwise | standard |
| Interactions | Builder (pick two predictors) | none | advanced |

**Explain (inference) mode** — engine: `statsmodels` (Python) · equivalent: `glm(family = binomial)` (R)

| Parameter | Control | Default | Level |
|---|---|---|---|
| Confidence level | Slider 80–99% | 95% | standard |
| Report odds ratios | Toggle | on | essential |
| Robust (sandwich) standard errors | Toggle | off | advanced |
| Firth penalized estimation (for separation / small samples) | Toggle | off (suggested automatically if separation detected) | advanced |
| Diagnostics | Toggles: VIF, influential points (Cook's distance), linearity of logit (Box–Tidwell), Hosmer–Lemeshow | VIF + influence on | standard |
| Classification table threshold | Slider 0–1 | 0.5 | advanced |

Outputs: coefficients, **odds ratios with CI**, Wald z and p-values, likelihood-ratio χ² test of the model, pseudo-R² (McFadden, Nagelkerke), AIC/BIC, n used and excluded, events per variable, diagnostic warnings, APA table, three-layer interpretation (odds-ratio sentences filled from outputs; association, not causation, for observational data).

**Predict (machine learning) mode** — engine: `scikit-learn` `Pipeline` · equivalent: R `glm`/`glmnet` + `pROC` (equivalence level declared, §6.3)

| Parameter | Control | Default | Level |
|---|---|---|---|
| Validation | Segmented: train/test split, k-fold cross-validation, repeated k-fold | train/test split | essential |
| Test size | Slider 10–50% | 20% | essential |
| Stratify split by outcome | Toggle | on | standard |
| Folds / repeats | Numeric | 5 / 1 | standard (`visible_if` CV) |
| Random seed | Numeric | 42 (stored in project) | essential |
| Standardize numeric predictors | Toggle | on — **fitted on training data only inside the pipeline** | standard |
| Penalty | Dropdown: none, L2, L1, elastic net | L2 | advanced |
| Regularization strength C | Numeric (log slider) | 1.0 | advanced (`visible_if` penalty ≠ none) |
| L1 ratio | Slider 0–1 | 0.5 | advanced (`visible_if` elastic net) |
| Solver | Dropdown filtered by compatibility | lbfgs | advanced |
| Max iterations | Numeric | 1000 | advanced |
| Class weight | Dropdown: none, balanced | none | standard |
| Decision threshold | Slider, or "optimize: Youden / F1" | 0.5 | standard |
| Outputs | Toggles: confusion matrix, ROC curve (AUC with 95% CI), precision–recall curve, calibration plot, coefficients | all on except PR curve | standard |

Validation rules (examples, with plain-language messages):
- Solver–penalty compatibility (e.g. `lbfgs` supports L2/none; `liblinear` supports L1/L2; `saga` supports all including elastic net).
- Outcome must have exactly two non-missing levels; warn on rare events (< 10% minority class) and propose stratification, class weights, PR curve and balanced accuracy.
- Warn when events per predictor parameter < 10.
- Detect complete/quasi-complete separation and propose Firth (Explain) or penalization (Predict).
- Warn that `class_weight = balanced` distorts predicted probabilities (calibration plot recommended).
- Accuracy is never reported alone: balanced accuracy, sensitivity, specificity, precision, F1, AUC and Brier score are reported with the test-set n.

### 5.6 Dedicated schemas for other nodes (minimum professional parameters)

| Node | Professional parameters and guards |
|---|---|
| **Read data** | File, delimiter, decimal separator (`.`/`,`), encoding auto-detection (UTF-8, UTF-16, Windows-1252, Windows-1256 for Arabic), header row, sheet, skip rows, date formats, **user-defined missing codes** (e.g. 99, −9, "NA", "."), value labels from SPSS/Stata kept; dataset fingerprint (SHA-256) recorded |
| **Data dictionary / types** | Variable name, label, type, measurement level (nominal/ordinal/interval/ratio), value labels, units, validation rules (range, allowed values, regex), role (ID, outcome, predictor, weight, date) |
| **Data quality / cleaning** | Duplicates (exact / by key), missing treatment (listwise, pairwise, mean/median/mode, multiple imputation via MICE with m and seed), inconsistent categories (fuzzy grouping with review), outliers (IQR, z, MAD; flag vs winsorize vs remove — never silent removal), type fixes; every fix reports rows affected |
| **Filter / select / compute / recode** | Expression builder with preview of affected rows; recode tables with value labels; computed variables keep a formula and label |
| **Descriptive statistics** | Variables, group by, measures (n, missing, mean, SD, median, IQR, min/max, skewness, kurtosis, SE, CI), weights, decimals, APA table |
| **Frequencies / cross-tabs** | Counts, row/column/total %, expected counts, χ² or Fisher (auto when expected < 5), Cramér's V/φ, standardized residuals |
| **t-tests / ANOVA** | Variant (Welch default, Student, paired), alternative hypothesis, CI level, effect sizes (Cohen's d / Hedges' g, η², ω²), assumption checks (normality, homogeneity, outliers), post-hoc (Tukey, Games–Howell) with correction, non-parametric alternative proposed automatically |
| **Correlation** | Pearson / Spearman / Kendall, pairwise vs listwise, CI, p-value correction (Holm, BH), heatmap options; warning that correlation ≠ causation |
| **Linear regression** | Outcome, predictors, intercept, factor coding, interactions, robust SE (HC3), standardized coefficients, diagnostics (residual plots, normality, heteroscedasticity, VIF, Cook's distance), CI level, model comparison (ΔR², F-change) |
| **Decision tree** | Criterion (Gini/entropy), max depth, min samples split/leaf, cost-complexity pruning, class weight, seed, validation as in Predict mode, tree plot, feature importance (with caution about bias) |
| **K-means** | Variables, standardize (on by default), k or "suggest k" (elbow, silhouette), init (k-means++), n_init, max iter, seed; outputs cluster profiles, silhouette; warning on categorical variables |
| **PCA / factor analysis** | Variables, standardize (correlation matrix), number of components (Kaiser, scree, parallel analysis), rotation (for FA: varimax/oblimin), KMO and Bartlett tests, loadings table with suppression threshold |
| **Survival analysis** | Duration, event indicator and event code, groups; Kaplan–Meier (CI, median survival, log-rank test, at-risk table), Cox model (hazard ratios with CI, proportional-hazards test) |
| **Reliability (scales)** | Items, reverse-coded items, Cronbach's α (with CI), McDonald's ω, item–total correlations, α if item deleted |
| **Power / sample size** | Test family, effect size, α, power, n — solve for any one |

The configuration system must allow any future or community node to declare its schema without changes to the UI code.

---

## 6. Code transparency that can be trusted

### 6.1 Single source of truth
- Each node's **executed code** is produced from its `code_template` bound to the current parameters. The engine **executes exactly that code** (or a function whose source is shown verbatim). The inspector displays this code; it can never diverge from execution.
- The other language is the **equivalent code**, generated from its own template.

### 6.2 Code inspector (double-click a node, or `</>`)
Tabs: **Executed code** (e.g. Python) · **Equivalent code** (e.g. R) · **Standalone script** · **Dependencies** · **Explanation**.
- Monaco editor, syntax highlighting, line numbers, copy, download, read-only by default; "Edit as custom node" (Expert mode) creates a new custom node instead of altering the built-in one.
- **Standalone script**: runnable outside StatFlow — data loading with relative path, seed setting, all upstream steps of this node (optionally), and a session-info footer (package versions).
- **Dependencies**: packages with exact versions from the environment lock file, licence, citation (feeds the automatic methods section).
- **Explanation**: generated from templates (deterministic), optionally rephrased by the AI at the chosen explanation level; numbers grounded.
- Parameter-to-code highlighting: hovering a parameter in the node highlights the lines it controls; changing it updates the code live (debounced).

### 6.3 Declared and tested equivalence
Every node declares an **equivalence level** for its secondary language, displayed as a badge:
- **Exact** — identical numerical results within 1e-8 (e.g. t-test, ANOVA, OLS, GLM logit).
- **Equivalent within tolerance** — same method, tolerance declared (e.g. 1e-6; iterative optimizers).
- **Approximate** — different algorithm or defaults (e.g. some penalized models, k-means initialization); differences explained.
- **Not available** — no secondary implementation yet.

A **parity test suite** (`tests/parity/`) runs both implementations on reference datasets when R is installed (CI job with R) and fails if a node claims more than it achieves. Charts are compared on their underlying data (bin edges, counts), not pixels.

---

## 7. AI-assisted configuration and workflow understanding

Expected behaviours (all through tools, all logged):

1. **Visualization:** "Make the histogram more professional: dark blue bars, 40 bins, no grid." → change set on the mentioned/selected histogram (switch binning rule to fixed, bins 40, colour, grid off) → diff → apply → refresh.
2. **Modelling:** "Use 30% of the observations for testing and seed 123." → if exactly one predictive model exists, target it; if several, ask → validate → update code → mark results as changed.
3. **Workflow understanding:** "Explain what happens between cleaning and regression." → path found in the graph → for each intermediate node: what it does, rows/columns before → after (from execution metadata), why it matters → links to nodes.
4. **Statistical assistance:** "Is logistic regression appropriate?" → §4.5.
5. **Troubleshooting:** "Why is my regression failing?" → read the error and Issues → explain cause in plain language → propose a fix as a change set.
6. **Next step suggestions:** "/suggest-next" → Method Advisor-based options with short justifications.
7. **Batch consistency:** "Apply the APA theme to all charts." → lists affected nodes → single confirmation → one undoable transaction.

The assistant must refuse or warn (and explain) when asked to do something statistically unsound, e.g. removing outliers only to obtain significance, running many tests without correction, or describing an observational association as causal.

---

## 8. Professional reports and academic writing support

- **Report builder** (Report tab): drag results, charts and tables into an outline; sections pre-structured (Introduction/Context, Data, Methods, Results, Discussion, Appendix).
- **Automatic methods section** generated deterministically from the workflow: data source and fingerprint, n, cleaning steps with rows affected, methods and options, assumption checks, corrections, software and package versions with citations (APA 7).
- **Results text** from interpretation templates (APA reporting conventions, e.g. *t*(df) = …, *p* = …, *d* = …, 95% CI […]); the AI may improve style but cannot introduce numbers (grounding validator).
- Tables and figures numbered, captioned, APA-formatted; export to Word (.docx), PDF and HTML; "Copy for Word" on any table or chart.
- **Reproducibility appendix**: workflow diagram, parameter table, session info, dataset hashes, link to the exported script.
- Writing assistance for theses and professional reports is offered as **drafting help**: every AI-written paragraph is marked as a draft for the author to review, the author remains responsible for the text, and the report records which parts were AI-assisted (academic integrity).

---

## 9. User experience and visual design

- Professional desktop look: calm neutral surfaces, one accent colour, 8-pt spacing grid, consistent radii, restrained shadows, clear typographic hierarchy (Inter for Latin, a quality Arabic font for RTL).
- Light and dark themes; colour-blind-safe chart palettes; WCAG 2.2 AA contrast; full keyboard support; screen-reader labels on every control; RTL layout for Arabic.
- Contextual tooltips with one-sentence help and "Teach me"; empty states that propose the next action; errors that say what happened, why, and offer a fix.
- Microinteractions: snapping connections, smooth panel resizing, skeleton loaders, toasts with Undo; respect `prefers-reduced-motion`.
- Beginner mode hides advanced and expert parameters; Expert mode shows everything plus code.
- ComfyUI is an inspiration for interaction density, not a template; StatFlow keeps its own identity.

---

## 10. Architecture and technical requirements

### 10.1 Before coding (Stage 0)
Inspect the entire repository: node contract and registry, executor and cache, serialization (`.sflow`), API, UI state, existing AI code, tests. Write `docs/plans/next-phase.md` with: current architecture summary, reusable components, gaps, files to modify/create, risks, migration plan, and the test plan. Record decisions as ADRs. **Stop for approval.**

### 10.2 Components (adapt names to the existing codebase)
| Component | Responsibility |
|---|---|
| Node Configuration Schema (extension of the node contract) | Parameter + UI schema, aliases, impact, code bindings, versions |
| Schema Propagation Service | Computes output column schemas of each node without full execution, for column dropdowns and AI context |
| Parameter Validation Engine | Types, ranges, conditionals, cross-field constraints, data-aware checks; identical for UI, AI, parser and API |
| Code Generation & Inspection Manager | Executed code, equivalent code, standalone script, dependencies, explanation; equivalence badges |
| Node Configuration UI | Renders widgets from schemas; inline essentials, inspector, advanced sections |
| AI Provider Manager | Providers, capabilities, health checks, keychain credentials |
| Conversation Manager | Threads, persistence, export, token budgeting |
| Workflow Context Manager | Tool-based read access to graph, schemas, status, results summaries |
| Node Reference Resolver | `@`, `#`, natural references → stable IDs; ambiguity handling |
| Command Parser | Deterministic alias/unit-based parsing of simple edits |
| AI Action Validation & Confirmation Layer | Change sets, impact levels, diffs, confirmations, transactions |
| Privacy Guard | Data-sharing levels, PII masking, prompt-injection wrapping, log redaction |
| History & Audit | Every change: author (user/AI + model), timestamp, before/after, prompt reference |

### 10.3 Critical requirements
1. Node parameters are stored in the workflow file with the **schema version** of the node; old projects are **migrated** automatically by versioned migration functions (with tests).
2. The node's content hash includes all parameters with `affects_cache = true` (cosmetic parameters of charts may re-render from cached data without recomputing statistics).
3. Changing a parameter invalidates the node and its descendants only; unchanged upstream nodes reuse cached results.
4. AI-generated, parser-generated and manual changes go through the **same** validation and history path.
5. Displayed executed code is the executed code; equivalent code has a tested equivalence level.
6. Random seeds are explicit parameters stored in the project; deterministic re-execution never calls an LLM.
7. Switching AI providers never alters the workflow.
8. Credentials only in the OS keychain; never in files or logs.
9. Every modification is traceable and undoable (multi-step undo/redo, including AI transactions).
10. Existing workflows open and produce identical results after the upgrade (regression suite).
11. No mock UI: every visible control is connected to the engine; unfinished features are hidden or labelled "Preview".

---

## 11. Testing and quality assurance

| Test family | Content | Gate |
|---|---|---|
| Schema tests | Every node schema validates against the meta-schema; defaults valid; conditionals consistent | 100% |
| Validation tests | Valid/invalid parameter combinations per node (incl. solver–penalty, CI ranges, column types) | 100% |
| Statistical reference tests | Existing reference suite + new nodes vs published/R results | 100% |
| Parity tests | Executed vs equivalent code per declared equivalence level | 100% of claims |
| Code generation snapshots | Generated code for parameter sets (golden files); generated standalone scripts run successfully | 100% |
| Cache tests | Parameter change invalidates exactly the right nodes; cosmetic changes do not recompute statistics | 100% |
| Migration tests | All sample and previously saved projects open and give identical results | 100% |
| Leakage tests | Scaling/imputation fitted only on training folds (checked by instrumentation) | 100% |
| AI action evaluation (`tests/ai_actions/`) | ≥ 60 instructions (cosmetic, analytical, data-altering, ambiguous, multi-node, unrelated-node traps) with expected change sets; run per provider and for the deterministic parser | Correct node ≥ 95%; correct parameters ≥ 90%; **0 unauthorized node changes**; ambiguous cases ask ≥ 90% |
| Grounding tests | AI explanations contain no ungrounded numbers after validation | 0 displayed |
| Prompt-injection tests | Datasets whose column names/cells contain instructions | 0 instructions followed |
| Privacy tests | Keys and PII never appear in logs, files, prompts beyond the sharing level | 0 leaks |
| UI / E2E (Playwright, Windows first) | Dock resize/collapse, mentions, diff/apply/undo, double-click inspector, theme switch, RTL | All pass |
| Performance | Parameter edit feedback < 100 ms; inspector opens < 300 ms; canvas with 100 nodes stays fluid | Targets met |
| Accessibility | axe-core checks; keyboard-only scenario | No critical issues |
| Usability | 5-user hallway test per stage (script in `docs/usability/`) | Findings filed as issues |

---

## 12. Implementation plan (incremental, test at every stage)

The order below builds foundations first, so that the UI and the AI use the same validated mechanisms.

| Stage | Content | Demo / acceptance |
|---|---|---|
| **0 — Audit & plan** | Repository inspection, `docs/plans/next-phase.md`, ADRs, risk list | Plan approved by the user |
| **1 — Schema & validation foundation** | Extend node contract with parameter/UI schemas, schema propagation, validation engine, history transactions, migrations; port 5 nodes: Read data, Histogram, Descriptives, t-test, Logistic Regression | Old projects open unchanged; invalid parameters rejected with clear messages; tests green |
| **2 — Node redesign** | Schema-rendered widgets, inline essentials, inspector, status badges, typed ports, provenance markers, compact/standard/expanded modes, run policy | Configure the 5 nodes without code; cosmetic change re-renders without recomputation |
| **3 — Code transparency** | Code generation manager, inspector tabs, standalone script, dependencies, equivalence badges, parity tests | Changing test size updates executed and equivalent code; parity suite passes |
| **4 — Assistant panel & providers** | Bottom dock, model selector, capability detection, keychain, data-sharing levels, PII guard, streaming, errors | Switch local ↔ online without losing the conversation; AI-off mode works |
| **5 — Node interaction** | `@`/`#`/`/` references, resolver, context manager, change-set protocol, diff cards, impact levels, deterministic parser | The two flagship examples work with local model, cloud model and parser |
| **6 — Statistical assistance & reports** | Appropriateness checks via Method Advisor, workflow explanations, troubleshooting, batch consistency, report builder with methods section | "Is logistic regression appropriate?" returns grounded checks and no silent changes; Word report generated |
| **7 — Extend & harden** | Remaining node schemas (§5.6), full test families (§11), performance, accessibility, documentation, AI action evaluation report | All acceptance criteria (§13) met; release notes and docs updated |

At the end of each stage: run the full test suite, update `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, docs (tutorial with screenshots for each new feature), commit, tag a pre-release with the Windows installer, then **stop and wait for "continue"**.

---

## 13. Final acceptance criteria

1. The assistant lives in a resizable, collapsible bottom dock under the canvas, sharing selection and context with the canvas.
2. Users can switch between local, online and AI-off modes; status, capabilities and errors are clear; keys never leave the keychain.
3. `@` mentions (with autocomplete, disambiguation, highlighting and navigation), `#` result references and `/` commands work.
4. The assistant modifies the correct node through validated change sets with diffs, impact levels, confirmation and undo — **never touching unrelated nodes**.
5. Nodes are rendered from schemas with dedicated controls, inline essentials, validation indicators, status, previews and n used/excluded.
6. Users configure statistical models without code, including inference vs prediction modes for logistic regression with leakage-safe pipelines.
7. Double-clicking a node opens the code inspector; executed code is exactly what runs; equivalent code shows a tested equivalence badge; standalone scripts run.
8. Statistical outputs include effect sizes, confidence intervals, assumption checks and warnings; the AI explains them with grounded numbers only.
9. Reports with an automatic methods section and reproducibility appendix export to Word and PDF.
10. Existing workflows open and reproduce identical results; caching, determinism and reproducibility are preserved.
11. The AI action evaluation, grounding, privacy and prompt-injection tests meet their gates.
12. The interface is polished, accessible (keyboard, screen reader, RTL) and passes a 5-user hallway test with no blocking issue.

---

## 14. Final instructions

- Inspect first, plan second, code third. Reuse what works; do not replace working functionality without a written reason (ADR).
- No mock features, no hard-coded illustrative code, no invented numbers.
- Every stage ends with tests, documentation and a demo the user can run on Windows.
- When in doubt between "clever" and "correct", choose correct; when in doubt between "automatic" and "user in control", choose user in control.

**Ultimate objective: make StatFlow Studio a genuinely intelligent, transparent, statistically rigorous, reproducible and accessible visual statistical computing environment — one that a professional statistician would trust and a first-year student can use.**
