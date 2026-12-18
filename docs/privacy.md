# Privacy

- StatFlow Studio works **fully offline**. It needs no account and sends **no telemetry**.
- Your data stay on your computer. Files you open through the browser version are copied to
  `%LOCALAPPDATA%\org.statflow.studio\uploads`; the desktop app reads files where they are.
- The analysis engine only accepts connections from your own computer (`127.0.0.1`) with a secret token
  created at each launch.
- Future AI features will be **off by default**. When enabled, the AI receives metadata and summaries only
  unless you explicitly approve sending rows. Cloud keys will be stored in the Windows Credential Manager.
- Future usage metrics (for the research study) will be **opt-in, stored locally**, and exported only by you.
