# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-22 - Evaluation kit and thesis release (Phase 4)

### Added
- **Next-phase Stage 7, the remaining nodes of §5.6** (four new statistics nodes, each with fr/ar texts, a
  reference case against R and a docs page):
  - **Principal component analysis** (`stats.pca`): correlation or covariance matrix, Kaiser rule or a chosen
    number of components, loadings with a suppression threshold, communalities, scree plot, component scores,
    KMO and Bartlett checks.
  - **K-means clustering** (`stats.kmeans`): standardised or raw variables, k or a k suggested by the
    silhouette, several starts, cluster profiles on the original scale, a cluster plot, the data labelled.
  - **Decision tree** (`stats.decision_tree`): CART classification with Gini or entropy, depth and split
    limits, pruning, class weights, readable leaf rules, variable importance, an optional train/test split,
    and a warning when one predictor alone almost determines the outcome (possible leakage).
  - **Survival analysis** (`stats.survival`): Kaplan–Meier curves by group with Greenwood bands, the log-rank
    test, medians with confidence intervals, an at-risk table, and an optional Cox model (hazard ratios with
    intervals, events-per-predictor and an approximate proportional-hazards check).
- `core/statflow_core/stats/survival.py` (KM, log-rank, Cox), a `survival.csv` reference dataset, and an
  `overfitting` glossary term in the three languages.
- **The Advisor recommends the new methods:** PCA, k-means, decision tree and survival are in the knowledge
  base (new goals *dimension reduction*, *clustering* and *survival*); the planner recognises their wording
  in English, French and Arabic and fills the variables, time/event, group and predictors.
- **Study Mode** (Phase 4 research kit): anonymous sessions per participant and condition, the five thesis
  tasks with a timer and automatic checks, SUS / NASA-TLX / transparency / quiz questionnaires, an
  anonymised CSV export, and a generated analysis project (paired tests + Holm correction) with its R
  script. Reached from Settings → Research; texts in English, French and Arabic.
- **Local usage log** (opt-in, off by default): counts of features used, analysis runs, errors and the time
  to the first result, kept in the user data folder and never sent anywhere. Read, export or clear it in
  Settings; documented in `docs/privacy.md`.
- **OpenCode as the assistant's model provider:** the provider choices are now OpenCode (local through
  Ollama, or hosted models after signing in inside OpenCode), Ollama, and AI off. OpenCode runs isolated
  (its own settings folder), never edits files or runs commands for the assistant (every permission is
  refused), and is stopped after a few idle minutes. No API key passes through StatFlow for it. Settings
  from older versions (direct Anthropic / OpenAI) still open.
- **`/build <goal>`: a whole workflow from a research goal.** The plan parser and the Advisor design the
  analysis node and, when the method has one, its assumption-check node, connected to the loaded data;
  the result is one change set shown as a diff card (one confirmation, one undo), never applied
  silently. No model is needed. `POST /api/guide/build`. A vague request is refused with what to add
  ("say what you measure and what you compare").

### Changed
- **Edit the data in the Data tab**: the preview is now a small spreadsheet - edit cells (a value starting
  with `=` is a formula on its row), add or delete rows and columns - and *Save as a new node* applies the
  changes to the whole data and adds the result as a new data source, so the edit stays visible and the
  original is untouched (`/api/data/edit`).
- **StatFlow Research** (first slice): a research project workspace - create projects (thesis,
  dissertation, article, report) and keep the problematique, questions, objectives, hypotheses, variables,
  references, questionnaire, datasets, analyses, documents and notes, follow the research stages and resume
  later (`/api/research`).
- **StatFlow Hub**: a workflow marketplace in the left sidebar - search the official workflows by
  method, category or keyword, read their details, install them locally (with node and app-version
  compatibility checks), open or uninstall them (`/api/hub`).
- **Reproducibility certificate**: one page (PDF, HTML or Word) with the project's data fingerprints,
  the hash of every step and whether a re-run is identical. The Export dialog gains a Certificate tab
  that re-runs the project and compares (`POST /api/reproducibility/certificate`).
- **New node: Multiverse analysis** (`stats.multiverse`): the same group comparison under every
  defensible choice (Welch, Student, Mann–Whitney, without extreme values, log scale, adjusted for a
  covariate) with a stability verdict, so a fragile result cannot be reported as a firm one. Reference
  case against R, fr/ar texts.
- **The assistant's model bar offers OpenCode and Ollama** (OpenCode first): choose a model through
  OpenCode (local Ollama models, or hosted models after signing in inside OpenCode) and it drives the whole
  workflow by prompt - it adds and connects nodes, asks the Advisor for the method, runs the analysis.
  OpenCode's status and model list now work in the assistant. The legacy OpenAI-compatible and Claude
  entries are no longer shown (old settings still open).
- **New node: Equivalence test (TOST)** (`stats.equivalence`): two one-sided t-tests (Welch or Student)
  against a margin you choose, concluding equivalence only when the (1 − 2α) interval lies inside it.
  Reference case against R, fr/ar texts; its exported Python and R code follows the chosen version and
  default groups (parity cases in both languages).
