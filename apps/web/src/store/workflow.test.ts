import { beforeEach, describe, expect, it, vi } from "vitest";
import { MANIFESTS } from "../test/fixtures";
import { useWorkflow } from "./workflow";

vi.mock("../api/client", () => ({
  api: { run: vi.fn(async () => ({ results: {}, cache: { hits: 0, misses: 0, entries: 0 } })) },
  ApiError: class extends Error {},
}));

const st = () => useWorkflow.getState();

describe("workflow store", () => {
  beforeEach(() => {
    st().newProject();
    st().setManifests(MANIFESTS);
  });

  it("adds a node with default parameters", () => {
    const id = st().addNode("explore.describe")!;
    expect(st().nodes).toHaveLength(1);
    expect(st().nodes[0].data.params).toEqual({ columns: [] });
    expect(st().selectedId).toBe(id);
  });

  it("auto-connects a new node to the node it was added from", () => {
    const read = st().addNode("io.read_csv", { params: { path: "sample://students.csv" } })!;
    const hist = st().addNode("viz.histogram", { connectFrom: read })!;
    expect(st().edges).toHaveLength(1);
    expect(st().edges[0]).toMatchObject({
      source: read,
      sourceHandle: "table",
      target: hist,
      targetHandle: "table",
    });
  });

  it("connects a node added after a summary node to the summary's data source", () => {
    const read = st().addNode("io.read_csv")!;
    const desc = st().addNode("explore.describe", { connectFrom: read })!;
    const hist = st().addNode("viz.histogram", { connectFrom: desc })!;
    const into = st().edges.find((e) => e.target === hist)!;
    expect(into.source).toBe(read);
  });

  it("rejects connections between incompatible ports", () => {
    const read = st().addNode("io.read_csv")!;
    const hist = st().addNode("viz.histogram")!;
    const desc = st().addNode("explore.describe")!;
    const ok = { source: read, sourceHandle: "table", target: desc, targetHandle: "table" };
    const bad = { source: hist, sourceHandle: "chart", target: desc, targetHandle: "table" };
    expect(st().isValidConnection(ok)).toBe(true);
    expect(st().isValidConnection(bad)).toBe(false);
    expect(st().isValidConnection({ ...ok, target: read })).toBe(false);
  });

  it("an input keeps a single connection", () => {
    const a = st().addNode("io.read_csv")!;
    const b = st().addNode("io.read_csv")!;
    const d = st().addNode("explore.describe")!;
    st().onConnect({ source: a, sourceHandle: "table", target: d, targetHandle: "table" });
    st().onConnect({ source: b, sourceHandle: "table", target: d, targetHandle: "table" });
    expect(st().edges.filter((e) => e.target === d)).toHaveLength(1);
    expect(st().edges[0].source).toBe(b);
  });

  it("undo and redo restore the graph", () => {
    const read = st().addNode("io.read_csv")!;
    st().addNode("explore.describe", { connectFrom: read });
    expect(st().nodes).toHaveLength(2);
    st().undo();
    expect(st().nodes).toHaveLength(1);
    st().undo();
    expect(st().nodes).toHaveLength(0);
    st().redo();
    st().redo();
    expect(st().nodes).toHaveLength(2);
    expect(st().edges).toHaveLength(1);
  });

  it("removing a node removes its edges and can be undone", () => {
    const read = st().addNode("io.read_csv")!;
    const d = st().addNode("explore.describe", { connectFrom: read })!;
    st().removeNode(read);
    expect(st().nodes.map((n) => n.id)).toEqual([d]);
    expect(st().edges).toHaveLength(0);
    st().undo();
    expect(st().edges).toHaveLength(1);
  });

  it("exports and re-imports a project losslessly", () => {
    const read = st().addNode("io.read_csv", { params: { path: "sample://students.csv" } })!;
    st().addNode("viz.histogram", { connectFrom: read, params: { bins: 12 } });
    const project = st().toProject();
    expect(project.format).toBe("statflow-project");
    expect(project.workflow.edges[0]).toMatchObject({ source_port: "table", target_port: "table" });
    st().newProject();
    st().loadProject(project);
    expect(st().toWorkflow()).toEqual(project.workflow);
  });
});

describe("analysis helpers in the store", () => {
  beforeEach(() => {
    st().newProject();
    st().setManifests(MANIFESTS);
  });

  it("a node added after a test connects to the test's data source", () => {
    const read = st().addNode("io.read_csv")!;
    const test = st().addNode("stats.t_test_independent", { connectFrom: read })!;
    const hist = st().addNode("viz.histogram", { connectFrom: test })!;
    expect(st().edges.find((e) => e.target === hist)!.source).toBe(read);
  });

  it("a suggested fix is inserted after the data source and rewires downstream steps", () => {
    const read = st().addNode("io.read_csv")!;
    const desc = st().addNode("explore.describe", { connectFrom: read })!;
    const test = st().addNode("stats.t_test_independent", { connectFrom: read })!;
    const fix = st().insertAfterSource(test, "prep.outliers", { columns: ["math_score"] })!;
    expect(st().nodes.find((n) => n.id === fix)!.data.params.columns).toEqual(["math_score"]);
    expect(st().edges.find((e) => e.target === fix)!.source).toBe(read);
    expect(st().edges.find((e) => e.target === desc)!.source).toBe(fix);
    expect(st().edges.find((e) => e.target === test)!.source).toBe(fix);
    st().undo();
    expect(st().nodes.find((n) => n.id === fix)).toBeUndefined();
    expect(st().edges.find((e) => e.target === test)!.source).toBe(read);
  });
});
