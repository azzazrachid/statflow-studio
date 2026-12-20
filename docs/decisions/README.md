# Architecture Decision Records

Short records of decisions that are hard to reverse (format: context → decision → consequences).

| # | Decision | Status |
|---|---|---|
| [0001](0001-python-package-layout.md) | Python package lives in `core/statflow_core` | Accepted |
| [0002](0002-toolbox-layout.md) | Node manifests in `toolboxes/<tb>/nodes/<node>/`, loaded by file path | Accepted |
| [0003](0003-sflow-format.md) | `.sflow` v1 is a UTF-8 JSON document | Accepted |
| [0004](0004-sidecar-protocol.md) | Sidecar protocol: random port, per-launch token, stdin-EOF shutdown | Accepted |
| [0005](0005-charts.md) | Charts are Vega-Lite specs computed in Python, rendered CSP-safe | Accepted |
| [0006](0006-phase0-dependencies.md) | No PyArrow/Polars/DuckDB in Phase 0 | Superseded by 0012 |
| [0007](0007-licence-policy.md) | Runtime dependency licence policy | Accepted |
| [0008](0008-release-assets.md) | Own release script for exact asset names | Accepted |
| [0009](0009-preview-releases.md) | Phase builds are normal releases labelled "Preview" (stable link) | Accepted |
| [0010](0010-results-contract.md) | Analysis results are three-layer `report_block`s | Accepted |
| [0011](0011-expression-language.md) | Safe AST-whitelist expression language for Filter/Compute | Accepted |
| [0012](0012-phase1-dependencies.md) | Phase 1 dependencies, frozen-build fixes and size | Accepted |
| [0013](0013-data-quality-score.md) | Data Quality Score definition | Accepted |
| [0014](0014-knowledge-base-rules-engine.md) | Knowledge base and rules engine have the final word | Accepted |
| [0015](0015-flow-guide.md) | Flow Guide: tools only, grounded numbers, keys in the OS keychain | Accepted |
| [0016](0016-reports-and-code-export.md) | Reports and code export from the same results | Accepted |
| [0017](0017-phase2-dependencies-and-e2e.md) | Phase 2 dependencies and end-to-end tests | Accepted |
| [0018](0018-discoveries.md) | Discoveries are exploratory and FDR-controlled | Accepted |
| [0019](0019-academy.md) | Academy missions are checked on the real workflow | Accepted |
| [0020](0020-story-and-dashboard.md) | Story Mode and Dashboard Builder quote executed nodes only | Accepted |
| [0021](0021-node-translations.md) | Node texts and result sentences in French and Arabic | Accepted |
| [0022](0022-updater-and-signing.md) | Signed updates from GitHub Releases; no Windows code signing yet | Accepted |
| [0023](0023-parameter-schema-v2.md) | Parameter schema v2 and node migrations | Accepted |
| [0024](0024-executed-and-equivalent-code.md) | Executed code shown verbatim; tested equivalence levels | Accepted |
| [0025](0025-validation-change-sets-propagation.md) | One validation engine, change sets, column propagation | Accepted |
| [0026](0026-providers-and-predict-mode.md) | OpenAI-compatible provider; scikit-learn for Predict mode | Accepted |
| [0027](0027-assistance-and-report-builder.md) | Statistical assistance from executed checks; report outline; AI drafts marked | Accepted |
| [0028](0028-multi-agent-method-advisor.md) | Multi-agent Method Advisor: roles over existing tools, evidence ledger, Advisor-gated consensus | Accepted |
| [0029](0029-code-workspace.md) | AI code workspace and OpenCode | Accepted |
