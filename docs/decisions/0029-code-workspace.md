# 0029 — AI code workspace and OpenCode

**Status.** Accepted (2026-12-20). The user asked for the best decision for PCs with little RAM and suggested
OpenCode; the measurements below led to the decision.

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
| Shell commands | With `shell` set to `ask`, running a command sent a permission request of kind `execute` showing the exact command line. | spike (hosted model) |
| Local models | Ollama models are discovered without setup (qwen2.5:3b appeared in the session's model list). | spike |
| Quality with qwen2.5:3b | Run 1: answered in prose and used no tools (167 s). Run 2, told to use the tools: 43 write calls, the first a correct `trimmed_mean`, then it kept overwriting it with unrelated code, and it had not finished after 9.5 minutes. Run 3: one write request, rejected by our client (80 s). **A 3B local model is not usable for agentic coding.** Larger local models (7B+ coder models) and cloud models were not tested: not enough free RAM or disk on this PC, and no cloud key. | spike |
| RAM used by OpenCode | 381–551 MB idle (3 processes, measured twice), 411–613 MB peak during a session. No local model is loaded. | spike, psutil |
| Hosted models without an account | 9 free OpenCode models were offered with no sign-in. `deepseek-v4.1-flash-free` produced the right edit request in 2.6 s. When allowed, it wrote a correct `trimmed_mean` (independent check: 3.0 and 4.5) and asked before running the test command, all in 11.5 s (14k input tokens). | spike |
| Hosted model privacy | Official terms: hosted in the US and EU, zero retention and no training, except listed models. Several free models keep data or use it for training (Big Pickle, Tidepool, Iceman, Flint, Muse Ember, SubQ Savant, the NVIDIA trial endpoints). The list changes over time. | official docs (`console/models`) |
| Network | OpenCode reads a model catalogue from models.dev; whether it works fully offline was not checked. Sharing can be disabled in config. | docs |

## Why OpenCode suits PCs with little RAM

A useful coding model does not fit on such PCs: the 3B model that does fit (about 2 GB) failed every coding
task in our tests and took minutes. Through OpenCode, a hosted model did the same task correctly in seconds,
while OpenCode itself used about 0.4–0.6 GB. On low-RAM PCs, OpenCode with a hosted model is the only
setup we measured that gives working AI coding help. Local models through OpenCode stay available for
people with enough RAM who want nothing to leave their PC.

## Decision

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
7. **Low-RAM defaults.** StatFlow starts OpenCode only when the Agent is used and stops it after a few idle
   minutes, so its 0.4–0.6 GB is returned. On PCs where a local model would not fit, the setup suggests a
   hosted model.
8. **Hosted models need informed consent.** The first time, StatFlow says what leaves the PC (the
   request, and the workspace files the agent reads or writes; never data files below the "full" sharing
   level) and where it goes. Free models are shown with their data terms. By default only models whose
   official terms say zero retention and no training are suggested, and the list is dated and checked
   against OpenCode's privacy page in each StatFlow release.

## Consequences

- OpenCode adds nothing to the installer and there is no fork to maintain. Keeping matplotlib for console
  plots added 7.0 MB to the setup file (105.9 MB in v0.6.0-2, 112.9 MB in v0.6.0-3).
- OpenCode's churn is contained to one adapter, pinned to a tested version range, with a spike-based test
  that runs when OpenCode is installed.
- With small local models, the Agent action will often fail or loop. StatFlow must show that honestly
  (time limit, stop button, every write needing approval), and the documentation must say which models
  worked in our tests.
- Still to verify before release: offline behaviour, the change content inside permission requests
  (needed for a diff card), and a larger local model on a PC with enough RAM.
- Free hosted models can disappear or change terms. The Agent must handle a missing model with a clear
  message, and paid or bring-your-own-key providers remain possible through OpenCode.

## Implementation (v0.6.0-3)

- `core/statflow_core/workspace/`: `kernel.py` (Python console, own process, `statflow-core --kernel`),
  `session.py` (one console per workspace, 5-minute run limit, stopped after 10 idle minutes), `rrun.py`
  (the user's Rscript; the session persists in `.RData`, so no R process stays in memory), `agent.py`
  (OpenCode over ACP). API: `/api/workspace/*`. UI: the **Code** dock tab (`CodeTab.tsx`, `AgentPanel.tsx`).
- Workspace folders: `<data folder>/workspace/<id>`, one per project (`ui.workspaceId`).
- Save as node: `nodes/custom.py` `from_code` writes a custom node. The input is `df` and the output is
  `result` (or `df`). Chosen top-level constants become parameters and their code lines are commented out,
  and a `seed` parameter seeds `random` and NumPy.
- OpenCode version gate: 2.6 or a later 2.x version. Older versions read another config format, so the ask
  rules could be ignored. The user's npm-installed 1.19.3 showed this and is refused with an update message.
  Later 2.x versions run with an "untested" notice.
- Permission cards show paths relative to the workspace, so the user name in the full path is not shown.
  The cards carry the change content (`rawInput.content` or the command), which answers the open point
  about diff content above. A rule also denies edits to `opencode.json*`.
- The agent refuses prompts until a model is chosen. Without one, OpenCode picks its own default, which
  may be hosted and would bypass consent. Consent can be withdrawn in the panel.
- matplotlib is now included in the frozen engine (Agg backend only; Tk and Qt backends excluded), so
  console plots work in the installed app.
- Measured through the StatFlow API with OpenCode 2.6.6 and `deepseek-v4.1-flash-free`: an approved
  write and the end of the turn arrived in 9.4–10.1 s. A data file read was denied at the "metadata" level,
  and the model said so instead of answering. In the frozen engine, the first Python run (start plus plot)
  took 5.5 s.

## Alternatives considered

- **Bundle OpenCode:** +262 MB per install for a feature many users won't use. Rejected.
- **Fork it:** large and fast-moving TypeScript codebase; we would carry its maintenance. Rejected.
- **HTTP server and TypeScript client:** works too, but needs an open port and the default background
  service; ACP needs neither. Kept as a fallback.
- **No OpenCode, StatFlow's assistant only:** this is the base anyway (decision 5); OpenCode is the
  optional addition.
