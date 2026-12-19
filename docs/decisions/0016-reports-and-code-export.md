# 0016 — Reports and code export from the same results

**Context.** §8 asks for Word/HTML/PDF reports and R/Python/Quarto code that reproduce the analysis.

**Decision.** `reports.document.build_document` turns a run into a neutral document model (key findings,
data, results with APA tables and charts, methods with package versions, references). Renderers:
python-docx (Word), Jinja2 sandboxed templates (HTML, `report.css`), fpdf2 + uharfbuzz with bundled Noto
Sans / Noto Sans Arabic (PDF, right-to-left paragraphs for Arabic). Charts are rendered to PNG in the UI
from the same Vega-Lite specs. Code export emits a script per node from templates; the test suite runs the
Python and R scripts and compares their numbers with the engine's.

**Consequences.** One source of truth for numbers; fonts (OFL) add ≈ 1.5 MB to the build.