- **A calmer, simpler workspace:**
  - The toolbar keeps only what an analysis needs (new, open, save, undo, Run, Flow Guide, Share); Story,
    Discoveries, History, Academy, AI settings, run policy, node size, language, theme, classic menus,
    shortcuts and updates move to one **More** menu. The "Preview" badge is gone at 1.0.
  - A new analysis node **asks for its choices instead of showing errors**: "To set up · Choose: Outcome,
    Groups" on the node, an "Almost there" card in the inspector, and no red until something is actually
    wrong. The Issues tab lists these as choices to make, with a calm badge instead of a red one.
  - The journey bar has a **Next step** button (preparing is optional and skipped), highlights that one step,
    and a step pops briefly when it is completed (off with reduced motion). Analyse counts once an analysis
    has its settings chosen, not as soon as its node is added.
  - The node list shows **what usually comes next** after the selected node at the top, and its categories
    fold (with counts): the data readers before data is loaded, then Explore, Analyse and Visualize.
  - The minimap appears from six nodes on (it hid nodes on small workflows); notifications appear at the top
    of the canvas instead of over the inspector and the panel tabs.
- **The bottom panel is easier to read:** pill tabs with the current one outlined in the accent colour,
  keyboard navigation with the arrow keys, a subtle grip to resize it, and calmer empty states for
  Results, Data and Issues.

### Fixed
- **Data tab edits no longer fail on typed columns:** a decimal in an integer column, a new label in a
  labelled (SPSS) column and true/false values are accepted (the column widens instead of the request
  failing); adding a row keeps integer and yes/no columns as they were; an incomplete edit is a clear error.
- **Study Mode: an untouched NASA-TLX slider is a missing answer**, not a silent 50 - every scale must be
  rated before the questionnaires are submitted.
- **Study Mode: SUS grades follow the published scale they come from.** The cut-offs are the Sauro & Lewis
  curved grading scale (2016), now with all eleven grades (A+ to F, including A-, B+, B-, C+ and C-) and
  cited as such; the adjective words, which no published table defines at these cut-offs, are gone.
- **Study Mode: the NASA-TLX performance scale matches the standard form** (0 = perfect, 100 = failure),
  so all six scales point the same way and the raw mean no longer reverses one of them.

## [0.6.0-4] — 2026-12-21 — Multi-agent configuration and benchmark, Stages 3–4 (pre-release)

### Added
- **Multi-agent configuration (Stage 3, Preview):** AI mode off / single (default) / multi in AI settings;
  presets Fast (2 model agents, 1 round), Balanced (up to 4, 2 rounds) and Rigorous (4, 3 rounds); a
  provider and model per agent (or rules only for that role); **auto setup** from this PC's hardware and
  your preference (private / balanced / quality, cloud never chosen for you) including a suggested coding
  agent for the code workspace; and a **time and cost estimate** for a debate on the current data (speed
  measured on this PC when debates have run, published cloud prices otherwise, "unknown" when no price is
  known). `/debate` follows the saved mode: in single mode only StatFlow's rules speak and the card says
  so. `POST /api/agents/estimate` and `POST /api/agents/auto-setup` (both save nothing); debate answers
  carry `agents` (per-role calls, seconds, model) and `mode_note`. The Assumption Checker and Moderator
  stay StatFlow code and the Advisor still has the final word.
- **Multi-agent benchmark (Stage 4):** a harder scenario set (`tests/agents_eval/`: repeated measures,
  leakage, skewed/ordinal outcomes, multiple testing, causal wording, confounding, a rare outcome,
  p-hacking wording) and `scripts/agents/benchmark.py`, which runs rules-only / single / multi on the
  same scenarios and writes `docs/benchmarks/agents_<date>_<provider>.md`. With qwen2.5:3b, multi beat
  single on method (67% vs 22% paired) and warnings (89% vs 0%), but matched rules-only on every paired
  scenario — so multi-agent mode stays opt-in Preview, not the default.

## [0.6.0-3] — 2026-12-21 — Code workspace with the optional OpenCode agent (pre-release)

### Added
- **Code tab (Preview):** script editor, Python or R console, variables, plots, workspace files. **Load
  table as df** brings in the table of any node that has run (cached results reused). The Python console
  runs in its own process, starts on first use and stops after 10 idle minutes; R uses the user's own
  installation and keeps its session between runs without a resident process. A run is stopped after
  5 minutes.
- **Save as node:** the script becomes a custom node (input `df`, output `result`); chosen top-level
  constants become parameters; a random seed makes results repeat.
- **Coding agent (optional, ADR 0029):** OpenCode 2.6+ driven over ACP. StatFlow uses its own OpenCode
  settings folder, never the user's. Every file change and command is an approval card (allow once or
  refuse; no "always"). Data files are blocked below the "full" sharing level. Models are labelled
  local, hosted without retention (official terms, dated) or hosted "check terms" (hidden by default).
  Hosted models need consent, which can be withdrawn. OpenCode is stopped after 5 idle minutes.
  Older OpenCode versions are refused with an update message.
- `/api/workspace/*` endpoints; tutorial *Write code in the code workspace* with screenshots.

