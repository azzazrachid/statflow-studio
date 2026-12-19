# 0022 — Signed updates from GitHub Releases; no Windows code signing yet

**Context.** Phase 3 asks for auto-update from GitHub Releases, signed, and for Windows code signing "if
available". Two different signatures are involved:

- the **update signature** (minisign, Tauri updater): proves an update was built by this project's release
  workflow; the app refuses an update whose signature does not match the public key built into it;
- **Authenticode code signing**: lets Windows show a named publisher instead of the SmartScreen warning.
  It needs a certificate from a certificate authority (paid, or the SignPath Foundation programme for
  open-source projects, which requires an application and review).

**Decision.**

1. The desktop shell uses `tauri-plugin-updater` with one key pair. The **public key** is in
   `tauri.conf.json`. The **private key and its password** exist only in the developer's user profile
   (`%USERPROFILE%\.tauri\`, outside the repository) and as the GitHub Actions secrets
   `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`. They are never committed or printed.
2. `bundle.createUpdaterArtifacts` makes `tauri build` write `…-setup.exe.sig`. `post_release.py` turns it
   into `latest.json` (version, notes from the CHANGELOG, date, signature, URL of the setup `.exe` of that
   tag) and uploads it with the other assets; with `--publish` a missing signature stops the release. The
   app reads `releases/latest/download/latest.json`, which works because 0.x releases are normal releases
   (ADR 0009).
3. **The person decides** (§6.3): nothing is checked unless they choose *Check for updates* (command
   palette) or turn on *Check when StatFlow starts*, which is **off by default**. An available update is
   shown with its notes; it is downloaded only after *Install and restart*. The installer runs in passive
   mode (progress bar, no questions); before it starts, the app stops the analysis engine so Windows does
   not keep `core\` files locked.
4. **No Authenticode signing for now**: no certificate is available. The download page keeps the
   SmartScreen instructions and SHA-256 checksums. When a certificate is obtained (SignPath Foundation
   application planned), signing is added to the release workflow without changing the updater.

**Consequences.** Losing the private key means installed copies can no longer update automatically (a
new key needs a manual reinstall), so the key must be backed up by the maintainer. Local release builds
need the two environment variables; without them `tauri build` stops after compiling. The portable zip
and the MSI are not updated automatically (the updater follows the NSIS installer); their users download
new versions by hand.
