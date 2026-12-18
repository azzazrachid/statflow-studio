# Security policy

## Supported versions
Only the latest release receives security fixes during the 0.x preview phase.

## Reporting a vulnerability
Please **do not open a public issue**. Use GitHub's
[private vulnerability reporting](https://github.com/azzazrachid/statflow-studio/security/advisories/new).
We aim to acknowledge reports within 7 days.

## Design notes
- The analysis engine listens on `127.0.0.1` only, on a random port, and requires a per-launch random token.
- The desktop webview runs under a strict Content Security Policy (`script-src 'self'`, no `eval`).
- No telemetry is sent anywhere. AI providers (later phases) receive metadata only unless you approve.
- Releases publish SHA-256 checksums. Code signing is being set up (see `docs/download.md`).
