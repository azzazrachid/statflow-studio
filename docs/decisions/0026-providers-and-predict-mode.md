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

**Status (Stage 2, 0.5.0-2).** Predict mode implemented with scikit-learn 1.10 (which names the penalty
strength `alpha` = 1/C; the node keeps the familiar *C*). Tests: AUC and DeLong standard error equal a
base-R implementation on mtcars, with and without ties (`tests/unit/test_roc.py`); unpenalised coefficients
equal statsmodels within 1e-4 relative; a leakage test changes only test rows and checks that training
probabilities, threshold and coefficients do not move; the Python code export reproduces the metrics to four
decimals. Size: scikit-learn adds 14 MB to the frozen core (322 MB uncompressed in total, measured with `du`
on the PyInstaller output); Predict mode was run in the frozen engine. The OpenAI-compatible provider is
later work (Stage 4).
