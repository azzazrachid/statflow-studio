# 0005 — Charts: Vega-Lite specs computed in Python

**Context.** Charts must be reproducible (same numbers for the same data), honest, and exportable. The
desktop app runs under a strict Content Security Policy.

**Decision.** Chart nodes compute everything numeric (e.g. histogram bin edges and counts with
`numpy.histogram_bin_edges`) in Python and output a Vega-Lite v5 spec with inline values. The UI renders it
with vega-embed using `vega-interpreter` (no `eval`/`new Function`), so the CSP keeps `script-src 'self'`.
Default colours come from the Okabe–Ito palette.

**Consequences.** The chart in the app, in reports and in exported code use the same bins. Plotly.js may be
added later for 3D/interactive cases; Vega-Lite stays the default.
