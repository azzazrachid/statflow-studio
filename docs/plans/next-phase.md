# Next phase — AI assistant, schema-driven nodes, verified code (plan)

Brief: `STATFLOW_NEXT_PHASE_PROMPT_v2.md`. Stage 0 (this document) approved on 2026-12-19. Each stage ends
with green tests, docs, a pre-release with the Windows installer, and a stop for "continue".

## 1. Current architecture (what exists, v0.4.0)
- **Node contract** (`toolboxes/<tb>/nodes/<node>/node.yaml` + `impl.py`, validated by
  `core/statflow_core/nodes/schema/node.schema.json`). Parameters already declare `type` (string, integer,
  number, boolean, enum, file, column, columns, level), `default`, `required`, `minimum`/`maximum`,
  `options`/`option_labels`, `level` (beginner/expert), `visible_if`, `column_kind`, `from_input`,
  `levels_from`. 47 built-in nodes, translations in `i18n/{fr,ar}.yaml` (ADR 0021).
- **Executor** (`graph/executor.py`): topological order, content hash
  `SHA-256(type‖version‖canonical(params)‖file fingerprints‖parent hashes)`, in-memory cache, results with
  previews; language-neutral hashes. Workflow nodes store `id, type, params, position, label` — **no node
  version**.
- **Projects** (`project/sflow.py`): `.sflow` v1 JSON with `format_version`, environment info; no migrations.
- **UI** (`apps/web`): Zustand store with an undo history that records the actor (user / AI); Inspector
  renders parameters from manifests (`isVisible`, `columnChoices`); column dropdowns use the **last run's**
  output preview, so they are empty before the first run.
- **AI** (`guide/`): Flow Guide with tools (`profile_data`, `propose_plan`, `recommend_methods`, `add_node`,
  `connect_nodes`, `set_parameters`, `run_workflow`, `explain_result`, …), deterministic agent (AI off),
  providers Ollama and Anthropic (key in OS keychain), number grounding, metadata-only by default.
- **Code export** (`codegen/`): workflow → Python / R / Quarto from each node's `code_template`; generated
  Python and R scripts are executed in tests and reproduce StatFlow's numbers.

## 2. Reusable components
Manifest + JSON schema, `visible_if`, levels, column parameters, executor and cache, undo history with
actor, Guide tools and grounding validator, keychain storage, provider layer, Method Advisor and pitfalls,
code templates and the R/Python execution tests, report renderer, i18n machinery.

## 3. Gaps
| Brief | Gap |
|---|---|
| §5.1 schema | no `impact`, `aliases`, `unit`, `step`, `constraints`, `affects_cache`, colour type, 4 levels, node version in workflows, migrations |
| §5.1 columns | no propagation of column schemas without running |
| §10.2 validation | validation only in node impls (at run time) and loosely in the UI |
| §6 code | executed code is `impl.py`, shown code is the export template: not the same thing |
| §5.5 logistic | inference only; no Predict mode (needs scikit-learn) |
| §2 / §3 / §4 | Guide is a side panel; no dock, `@`/`#` references, change sets, diff cards, OpenAI-compatible provider, PII guard, sharing levels, streaming |
| §8 | report builder outline, reproducibility appendix, AI-draft marking |

## 4. Decisions (ADRs)
- **0023** Parameter schema v2 and node migrations (extend, do not replace).
- **0024** Executed code is a pure node function shown verbatim; equivalent code has a tested equivalence level.
- **0025** One parameter validation engine (Python) for UI, API, AI and parser; change sets; schema propagation.
- **0026** AI providers (add OpenAI-compatible) and scikit-learn for Predict mode with leakage-safe pipelines.

## 5. Stages and files
**Stage 1 — schema and validation foundation**
- `nodes/schema/node.schema.json`: v2 fields (`level` essential/standard/advanced/expert with old values
  accepted, `impact`, `aliases`, `unit`, `step`, `affects_cache`, `color` type, manifest `constraints`).
- `nodes/validation.py` (new): `validate_params(manifest, params, columns=None) → issues`; used by
  `POST /api/nodes/validate`, by the executor before running a node, and by Guide `set_parameters`.
- `graph/model.py`: optional node `version`; `project/migrations.py` (new): per node-type migrations,
  idempotent, applied when a workflow is run or a project opened.
- `graph/propagation.py` (new): output column schemas without executing (reader header sniff,
  pass-through / add / select rules declared in manifests, cached results as fallback);
  `POST /api/workflow/columns`. UI column dropdowns use it before the first run.
- Port five nodes: Read CSV (missing codes, skip rows, fingerprint), Histogram (binning rule, y scale,
  overlays, colours, titles, grid, caption; v2 with migration), Describe (CI, decimals), t-test
  (annotations), Logistic regression (confidence level; annotations). All other nodes get `impact` and
  mapped levels automatically.
- UI: validation messages on the exact field; colour picker; levels essential/standard/advanced/expert.

**Stage 2 — node redesign**: widgets from schemas inline on nodes (essentials), status badges, typed coloured
ports, provenance markers, compact/standard/expanded, run policy, cosmetic re-render without recompute
(`affects_cache: false` + `render()`), Logistic regression Predict mode (scikit-learn pipeline).

**Stage 3 — code transparency**: code inspector (executed / equivalent / standalone / dependencies /
explanation), Monaco lazy-loaded, equivalence badges, `tests/parity/`.

**Stage 4 — assistant dock and providers**: bottom dock (Ctrl+J, Ctrl+L), model selector with capabilities
and hardware hints, OpenAI-compatible provider, sharing levels, PII and prompt-injection guards, streaming.

**Stage 5 — node interaction**: `@`/`#`/`/` references and resolver, context manager tools, change-set
protocol with diff cards and impact levels, deterministic alias/unit parser, `tests/ai_actions/` (≥ 60).

**Stage 6 — statistical assistance and reports**: appropriateness checks through the Advisor, workflow
explanation between nodes, troubleshooting, batch consistency, report builder with methods section and
reproducibility appendix.

**Stage 7 — extend and harden**: remaining schemas of §5.6 (decision tree, k-means, PCA, survival need new
reference cases), full §11 test families, performance targets, accessibility, docs.

## 6. Migration plan
Workflows without node versions are "legacy"; migrations run in order and are idempotent. Every built-in
template, the i18n workflows and saved test projects are run before and after: outputs must be identical
(regression test). Manifest `level: beginner` is read as `essential`, absent as `standard`.

## 7. Test plan
Schema meta-tests (every manifest, defaults valid), validation tables per ported node, migration and
regression tests, propagation tests (columns equal to the executed output where rules exist), API tests,
Vitest for field-level messages, Playwright for configuring a node before the first run. Later stages add
parity, leakage, AI-action, grounding, privacy and prompt-injection suites (§11).

## 8. Risks
Scope (seven stages; Stage 7 adds statistical nodes needing reference values) · small local models may miss
AI-action targets (the deterministic parser is the safety net) · scikit-learn adds ≈ 40 MB to the frozen
core and needs PyInstaller hidden imports · Monaco adds ≈ 3 MB (lazy-loaded) · keeping old projects
numerically identical while nodes gain parameters.