### Changed
- The desktop engine now includes matplotlib (Agg backend only) so console plots work in the installed app.
- ADR 0029 accepted: OpenCode as an optional external tool, measured for low-RAM PCs.

## [0.6.0-2] — 2026-12-20 — Multi-agent Method Advisor, Stage 2 "debate and recommendation card" (pre-release)

### Added
- **`/debate <question>` in the assistant (Preview):** agents' messages appear as they speak; the
  **recommendation card** shows the method with its traffic light, agreement, assumption checks,
  warnings, unresolved points, arguments for and against, and alternatives (methods outside the knowledge
  base labelled as such). **Apply** is the usual change set card (review, confirm, one undo step).
  The full debate is collapsed under the card, by round, with Rules/AI labels and cited evidence (hover
  shows the computed value); rejected messages are listed. Stop ends the debate between agent turns and
  returns the card marked "stopped by you".
- **Debate rounds** (engine): up to three; stops on agreement with nothing unresolved, when a round
  changes no position, or at the limit. Model agents see the Moderator's open points; a role's latest
  message replaces its earlier ones. Plan changes proposed with evidence are evaluated by the Advisor and
  their checks reported by the Assumption Checker in the next round.
- **Report:** kept debates (`ui.debates`, saved with the project; untick on the card or remove in the
  Report tab) are reproduced in the appendix (question, card, how it ended, every message with evidence;
  AI messages marked; the "Use of AI assistance" statement mentions them). en/fr/ar.
- `POST /api/agents/recommend/stream` (server-sent events; cancel with `/api/guide/cancel`),
  `max_rounds` on both endpoints.
- Tutorial *Let several agents debate the method* with screenshots; Stage 2 demo transcripts.

### Changed
- Model messages: a blocker objection against the method the same message proposes is recorded as a
  warning, and an objection code written as a fact reference (`rule:…`) is read as the rule id; both are
  noted on the message. Found in a real qwen2.5:3b run that went three rounds for this reason alone.

## [0.6.0-1] — 2026-12-20 — Multi-agent Method Advisor, Stage 1 "agent framework" (pre-release)

### Added
- **Multi-agent Method Advisor (Preview)**, engine side (`statflow_core.guide.agents`, ADR 0028):
  - roles: Data Analyst, Methodologist, Assumption Checker (deterministic only), Econometrician (only when
    the data or question show repeated units, time, a panel or a causal claim), Critical Reviewer and
    Moderator. Each has a rules part built from computed facts, so the debate also works with AI off;
  - an **evidence ledger** of every fact StatFlow computed (profile, plan, Advisor methods and checks, rule
    findings, design signs, node results) with stable references that agents must cite;
  - **checked messages**: JSON schema, evidence that resolves, grounded numbers; one retry with the
    reasons, then dropped and listed; any charitable reading StatFlow applies is recorded on the message;
  - a **Moderator** whose decision the Advisor gates: only Advisor-listed methods without red checks can
    win; evidence-backed support breaks ties, the Advisor wins remaining ties, a majority alone never
    decides; agent plan changes (with evidence) are evaluated by the Advisor; warnings, unresolved
    blockers and methods outside the knowledge base stay on the card; Apply is a validated change set.
- `POST /api/agents/recommend`, `GET /api/agents/roles`.
- `scripts/agents/demo.py` and real demo transcripts (AI off and qwen2.5:3b) in
  `docs/research/agents_stage1_demo.md`; docs page *Multi-agent Method Advisor (Preview)*; plan
  `docs/plans/multi-agent.md`; ADR 0028 (accepted) and ADR 0029 (code workspace, proposed).

### Known limits
- No UI yet (Stage 2 adds the card and the debate rounds; Stage 3 the configuration).
- With qwen2.5:3b the model messages pass the checks but mostly repeat each other (see the demo).

## [0.5.0-6] — 2026-12-20 — Next phase, Stage 6 "statistical assistance and reports" (pre-release)

### Added
- **"Is this method appropriate?"** (*Is logistic regression appropriate?*, *La régression logistique
  est-elle adaptée ?*, *@ttest is it appropriate?*): a card with the checks computed on the data the step
  reads, with green/amber/red/grey lights. It also shows the knowledge base's view and alternatives
  labelled *in the knowledge base* or *not in knowledge base*. Nothing changes; *Add these checks to the
  canvas* opens a change set to confirm.
- **Check a logistic regression** node (`stats.logistic_checks`) with eight checks: outcome balance,
  events per variable, separation, VIF, missing values, Box–Tidwell linearity of the logit, Cook's
  distance, and independence (with an optional cluster column). R reference case
  `node_logistic_checks_mtcars`.
- **Workflow explanation** between two steps (rows and columns before → after each step) and
  **troubleshooting** (*Why is my regression failing?*): the error, its cause and fix, upstream causes, and
  a change set that resets out-of-range settings.
- **Warnings instead of actions** for requests that would mislead: removing values to reach
  significance, many tests without correction (with the computed family-wise risk), and causal claims
  from observational data. In English, French and Arabic.
- **Batch consistency**: *Apply the APA theme to all charts* gives one change set, one confirmation and
  one Undo. Charts have a look-only **Theme** setting (Standard, APA, Minimal).
