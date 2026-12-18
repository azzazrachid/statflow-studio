import type { NodeManifest } from "../api/types";

export const MANIFESTS: NodeManifest[] = [
  {
    id: "io.read_csv",
    name: "Read CSV",
    category: "io",
    version: "1.0.0",
    engine: "python",
    icon: "file-text",
    inputs: [],
    outputs: [{ id: "table", type: "table" }],
    parameters: [{ id: "path", type: "file", label: "File", required: true }],
    help: { summary: "Read" },
    i18n: "nodes.io.read_csv",
  },
  {
    id: "explore.describe",
    name: "Describe",
    category: "explore",
    version: "1.0.0",
    engine: "python",
    inputs: [{ id: "table", type: "table" }],
    outputs: [
      { id: "table", type: "table" },
      { id: "text", type: "text" },
    ],
    parameters: [{ id: "columns", type: "columns", label: "Variables", default: [] }],
    help: { summary: "Describe" },
    i18n: "nodes.explore.describe",
  },
  {
    id: "viz.histogram",
    name: "Histogram",
    category: "viz",
    version: "1.0.0",
    engine: "python",
    inputs: [{ id: "table", type: "table" }],
    outputs: [
      { id: "chart", type: "chart" },
      { id: "bins", type: "table" },
    ],
    parameters: [{ id: "bins", type: "integer", label: "Bars", default: 0 }],
    help: { summary: "Histogram" },
    i18n: "nodes.viz.histogram",
  },
];
