# 0010 — Analysis results are `report_block`s with three layers

**Context.** §5 asks for results in three layers (plain answer, explanation, technical APA text), with
assumption checks as traffic lights, "use instead" suggestions, APA tables and Copy for Word — and §2.3
forbids any text that is not filled from real outputs.

**Decision.** Analysis nodes return a `Report` (`core/statflow_core/stats/report.py`) on a `report_block`
port. It holds: `title`, `method`, a flat `values` dict (every number the text quotes, also used by the
reference suite), the three text layers, `tables` (column key, label and a display format —
`text/int/df/num2/num3/num4/p/bounded/pct`), `checks` (green / amber / red / grey with detail and fix),
`alternatives` (`{node, label, params, reason}`), `warnings`, `citations` and Vega-Lite `charts`.

- The text layers come only from the manifest's `interpretation_template`, which may be a string or an
  object `{answer, explanation, technical}`; `ctx.report()` renders it in a sandboxed Jinja environment
  with APA filters (`num`, `apa`, `p`, `df`, `pct`, `ci()`).
- Numbers are stored raw; formatting happens at display time (Python `stats/apa.py` and the same rules in
  `ReportView.tsx`), so copying to CSV keeps full precision.
- The node's traffic light (`info.status`) is the worst check; node cards show amber/red badges.
- Alternatives whose node is a preparation step are "fixes": the UI inserts them right after the data
  source and rewires downstream steps (undoable); others are added as new analysis nodes.

**Consequences.** One renderer serves every analysis; new nodes need no UI code. Reference tests read
`values`. Translating the text layers means translating templates — planned with the Phase 2 knowledge base.