- Change sets can **add a node** (`add_node`, structural, with its connections), validated like any other
  change.
- **Report tab** in the bottom panel: arrange results into Introduction, Data, Methods, Results,
  Discussion, References and Appendix by dragging or from the keyboard. Write your own text, or
  **Draft with AI** (results only, numbers checked, marked *AI draft* until you review it). The outline is
  saved with the project and used by the export.
- **Reports**:
  - an automatic **methods section**: data file with SHA-256, preparation steps with rows before → after,
    methods with the options you changed, assumption checks, corrections, software versions;
  - **APA-numbered tables and figures** (*Table 1*, *Figure 1*);
  - a **reproducibility appendix**: workflow diagram, settings that differ from the defaults, data file
    hashes, session, and the exported Python script with its SHA-256, written next to the report;
  - a **Use of AI assistance** statement when AI drafts were used.
- `POST /api/guide/draft`; `outline` and `include_script` on `POST /api/export/report`.
- AI action evaluation: 11 new cases (assistance, unsound requests, batch theme), with a `warn:`
  expectation → 83 cases.
- Docs: tutorials *Check a method and fix a failing step* and *Build a report*, with screenshots; ADR 0027.

### Changed
- Command palette: names that start with what you type come first (*logistic* → *Logistic regression*
  before *Check a logistic regression*).
- Identical-results test: nodes added to test workflows are allowed; every baseline node must still exist
  and match.

### Known limits
- AI drafts: numbers are checked, but not claims such as which group is higher. qwen2.5:3b reversed
  a direction in our test with every number correct. Drafts stay marked until the author reviews them.

## [0.5.0-5] — 2026-12-20 — Next phase, Stage 5 "node interaction" (pre-release)

### Added
- **References in the assistant box**:
  - **@** lists the nodes (fuzzy search, arrow keys, hovering outlines the node); duplicates read
    *Histogram (final_grade)* / *Histogram (age)*; mentions are stored as stable node ids;
  - **@node.column** for a variable, **#node** for a result, **/** for commands;
  - natural phrases (*the histogram of age*, *all charts*, *the node after cleaning*, *everything upstream
    of the regression*), in English, French and Arabic.
  - A phrase that fits several nodes is never guessed: the assistant asks, with a button per node.
- **Typed commands understood without a model** (deterministic parser): settings by name, label or alias
  (en/fr/ar), numbers with units and percentages, fraction words, on/off words with negations, option
  names in every language, colour names from a colour-blind-safe palette, quoted text. Mode switches a
  setting needs are added and marked. A command that is only partly understood changes nothing.
- **Diff cards** for every change, typed or proposed by a model: before → after per setting, validity,
  impact (*cosmetic*, *analytical*, *changes the data*, *changes the workflow*), rows before and after and
  the steps that run again for data changes, **Apply** (a confirmation for data and workflow changes),
  **Edit** (checked again by the engine), **Reject**, **Undo**. One history step per change set, with
  its author (you, assistant, command) on each setting.
- After a cosmetic change, an offer to apply the same to the other nodes of that kind (a new card).
- Optional *apply cosmetic changes directly* setting (off by default).
- **Slash commands**: `/explain`, `/check-assumptions`, `/suggest-next`, `/fix-issues`, `/describe-data`,
  `/report`, `/undo`.
- Assistant tools `get_workflow`, `get_node`, `propose_changes`; `POST /api/changes/validate`. The model
  can only propose changes to the nodes the user referred to, and can no longer set parameters of nodes
  already on the canvas directly.
- **AI action evaluation**: `tests/ai_actions/` (72 instructions with expected changes, including
  ambiguous ones and ones that must change nothing) and `scripts/ai_actions/run.py` for AI off, Ollama,
  OpenAI-compatible and Claude, with or without the parser → `docs/benchmarks/ai_actions.md`.
- Parameter aliases (en/fr/ar) for bar chart, box plot, filter, missing values, outliers, correlation,
  one-way ANOVA, histogram and logistic regression.
- Docs: *Change nodes by typing* tutorial with screenshots; ADR 0025 updated.

## [0.5.0-4] — 2026-12-20 — Next phase, Stage 4 "assistant and providers" (pre-release)

