# 0027 — Statistical assistance from executed checks; report outline; AI drafts marked

**Context.** Stage 6 of the next-phase brief (§4.5, §8) asks the assistant to judge whether a method fits
the data, explain the workflow, troubleshoot and refuse unsound requests, and asks for a report builder
with an automatic methods section, numbered tables and figures, a reproducibility appendix, and clear
marking of AI-written text.

**Decision.**
- **Checks are nodes.** Appropriateness questions run a check node, `stats.logistic_checks` for logistic
  regression (outcome balance, events per variable, separation, VIF, missing values, Box–Tidwell, Cook's
  distance, independence), or the method's own assumption checks. They run on the data the model reads,
  in a temporary workflow, through the executor and its cache. Every number on the card comes from the
  node's `values`, and the node has an R reference case. The assistant never changes the model. It offers
  a validated `add_node` change set that the user confirms (structural impact).
- **Alternatives say where they come from:** "in the knowledge base" or "not in knowledge base", and
  "available" when a node exists. Nothing is recommended from outside the knowledge base.
- **Unsound requests** (p-hacking, many uncorrected tests, causal claims from observational data) are
  detected by deterministic patterns in en/fr/ar. They get a warning with alternatives and no change set.
  The number of tests and the family-wise error risk are computed, not estimated.
- **Batch consistency** uses the existing change-set path: one validated set and one history step.
- **Charts get a look-only `theme` setting** (standard/APA/minimal). It is applied to the Vega-Lite spec,
  "standard" leaves the spec unchanged, and existing results stay identical without a version bump.
- **Report outline.** A project-level `ui.report` outline (sections, chosen node parts, author text with
  `ai` and `reviewed` flags). `build_document(outline=None)` keeps the previous default layout and
  headings. Methods, data, references and appendix are built only from the workflow and its run: file
  SHA-256, rows before → after, options that differ from defaults, checks, corrections, package versions.
  The workflow diagram is drawn server-side with matplotlib (already a dependency). The exported Python
  script is written next to the report, and the appendix cites its SHA-256.
- **AI drafts.** `/api/guide/draft` sends only analysis results (no rows) wrapped as data. The text goes
  through number grounding: one rewrite request, then ungrounded sentences are removed. Unreviewed drafts
  are prefixed in the document, and a closing statement names the AI-assisted sections.

**Consequences.** One more node (48 in all). Regression baselines allow new nodes in test workflows, but every
baseline node must still match. Reports gain a diagram image and a settings table: existing report tests
were updated for the extra picture.

**Status (Stage 6, 0.5.0-6).** Implemented.
