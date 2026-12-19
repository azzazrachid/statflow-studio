# 0026 — OpenAI-compatible provider; scikit-learn for Predict mode

**Context.** The brief asks for local servers beyond Ollama (llama.cpp, LM Studio) and online
OpenAI-compatible APIs (§3.1), and for a logistic regression *Predict* mode with leakage-safe pipelines
(§5.5).

**Decision.**
- Add an `OpenAICompatibleProvider` (chat completions with tools; JSON-schema output when tools are not
  supported) next to Ollama and Anthropic. Capabilities are detected and shown; when a model can do
  neither tools nor structured output, the deterministic parser is used and the UI says so. Keys stay in the
  OS keychain, one entry per provider.
- Add **scikit-learn** (BSD-3-Clause) as a runtime dependency for Predict mode only. Preprocessing
  (scaling, imputation, encoding) lives inside a `Pipeline` fitted on training folds only; leakage tests
  instrument the fit calls. Explain mode keeps statsmodels. Frozen-build hidden imports are added and the
  size increase is measured and reported.

**Consequences.** One more dependency in the licence report and the frozen core; Predict mode is labelled
"Preview" until its reference and leakage tests pass.