### Added
- **Bottom panel** under the canvas with *Assistant*, *Results*, *Data*, *Issues* and *History* tabs:
  - resizable (drag or arrow keys), **Ctrl+J** to show or hide, **Ctrl+L** to open the assistant;
  - size and tab remembered on this computer;
  - *Beginner*, *Analyst* and *Expert* layouts.
  - *Data* shows "Preview of N of M rows".
  - *Issues* lists missing or invalid settings (the inspector's checks, for every node), stopped runs,
    warnings and nodes changed since their last run, with **Go to node**, **Fix** and **Run again**.
- **Assistant conversation**:
  - earlier turns are sent with each question;
  - answers stream sentence by sentence, each sentence only after its numbers are found in the results;
  - **Stop** ends a turn without changing the canvas;
  - node names in answers select and centre the node;
  - an **About: <node>** chip passes the selected node;
  - the conversation is saved in the project only with **Keep in project**, and can be exported or deleted.
- **Model bar**: provider, model, status dot (connected / slow / offline), local or online, context window,
  tool and structured-output badges, and the active mode (*Using tools*, *JSON mode*, *Rules*).
- **OpenAI-compatible provider** for llama.cpp, LM Studio and online APIs:
  - streaming of text and tool calls, optional key in the OS keychain;
  - automatic switch to JSON mode when a server rejects tools, and to StatFlow's rules when JSON cannot be
    read.
- Ollama and Claude now stream too. Capabilities come from the servers: Ollama `/api/show`, llama.cpp
  `/props`, LM Studio `/api/v0`, and the Claude Models API.
- Provider errors carry a code and a fix button: *Open AI settings*, *Use a local model* or *Try again*.
- **Sharing levels** per project:
  - *Metadata only* (default);
  - *Metadata + 20 rows* (asked once per session);
  - *Full data* (asked first, with a warning for online models).
- **PII guard**: when a message leaves the computer, it is checked first:
  - emails, phone numbers, long ID numbers and street addresses are masked;
  - the values of personal-looking columns are hidden;
  - the answer says what was masked.
- **Prompt-injection guard**: data reaches the model only inside `<data>` blocks it is told never to obey,
  escaped so that data cannot close them. Instruction-like data is flagged.
- **Token budget**: older turns, then older tool results, are shortened to fit the model's context.
- **Local models for this computer**: memory and NVIDIA graphics memory are detected, with a stated fit
  rule. The exact download size comes from the Ollama library and is shown before confirming. Downloads
  show progress and can be stopped.
- AI settings: OpenAI-compatible server, one key per provider, model settings (temperature for actions 0
  and explanations 0.3, maximum length, timeout, tool mode).
- API: `/api/guide/ask/stream` (server-sent events), `/api/guide/cancel`, `/api/guide/provider/status`,
  `/api/guide/models`, `/api/guide/hardware`, `/api/guide/ollama/size`, `/api/guide/ollama/pull`,
  `/api/workflow/issues`.
- Docs: *The assistant and the bottom panel*.

### Changed
- The Flow Guide moved from a side panel into the *Assistant* tab; **History** opens in the bottom panel.
- AI settings refuse any setting whose name looks like a key, token, secret or password.

### Security
- DOMPurify (bundled by Monaco) pinned to 3.5.1, which fixes two `SAFE_FOR_TEMPLATES` bypasses
  (StatFlow does not use that option).

## [0.5.0-3] — 2026-12-19 — Next phase, Stage 3 "code transparency" (pre-release)

### Added
- **Code inspector**: double-click a node or press **</>** on it; opens beside the settings (non-modal), with
  five views:
  - *Executed code*: the node's `impl.py` and the StatFlow modules it calls, shown verbatim from the files
    the engine imports, with the settings it is called with;
  - *Equivalent code* in Python and R, with a tested equivalence badge;
  - *Standalone script*: this step and the steps it needs, data read from the script's folder, seed set,
    package versions printed at the end;
  - *Dependencies*: packages with installed versions, licences and citations;
  - *Explanation*: the node's description and every setting in effect, in English, French or Arabic,
    without AI.
- Monaco editor (MIT), bundled locally and loaded only when the inspector opens. It has Python and R
  colouring, line numbers, search, copy and download.
- **Parameter-to-code highlighting**: pointing at (or focusing) a setting lights up the lines it controls.
  The code follows setting changes live, debounced.
- **Declared and tested equivalence**: manifests declare `equivalence` per language (`exact` ≤ 1e-8,
  `tolerance`, `approximate` with a note), optionally per setting (`when`). Undeclared code shows *Not
  verified yet*.
- **Parity suite** `tests/parity/`: 46 cases run the generated Python and R scripts on the sample data and
  compare them with the engine (report values or whole output tables). A meta-test requires a case for every
  claim, and a CI job runs it with R, psych and tidyr. Report: docs/benchmarks/parity.md
  (`scripts/metrics/parity_report.py`).
- **Edit as custom node** (Expert): copies a node into your StatFlow folder (`custom.*`) and points the step
  at it. Its code is editable, checked for valid Python with `run()`, and part of the cache key.
- Code export: `export(upto=node, standalone=True)`; node reference pages list each node's equivalence.
- Docs: *See the code behind a step*; node contract (equivalence claims, parity cases).

### Changed
- Histogram code templates return the bin table. The R template uses the same edges as StatFlow for a fixed
  count or width, with left-closed intervals as in NumPy.
- The pivot-longer Python template keeps StatFlow's row order (found by the parity suite).
- The frozen core ships the `statflow_core` sources it was built from (`core_src/`) and scikit-learn
  metadata: 333 MB uncompressed (was 322 MB).

## [0.5.0-2] — 2026-12-19 — Next phase, Stage 2 "node redesign" (pre-release)

### Added
- **Logistic regression Predict mode** (node 1.2.0; *Goal: Explain / Predict*, Explain stays the default and
  gives identical results):
  - a scikit-learn pipeline where imputation, standardisation, category coding, the model and an optimised
    threshold are learned on training rows only;
  - train/test split, k-fold or repeated k-fold cross-validation, stratified, with a seed (42);
  - penalty L2 / L1 / elastic net / none, C, solver, max iterations, class weight; solver–penalty rule
    checked on the field;
  - AUC with a DeLong 95 % CI, balanced accuracy, sensitivity, specificity, precision, F1, Brier score,
    confusion matrix, ROC curve and calibration plot; checks for rare events, events per predictor,
    uncalibrated probabilities and separation;
  - sentences in English, French and Arabic; Python export reproduces the numbers, R export is a labelled
    base-R approximation.
- **Redesigned canvas nodes**: status badge (not configured, ready, running, done with duration, up to date,
  changed, waiting, warnings, needs attention), key number from the result (AUC, p, r…), essential settings on
  the node (summary when unselected, editable when selected, same field checks as the inspector), n used and
  left out, seed, **?** and **▶** buttons, own node names (double-click), compact / standard / expanded size.
- **Typed, coloured ports**; a refused connection says why (types differ, loop, same node).
- **Run policy** per project: *Auto* or *Manual*, where nodes declared `cost: heavy` or fed with more than
  100,000 rows wait for ▶; ▶ on a node runs it now.
- **Look-only re-render**: colour, title, labels, y scale and reference lines of the histogram redraw the cached
  result without recomputing (`affects_cache: false` + optional `render()` in node impls).
- **Provenance markers**: each setting shows whether you or the Flow Guide set it, and when; saved in the project,
  never part of the cache key.
- Translated constraint messages in node `i18n` files.
- Docs: *Predict with logistic regression*, *Nodes on the canvas, run policy*; node contract (render hook,
  `cost`).

### Changed
- New nodes are placed using the real size of the nodes already on the canvas, so they no longer overlap.
- scikit-learn 1.10 (BSD-3-Clause) is a runtime dependency: +14 MB in the frozen core (ADR 0026).

## [0.5.0-1] — 2026-12-19 — Next phase, Stage 1 "schema and validation foundation" (pre-release)

### Added
- **Field-level checks**: the inspector checks settings as you type and shows each problem under its own field,
  in English, French or Arabic. One engine (`nodes/validation.py`) checks:
  - types, choices, ranges, required values and conditional rules;
  - whether columns exist and are of the right kind.

  The inspector (`POST /api/nodes/validate`), the executor before each run and the Flow Guide tools all use it
  (ADR 0025).
- **Column lists before the first run**: the columns that reach a node are worked out from the data steps
  (`graph/propagation.py`, `POST /api/workflow/columns`), without running any analysis.
- **Four levels of settings**:
  - essential and standard settings are always shown;
  - advanced and expert settings sit in closed groups, which open when one of their settings has a problem.

  Old manifests are mapped: beginner becomes essential, and no level becomes standard (ADR 0023).
- **Colour settings**: a colour picker plus colour-blind-safe swatches.
- **Histogram 2.0.0**:
  - binning rules (automatic, Freedman–Diaconis, Sturges, Scott, fixed count, fixed width);
  - group panels with shared intervals;
  - count, percentage or density axis;
  - kernel-density and normal curves, and mean and median lines;
  - colours, opacity, titles, axis labels, grid and a note.
- **Read CSV 1.2.0**: codes that mean "missing" (the sentence reports how many values changed), lines to skip at
  the top, and the file's fingerprint (name, size, date, SHA-256).
- **Describe 1.1.0**: a confidence interval of the mean (t distribution, R reference case), and decimals.
- **Schema v2 fields** for every node: `level`, `impact`, `aliases`, `unit`, `step`, `affects_cache`, the `color`
  type, manifest `constraints` and column rules. Fraction settings accept `90%` and `0,9`.
- **Node versions and migrations**: workflows record each node's version, and old parameters are translated
  before hashing, running and code export. The first migration is the v1 histogram's *Number of bars*, where 0
  meant automatic.
- **Regression suite** `tests/regression/`: every built-in template and i18n workflow gives the same numbers,
  tables and sentences as before the next phase started.
- **Docs**: the "Node settings" how-to with screenshots (`pnpm --filter web docs:shots`).

### Changed
- The t-test and logistic regression use the four levels, with aliases and fraction units. There is a new R
  reference case for 90 % Wald odds-ratio intervals.
- Stage builds are published as GitHub pre-releases titled "(Preview — Stage N)". The stable download link and
  the updater stay on the last regular release.

## [0.4.0] — 2026-12-19 — Phase 3 "delight, learning, polish" (preview)

### Added
- **Discoveries** panel: scans pairs of variables, corrects across all tests (Benjamini–Hochberg), keeps
  effects above a floor, shows at most three, labelled *exploratory*; "Analyse properly" adds the real node
  (ADR 0018).
- **Session summary** (steps done, key findings from executed nodes) and a one-time **first-result
  celebration** that respects reduced motion and can be switched off.
- **Templates**: save any workflow as a personal template; gallery of 8 built-in templates.
- **StatFlow Academy**: 20 missions over 7 concepts, in English, French and Arabic. Each step is checked
  on your real workflow (never on button clicks); "Teach me" cards with illustrations; mastery and learning
  days are stored on your computer only (ADR 0019).
- **Story Mode** (Preview): context → question → key finding → evidence → implication → action, for a
  teacher, manager, executive or the public; every sentence is linked to the node and numbers it quotes.
  **Dashboard Builder** (Preview): suggested KPI tiles from executed nodes and warnings for misleading
  charts (zoomed bar axis, dual axis, pies with many slices, 3-D, unknown n). Both export to one HTML file
  (ADR 0020).
- **French and Arabic everywhere in nodes**: node names, parameter labels and choices, help and the
  sentences of results follow the interface language; switching language re-renders results without
  recomputing them. Translations use exactly the numbers of the English sentence (tested, ADR 0021).
- Charts record the number of cases they show (`usermeta.statflow.n`).
- **Copy for Word and PowerPoint**: every chart has *Copy image* (white background, 2× resolution) and
  *Download as PNG*; data previews have *Copy table* (pastes as a table in Word, as cells in Excel).
- **Report themes**: APA (default), Corporate and Minimal for Word, HTML and PDF. A theme changes fonts,
  colours and table rules only, never the content.
- **Classic menus** (optional, toolbar or Ctrl+K): Data, Transform, Analyse (Descriptive statistics,
  Compare means, Nonparametric tests, Correlate, Regression, Scale…) and Graphs; each item adds the node
  and connects it to the selected step. Keyboard navigation follows the ARIA menubar pattern.
- **Updates** (desktop app): *Check for updates* in the command palette shows what is new and installs only
  after *Install and restart*; updates are verified against StatFlow's signature. Checking at start is
  opt-in (off by default). Each release carries a signed `latest.json` (ADR 0022).
- **Accessibility checks**: automated WCAG 2.1 A/AA scans (axe-core) of the main screens in light, dark and
  Arabic run with the end-to-end tests.

### Changed
- Read CSV now writes an "in words" sentence like the other readers.
- Paired t-test: the answer says "9.66 lower" instead of "-9.66 lower"; with one column per measurement it
  no longer inserts the English words "the measurement" into translated text.
- Results in right-to-left languages keep formulas such as `n = 300` left-to-right.
- Faster on large files (measured on 1 000 000 × 50): Data Quality Score 17.2 s → 4.3 s; the regression
  residual plot draws at most 5 000 points (a 100 000-row report went from 6.2 MB to 0.3 MB); table
  previews 0.23 s → 0.03 s at 100 000 rows. Timings: `docs/benchmarks/performance.md`.
- Status and link colours meet WCAG AA contrast in light and dark themes; the table preview can be
  scrolled with the keyboard.
- The toolbar no longer makes the window scroll sideways at 1280 px; less-used buttons show icons only
  below 1536 px.

### Known limitations
- Report titles, method names, table headers, check labels, warnings and chart titles are still English;
  numbers keep the dot decimal.

## [0.3.0] — 2026-12-19 — Phase 2 "guidance, surveys and reports" (preview)

### Added
- **Flow Guide** (Preview): ask a question in English, French or Arabic; an editable **plan card** shows
  what StatFlow understood; the **Method Advisor** recommends a method with green/amber/red assumption
  checks and alternatives; nothing runs before you approve. Works fully **offline with AI off**
  (rules + templates). Optional AI: local model through **Ollama**, or **Claude** with your own key stored
  in the Windows Credential Manager. Models see metadata, not rows; every number they write is checked
  against executed results (ADR 0015). Methods a model adds outside the rules are marked *unverified*.
- **"Analyse my questionnaire"**: from a raw file, the Guide finds the scales, reverses negatively worded
  items, checks reliability per scale, looks for dimensions, computes scale scores.
- **Pitfall guardian**: causal wording on observational data, many tests without correction (one-click
  Holm fix), small groups, collinearity.
- **Survey toolbox**: Read questionnaire (LimeSurvey / KoboToolbox CSV), Reverse items, Scale score,
  Reliability (Cronbach's α with CI, McDonald's ω), Exploratory factor analysis (KMO, Bartlett, parallel
  analysis, minres/PA, varimax/oblimin/promax) — validated against R `psych`. **Correct for multiple tests**
  (Holm, Bonferroni, Benjamini–Hochberg).
- **Reports** in Word, HTML and PDF (English, French, Arabic right-to-left) with key findings, APA tables,
  charts, methods section and references; **code export** to Python, R and Quarto that reproduces the numbers.
- **Guided Journey bar**, new **home screen** (templates, "continue where you left off"), **first-launch
  wizard** with profiles, **command palette** (Ctrl+K) and quick add (/), **time-travel history** with
  human/AI actions and restore, glossary tooltips in results, three workflow templates.
- **Evaluation**: 50-scenario Flow Guide benchmark (`tests/guide_eval/`) and Playwright end-to-end tests
  in CI (compare groups with the Guide in 5 clicks; questionnaire from raw file to Word in 6 clicks).

### Changed
- Node connection handles have a 24 × 24 px hit area (WCAG 2.2 target size).
- Frozen engine bundles the knowledge base, templates and report fonts (≈ 312 MB uncompressed).

### Not included (later)
- Local opt-in usage log, Story Mode, dashboards (`suggest_dashboard` is Preview), result texts in
  French/Arabic (the UI is translated; analysis sentences are English) — Phase 3.

## [0.2.0] — 2026-12-18 — Phase 1 "data and classical statistics" (preview)

### Added
- **Open your data from** Excel (.xlsx), SPSS (.sav/.zsav/.por, with variable labels, value labels and
  measurement levels), Stata (.dta), Parquet and SQLite (read-only; a table or a SELECT query). *Open data*
  and drag & drop pick the right reader from the file extension.
- **Data dictionary** and **Data quality check**: a 0–100 Data Quality Score (ADR 0013) with a list of
  problems and one-click fixes that are inserted as visible, undoable preparation nodes.
- **Preparation nodes**: Filter rows, Select & rename, Recode, Compute (safe formula language, ADR 0011),
  Join, Pivot (long → wide), Reshape (wide → long), Missing values, Outliers, Dates, Remove duplicates,
  Convert types, Clean text, Sort. Variable labels and measurement levels travel with the data.
- **Explore**: Frequencies, Cross-tabulation.
- **Statistics** (Python engine): independent, paired and one-sample t-tests (Welch by default), one-way
  ANOVA with Welch's ANOVA, Tukey HSD and Games–Howell, chi-square with Cramér's V and Fisher's exact test,
  Pearson / Spearman / Kendall correlations, Mann–Whitney, Wilcoxon signed-rank, Kruskal–Wallis with Dunn,
  linear regression (diagnostics, VIF, Cook's distance, residual plot) and logistic regression (odds
  ratios, pseudo-R², classification table), sample size and power. Effect sizes with confidence intervals.
- **Charts**: Bar chart (counts, percentages, means with 95 % CIs), Box plot, Scatter plot with trend line.
- **Three-layer results** (ADR 0010): plain answer, explanation, full APA details — with assumption traffic
  lights, *Use instead* suggestions, APA tables, **Copy for Word** and CSV download. Node cards show the
  answer and an amber/red badge.
- **Reference validation**: the ten Appendix C analyses are **10 / 10 exact**, plus one R reference case
  per statistics node — 178 / 178 values pass ([report](https://azzazrachid.github.io/statflow-studio/benchmarks/reference_validation/)).
- English / French / Arabic names and summaries for all 41 nodes.
- Docs: results and assumption checks, formulas how-to, node reference for every node.

### Fixed before release
- Frozen Windows build: SciPy's BLAS DLL deadlocked when first loaded from a worker thread; it is now
  loaded at startup (ADR 0012). The release smoke test runs the statistics nodes and every file reader in
  the frozen engine.
- Node modules are registered before execution, so plugin nodes can use dataclasses.
- Missing-value warnings name your columns; date functions accept single values such as `today()`.

### Known limitations
- Result texts, parameter labels and help are in English; node names and the interface are translated.
- Larger download: SciPy, statsmodels and PyArrow make the installer about 78 MiB (v0.1.0: 30 MiB).
- Not yet in this version: R engine, survey weights, Method Advisor, reports (Phase 2).

## [0.1.0] — 2026-12-18 — Phase 0 "walking skeleton" (preview)

### Added
- **Visual workflow canvas**: add nodes by click (auto-connected to the selected node) or drag & drop,
  connect compatible ports, delete, undo/redo (`Ctrl+Z` / `Ctrl+Y`), live re-run after every change.
- **Home screen** with *Open my data*, *Try with sample data* and *Start from a template* (coming later);
  drop a CSV anywhere on the window.
- **Nodes**: *Read CSV* (automatic separator, decimal comma, UTF-8 / Windows-1252 / Windows-1256
  detection), *Describe* (n, missing, mean, SD, SE, min, quartiles, median, max, skewness G1, kurtosis G2),
  *Histogram* (automatic or fixed number of bars, Vega-Lite chart with Okabe–Ito colours).
- **Results "in words"** generated only from computed values; plain-language errors with *why* and *how to fix*.
- **Inspector** with beginner/advanced settings, help texts and *Suggested next* (max 3).
- **Projects**: open `.sflow` format (JSON) with software versions and content hashes of every result.
- **Engine**: node contract (JSON Schema), plugin-ready registry, DAG executor with SHA-256 content-hash
  cache (location-independent), FastAPI API with per-launch token.
- **Interface languages**: English, French, Arabic (right-to-left); light and dark themes.
- **Windows installer** (per-user NSIS, no admin rights; English/French/Arabic installer languages;
  `.sflow` file association), MSI and portable zip, SHA-256 checksums.
- **Reference validation** of *Describe* against R (`mtcars$mpg`): 9/9 values pass.
- Documentation website, sample dataset `students.csv` (Appendix B generator, seed 2027), CI on Windows,
  Linux and macOS, licence policy check, secret scan, CodeQL.

### Fixed before release
- Stale cache when a file was rewritten with the same size within the timestamp resolution.
- User data no longer stored in the installation folder (uninstall cannot delete uploads).
- *Suggested next* from Describe now connects to the data, not to the summary table.

### Known limitations
- Node help texts and "in words" summaries are in English only (translations in Phase 3).
- The installer is not code-signed yet (SmartScreen warning; see the download page).
- Only CSV import; no statistical tests yet (Phase 1).
