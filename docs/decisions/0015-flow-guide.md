# 0015 — Flow Guide: tools only, grounded numbers, keys in the OS keychain

**Context.** §7.12 asks for an AI guide that never invents numbers, works offline, and protects data.

**Decision.**
- **AI off by default.** The deterministic path (rules engine + result templates) answers every request;
  a model is optional: Ollama (local) or Claude with the user's own key.
- **Tools only.** The model acts through a fixed tool list (`profile_data`, `propose_plan`,
  `recommend_methods`, `add_node`, `connect_nodes`, `set_parameters`, `run_workflow`, `explain_result`,
  `draft_story`, `suggest_dashboard` *Preview*). Arguments are validated with JSON Schema; port types are
  checked; errors go back to the model as tool results. Nothing runs without the user's approval unless
  *auto-approve* is set.
- **Metadata, not rows.** `profile_data` sends column names, labels, measurement levels and summaries;
  rows are sent only if the user enables `allow_rows`.
- **Number grounding.** Every number in model text is extracted (APA forms, `p < .001`, French decimal
  comma, thousands, percentages) and must appear in executed outputs or the data profile (with rounding,
  absolute values, ×100). Otherwise the answer is regenerated once, then replaced by the template text;
  each interception is logged to `user_data_dir()/guide/interceptions.jsonl`.
- **Secrets.** The Claude key is stored with `keyring` (Windows Credential Manager); `settings.json`
  rejects any key-like field. Provider failures fall back to the rules with a visible note.

**Consequences.** The Guide's numbers are as trustworthy as the nodes'. Small local models are slow on
CPU (≈ 2–3 min per question with qwen2.5:3b on the development laptop) — documented in the benchmark.
