# 0029 — AI code workspace and OpenCode

**Status.** Proposed: the study is done (2026-12-20) and waits for approval before any workspace code.

## Context

The multi-agent brief asks for an RStudio-like code workspace (R/Python editor, console, variables and
plots panels, AI help inline and in the chat, code saved as a custom node with its parameters and seed). It
asks first for a short study of OpenCode (licence, embedding, local models), preferring integration as an
optional external tool over a fork.

## Study

Facts below come from the official repository and documentation, and from a spike on the developer PC
(8 cores, 7.7 GB RAM, no GPU, Ollama with qwen2.5:3b) with OpenCode **v2.6.6**. The spike is
`scripts/opencode/acp_spike.py`; the download was checked against the release's `SHA256SUMS`.

| Question | Finding | How we know |
|---|---|---|
| Licence | MIT. Repository `anomalyco/opencode` (`sst/opencode` redirects there). Very active: v2.6.6 was published the day of the study. | GitHub API |
| Stability | Fast-moving. The v1 → v2 change renamed config fields (`permission` → `permissions`, `bash` → `shell`). | official docs |
| Size | Windows x64: 132 MB zip, one 262 MB `opencode.exe`. Bundling it would more than double StatFlow's installer (106 MB). | release assets, spike |
| Embedding | `opencode acp` speaks the Agent Client Protocol (JSON-RPC over stdin/stdout): `initialize` answered in 0.9 s; sessions, streamed updates, tool calls, token usage and permission requests all came through. No network port. There is also an HTTP server with a TypeScript client, but by default the CLI uses a background service that keeps running. | spike, docs |
| Isolation from the user's own OpenCode | Setting `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME` and `XDG_STATE_HOME` for the child process moves its config, data, cache and state to a folder we choose; the user's `~/.config/opencode` (present on this PC) was not used. Temporary files still go to `%TEMP%\opencode`. | `opencode debug paths`, spike |
| Approvals | **File writes are allowed by default**: in one run the model wrote files 43 times without any request. With `edit`/`write` rules set to `ask`, OpenCode sent `session/request_permission` (options: allow once, allow always, reject once); rejecting it prevented the write. OpenCode writes files itself, not through ACP's file methods, so the permission request is the only place to stop a change. | spike |
| Shell commands | A `shell` rule set to `ask` is documented. Not exercised: the model never called the shell. | docs only |
| Local models | Ollama models are discovered without setup (qwen2.5:3b appeared in the session's model list). | spike |
| Quality with qwen2.5:3b | Run 1: answered in prose and used no tools (167 s). Run 2, told to use the tools: 43 write calls, the first a correct `trimmed_mean`, then it kept overwriting it with unrelated code, and it had not finished after 9.5 minutes. Run 3: one write request, rejected by our client (80 s). **A 3B local model is not usable for agentic coding.** Larger local models (7B+ coder models) and cloud models were not tested: not enough free RAM or disk on this PC, and no cloud key. | spike |
| Network | OpenCode reads a model catalogue from models.dev; whether it works fully offline was not checked. Sharing can be disabled in config. | docs |

## Decision (proposed)

1. **Optional external tool: not bundled, not forked.** StatFlow finds `opencode` on the PATH or at a path
   the user chooses, and shows its version. The settings link to the official download page; any download
   is started by the user, with the size shown and the published SHA-256 checked. Nothing changes for
   people who do not install it.
2. **Driven through ACP over stdio**, as a child process per workspace that stops with StatFlow (the same
   model as the engine sidecar, ADR 0004). StatFlow checks the protocol version and labels untested
   OpenCode versions as such.
3. **Isolated.** The `XDG_*` folders point to StatFlow's data folder (`statflow_core.paths`). StatFlow
   writes OpenCode's config there and in the workspace folder: sharing disabled, update checks off;
   `edit`, `write` and `shell` set to `ask`; reading data files denied unless the sharing level allows rows.
   Every permission request becomes a StatFlow approval card (file, command, and the change when OpenCode
   sends it). "Allow always" is not offered.
4. **Same model, same privacy.** OpenCode uses the provider chosen in StatFlow's settings. API keys come
   from the OS keychain and are passed to the child process as environment variables, never written to a
   file.
5. **The workspace is StatFlow's own and works without OpenCode.** It has the editor, console, variables
   and plots panels, with AI help inline and in the chat through StatFlow's assistant (grounding, privacy
   guard). OpenCode adds an optional **Agent** action for multi-step coding tasks. Code becomes a node only
   through StatFlow's existing "Edit as custom node" path, which records the parameters and the seed, and
   validates the node.
6. **No mock UI.** If OpenCode is not installed, the Agent action says so and explains how to install it.

## Consequences

- Installer size and licences are unchanged; there is no fork to maintain.
- OpenCode's churn is contained to one adapter, pinned to a tested version range, with a spike-based test
  that runs when OpenCode is installed.
- With small local models, the Agent action will often fail or loop. StatFlow must show that honestly
  (time limit, stop button, every write needing approval), and the documentation must say which models
  worked in our tests.
- Still to verify before release: the `shell` approval path, offline behaviour, the change content inside
  permission requests (needed for a diff card), and at least one larger local model and one cloud model.

## Alternatives considered

- **Bundle OpenCode:** +262 MB per install for a feature many users won't use. Rejected.
- **Fork it:** large and fast-moving TypeScript codebase; we would carry its maintenance. Rejected.
- **HTTP server and TypeScript client:** works too, but needs an open port and the default background
  service; ACP needs neither. Kept as a fallback.
- **No OpenCode, StatFlow's assistant only:** this is the base anyway (decision 5); OpenCode is the
  optional addition.
