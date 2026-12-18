# Architecture

```
┌──────────── StatFlow Studio (Windows app) ─────────────┐
│  Tauri 2 shell (Rust)                                  │
│   ├─ WebView2 — React UI (canvas, inspector, results)  │
│   └─ starts ▸ statflow-core.exe (frozen Python 3.12)   │
│                 FastAPI on 127.0.0.1:<random port>     │
│                 + per-launch token                     │
│                 ├─ node registry (toolboxes/*.yaml)    │
│                 ├─ DAG executor + content-hash cache   │
│                 └─ nodes: pandas / NumPy (SciPy …)     │
└────────────────────────────────────────────────────────┘
```

- **Node contract.** Every step is a node described by a `node.yaml` manifest (inputs, outputs, typed
  parameters with defaults, help texts, interpretation template, code templates, citations) validated by a
  JSON Schema. See [Writing a node](../developer/node-contract.md).
- **Executor.** Validates the graph (no loops, compatible port types, one connection per input), sorts it
  topologically, and runs only nodes whose hash changed.
- **UI.** Sends the whole workflow on every change (debounced) and receives previews: the first 100 rows of
  tables and Vega-Lite chart specifications computed in Python.
- **Decisions** are recorded as [ADRs](../decisions/README.md).
