# 0028 — Multi-agent Method Advisor: roles over existing tools, evidence ledger, Advisor-gated consensus

**Context.** The multi-agent brief asks for specialised agents that debate the analysis plan and agree
on a method, while deterministic engines compute and the Method Advisor keeps the final word (ADR 0014).

**Decision.**
- Agents are roles over the existing Guide tools and engines, not new capabilities. No agent computes
  statistics or edits the workflow; Apply is a change set the user confirms (ADR 0025).
- Each role has a deterministic part; a model part is added only when a model is configured. AI-off
  multi-agent mode therefore produces a real (if terse) debate from rules alone.
- Messages follow a JSON schema (role, round, claim, method, plan changes, evidence references,
  confidence, objections). Invalid messages are re-asked once, then dropped and recorded.
- An evidence ledger holds every value StatFlow computed in the run under a stable reference; numbers in
  agent text must be grounded against it (existing validator) and evidence references must resolve.
- Consensus requires an Advisor-verified (plan, method) pair without red checks; support counts only
  break ties among accepted pairs, and the Advisor's choice wins remaining ties. Unresolved blocking
  objections are shown, never hidden.
- Data sharing levels, PII masking and the `<data>` wrapping apply to every agent call.

**Consequences.** Multi-agent mode can never recommend a method the Advisor rejects, so its benefit must
come from better plans, warnings and explanations; the Stage 4 benchmark decides whether it stays.

**Status (Stage 1, 0.6.0-1).** Accepted; framework implemented in Stage 1.
