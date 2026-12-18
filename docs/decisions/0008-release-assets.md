# 0008 — Own release script for exact asset names

**Context.** `tauri-action` uploads bundles with the product name, which contains a space; GitHub turns it
into a dot (`StatFlow.Studio_…`). §11.3 requires `StatFlow-Studio_<v>_x64-setup.exe` and a stable
`StatFlow-Studio-Setup-x64.exe` for `releases/latest/download/…`.

**Decision.** `release.yml` runs `pnpm tauri build` and then `scripts/release/post_release.py --publish`,
which copies/renames the bundles, builds the portable zip, writes `SHA256SUMS.txt`, creates the release
(pre-release for `v0.*`) with notes from `CHANGELOG.md`, and uploads every asset.

**Consequences.** The same script can publish a locally built release if CI is unavailable. Release notes
come from the curated CHANGELOG; automatic notes from Conventional Commits (git-cliff) may be added later.
