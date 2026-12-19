# Ask the Flow Guide

The **Flow Guide** turns a question into a small workflow, runs it after you approve, and explains the
result. Open it with the **Flow Guide** button or **Ctrl+L**: it lives in the **Assistant** tab of the bottom
panel ([The assistant and the bottom panel](assistant.md)).

1. Open your data (or *Try with sample data*).
2. Type what you want to know, in English, French or Arabic — for example
   *"Do students who attended tutoring obtain better final grades?"*
3. Press **Propose a plan**. The **plan card** shows what StatFlow understood: the goal, the outcome, the
   groups. Change anything that is wrong and press **Update the recommendation**.
4. Each proposed method has a **traffic light**: green (checks passed), amber (look at the checks), red (a
   check failed — StatFlow proposes a method that does not need it).
5. Press **Approve and run**. The nodes appear on the canvas, run, and the Guide writes the answer.
   A **Watch out** list shows pitfalls (e.g. "association, not cause"), often with a one-click **Fix**.
6. Every Guide action is in **History** with a robot icon and can be undone or restored.

## AI off, local models or online models

By default the Guide uses **StatFlow's rules only** — it works offline and its text comes from the
result templates. In **AI settings** you can choose:

| Choice | Where it runs | What it sees |
|---|---|---|
| AI off (default) | This computer | — |
| Local model (Ollama) | This computer | Column names, labels and summaries |
| OpenAI-compatible server | This computer (llama.cpp, LM Studio) or an online service | Column names, labels and summaries |
| Claude (your API key) | Anthropic's cloud | Column names, labels and summaries |

Your rows are never sent unless you choose a sharing level that allows it
([What the model sees](assistant.md#what-the-model-sees)). Every number the model writes is checked
against the executed results; numbers that are not found are removed and the answer falls back to the
template text. Methods added by a model that StatFlow's rules do not recommend are marked **unverified**.
Keys are stored in the Windows Credential Manager, never in a file.
