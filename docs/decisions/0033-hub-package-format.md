# 0033 — Hub package format and trust badges

**Status.** Accepted (2026-12-22), Hub/Research phase.

## Context

StatFlow Hub shares ready-made workflows. A package must be safe to install, say what it needs, and stay
simple to contribute.

## Decision

- A package **is a `.sflow` project** (no new archive format) plus metadata in `hub/index.json`: id,
  title, description, category, methods, keywords, author, version, minimum app version, example data,
  expected outputs and badges.
- **Compatibility is checked before installing**: every node type must exist in the registry, and the app
  version must be at least `min_app_version`; otherwise the install is refused with the missing items.
- **Installed copies live in `<user data>/hub`** with an `installed.json`; reinstalling updates in place;
  uninstalling removes both.
- **Badges**: `official` (published with StatFlow), `verified` (reviewed by the maintainers), `community`
  (contributed, not reviewed). They are metadata until the community repository exists.
- The **index is local** in this slice; fetching a remote index will be an explicit user action with
  checksum verification.

## Consequences

No new format to maintain, and every template can become a package. Ratings, collections and a web
marketplace can be built around the same metadata. A package can only contain node types that exist, but
its parameters are not reviewed: the user still sees the workflow before running it, and runs go through
the same validation as any other workflow.
