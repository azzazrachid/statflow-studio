# 0009 — Phase builds are normal GitHub releases labelled "Preview"

**Context.** §11.4 asks for phases 0–3 to be published as GitHub *pre-releases*, and §11.3 asks for a stable
link `releases/latest/download/StatFlow-Studio-Setup-x64.exe` used by the website and README. GitHub's
`releases/latest` ignores pre-releases, so that link returned 404 for v0.1.0 (verified).

**Decision.** Phase builds (0.x) are published as normal releases marked *latest*, with "(Preview)" in the
title and a Preview notice at the top of the release notes; the app itself shows a "Preview" badge.

**Consequences.** The Download button always works. Users are still told clearly that 0.x versions are
previews. From v1.0.0 the "(Preview)" label disappears.
