# 0003 — `.sflow` project format v1

**Context.** Projects must be open (no lock-in, §6.3), diff-able, and support the identical re-run check
(H3).

**Decision.** `.sflow` v1 is a UTF-8 JSON document: `format: "statflow-project"`, `format_version: 1`,
`title`, `app_version`, `created`, `modified`, `environment` (versions of core, Python, pandas, numpy, OS),
`workflow` (nodes with type/params/position, edges with ports), `result_hashes` (node id → content hash of
the last result) and free `ui` state. Files are written atomically (temp file + rename). Bundled sample
files are referenced as `sample://<name>`; file contents — not paths — enter the hash, so a project moved
to another folder or computer re-runs with identical hashes (tested).

**Consequences.** Data are not embedded in v1. A later version may become a zip container (workflow JSON +
optional data snapshot) — readers must check `format_version` and refuse newer versions with a clear message.
