# Interface tour

**What you will achieve:** know what each part of the window does. **Time needed:** 3 minutes.

| Area | What it is for |
|---|---|
| **Toolbar** (top) | New, Open data, Open project, Save, Undo/Redo, **Run**, language (English / Français / العربية), light/dark theme, keyboard shortcuts. |
| **Nodes** (side list) | All available steps, grouped by purpose (Data, Explore, Visualize). Click a node to add it — it is connected to the selected node automatically — or drag it onto the canvas. |
| **Canvas** (centre) | Your workflow. Drag from an output dot (right side of a node) to an input dot (left side) to connect. Only compatible connections are accepted (a table goes into a table input). |
| **Inspector** (side panel) | Settings, help ("What does this node do?"), results and *Suggested next* for the selected node. Advanced settings are folded away. |
| **Status bar** (bottom) | Engine version, number of available nodes, duration of the last run. |

## Node colours
A coloured dot shows each node's state: **green** = done or up to date, **red** = needs attention (the
inspector explains *what happened*, *why* and *how to fix it*), **grey** = not run or waiting for an
upstream node.

## Keyboard
| Key | Action |
|---|---|
| `Space` | Run the workflow |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo |
| `Ctrl+S` | Save project |
| `Ctrl+O` | Open data |
| `Delete` | Remove the selected node (undo is available) |
| `?` | Show shortcuts |
