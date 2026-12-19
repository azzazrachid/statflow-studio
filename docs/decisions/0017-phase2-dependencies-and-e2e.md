# 0017 — Phase 2 dependencies and end-to-end tests

**Decision.** Runtime additions: `python-docx` (MIT), `fpdf2` (LGPL-3.0), `uharfbuzz` (Apache-2.0),
`jinja2` (BSD), `anthropic` (MIT), `keyring` (MIT), `jsonschema` (MIT) — all allowed by ADR 0007 (the
licence check passes). The frozen core lists them as hidden imports, bundles `knowledge/`, `templates/`,
report fonts and CSS, and copies package metadata for versions quoted in reports and keyring entry points.
The sidecar smoke test now also runs the three templates, the Guide (AI off), the keychain backend and
Word/HTML/PDF/code exports.

UI gates are tested with Playwright (`apps/web/e2e`, CI job *End-to-end*): compare two groups with the
Guide in ≤ 6 clicks and first value < 90 s; the questionnaire path from a raw file to a Word report.

Survey statistics (Cronbach's α with CI, McDonald's ω, EFA with KMO, Bartlett, parallel analysis,
minres/PA extraction, varimax/oblimin/promax) are StatFlow's own code on NumPy/SciPy — no GPL
dependency — validated against R `psych`/`GPArotation` (`scripts/reference/r_reference_survey.R`, six
reference cases).

**Consequences.** Frozen core ≈ 312 MB uncompressed (Phase 1: 274 MB). The installer size is measured at
release and must stay < 200 MB.
