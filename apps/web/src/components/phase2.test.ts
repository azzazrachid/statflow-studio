import { beforeEach, describe, expect, it, vi } from "vitest";
import type { TFunction } from "i18next";
import { MANIFESTS } from "../test/fixtures";
import { useWorkflow } from "../store/workflow";
import { fold, matches } from "./CommandPalette";
import { annotate, termForms } from "./Glossary";
import { describe as describeEntry } from "./HistoryPanel";

vi.mock("../api/client", () => ({
  api: { run: vi.fn(async () => ({ results: {}, cache: { hits: 0, misses: 0, entries: 0 } })) },
  ApiError: class extends Error {},
}));

const st = () => useWorkflow.getState();
const t = ((key: string, opts?: Record<string, unknown>) =>
  `${key}${opts ? JSON.stringify(opts) : ""}`) as unknown as TFunction;

describe("glossary annotation", () => {
  const terms = [
    { term: "Effect size", definition: "How big the difference is." },
    { term: "Significance level (α)", definition: "The risk accepted." },
  ];
  it("marks only the first mention of each term, case-insensitively", () => {
    const parts = annotate("The effect size is medium; effect size matters.", terms);
    expect(parts.filter((p) => p.def)).toEqual([{ text: "effect size", def: "How big the difference is." }]);
    expect(parts.map((p) => p.text).join("")).toBe("The effect size is medium; effect size matters.");
  });
  it("drops parenthetical symbols and does not match inside words", () => {
    expect(termForms("Significance level (α)")).toEqual(["Significance level"]);
    expect(annotate("Effect sizes", terms).some((p) => p.def)).toBe(false);
  });
});

describe("command palette matching", () => {
  it("ignores case, accents and word order", () => {
    expect(fold("Fiabilité")).toBe("fiabilite");
    expect(matches("t test", "Compare two groups (t-test)")).toBe(true);
    expect(matches("fiabilite", "Fiabilité (α, ω)")).toBe(true);
    expect(matches("anova", "Compare two groups")).toBe(false);
  });
});

describe("history, Guide plans and restore", () => {
  beforeEach(() => {
    st().newProject();
    st().setManifests(MANIFESTS);
  });

  it("labels entries by actor and applies a Guide plan as one undoable step", () => {
    const read = st().addNode("io.read_csv", { params: { path: "sample://students.csv" } })!;
    const wf = st().toWorkflow();
    wf.nodes.push({
      id: "g_describe_1",
      type: "explore.describe",
      params: { columns: ["age"] },
      position: { x: 300, y: 0 },
      unverified: true,
    } as never);
    wf.edges.push({ source: read, source_port: "table", target: "g_describe_1", target_port: "table" });
    st().applyGuide(wf, "ai:Describe age");
    expect(st().nodes).toHaveLength(2);
    expect(st().nodes[1].data.unverified).toBe(true);
    expect(st().past.map((h) => [h.label, h.actor])).toEqual([
      ["add:io.read_csv", "user"],
      ["ai:Describe age", "ai"],
    ]);
    st().undo();
    expect(st().nodes).toHaveLength(1);
    st().redo();
    expect(st().nodes).toHaveLength(2);
  });

  it("restores an earlier state as a new, undoable step", () => {
    st().addNode("io.read_csv");
    st().addNode("explore.describe");
    st().restore(1); // the state before "add describe"
    expect(st().nodes).toHaveLength(1);
    expect(st().past.at(-1)?.label).toBe("restore");
    st().undo();
    expect(st().nodes).toHaveLength(2);
  });

  it("describes entries in plain words", () => {
    const m = Object.fromEntries(MANIFESTS.map((x) => [x.id, x]));
    expect(describeEntry("add:explore.describe", t, m)).toContain("history.add");
    expect(describeEntry("ai:Do groups differ?", t, m)).toBe('history.ai{"question":"Do groups differ?"}');
    expect(describeEntry("move", t, m)).toContain("history.move");
  });
});
