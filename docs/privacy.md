# Privacy

- StatFlow Studio works **fully offline**. It needs no account and sends **no telemetry**.
- Your data stay on your computer. Files you open through the browser version are copied to
  `%LOCALAPPDATA%\org.statflow.studio\uploads`; the desktop app reads files where they are.
- The analysis engine only accepts connections from your own computer (`127.0.0.1`) with a secret token
  created at each launch.
- The **Flow Guide's AI is off by default**. If you choose a local model (Ollama) nothing leaves your
  computer. If you choose Claude with your own key, the model receives column names, labels and summaries
  only — **never your rows** unless you enable *allow rows* yourself. Your key is stored in the Windows
  Credential Manager, never in a settings file. Numbers the model writes are checked against your results.
- Reports and exported code are written only where you save them. "Continue where you left off" keeps
  your last workflow (not your data) in the app's local storage.
- Future usage metrics (for the research study) will be **opt-in, stored locally**, and exported only by you.
