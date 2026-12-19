import { describe, expect, it } from "vitest";
import type { NodeResult, Preview } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { keyNumber, nodeBadge } from "./FlowNode";

function result(patch: Partial<NodeResult>): NodeResult {
  return {
    node_id: "n",
    status: "done",
    hash: "h",
    duration_ms: 5,
    warnings: [],
    error: null,
    info: {},
    ...patch,
  };
}

describe("node badge", () => {
  it("says what state the node is in", () => {
    expect(nodeBadge(undefined, false, true)).toBe("unconfigured");
    expect(nodeBadge(undefined, false, false)).toBe("ready");
    expect(nodeBadge(undefined, true, false)).toBe("running");
    expect(nodeBadge(result({}), false, false)).toBe("done");
    expect(nodeBadge(result({ status: "cached" }), false, false)).toBe("cached");
    expect(nodeBadge(result({ warnings: ["x"] }), false, false)).toBe("warning");
    expect(nodeBadge(result({ info: { status: "amber" } }), false, false)).toBe("warning");
    expect(nodeBadge(result({ status: "pending" }), true, false)).toBe("pending");
    expect(nodeBadge(result({}), false, false, true)).toBe("stale");
    const missing = { message: "m", why: "", fix: "", code: "missing_parameter" };
    expect(nodeBadge(result({ status: "error", error: missing }), false, false)).toBe("unconfigured");
    const crash = { message: "m", why: "", fix: "", code: "not_binary" };
    expect(nodeBadge(result({ status: "error", error: crash }), false, false)).toBe("error");
  });
});

describe("key number", () => {
  const report = (values: Record<string, number>) => ({ kind: "report", values }) as unknown as Preview;
  it("shows the statistic people look for first", () => {
    expect(keyNumber(report({ auc: 0.8123, p: 0.2 }))).toBe("AUC = 0.812");
    expect(keyNumber(report({ p: 0.0004 }))).toBe("p < .001");
    expect(keyNumber(report({ p: 0.0312 }))).toBe("p = .0312");
    expect(keyNumber(report({ n: 10 }))).toBeNull();
    expect(keyNumber(undefined)).toBeNull();
  });
});

describe("connections", () => {
  it("explains why a connection is refused", () => {
    const table = { id: "table", type: "table" };
    const rep = { id: "report", type: "report_block" };
    const m = (id: string, inputs: object[], outputs: object[]) =>
      ({ id, inputs, outputs, parameters: [], help: {} }) as never;
    useWorkflow.setState({
      manifests: { a: m("a", [table], [table]), r: m("r", [table], [rep]) },
      nodes: ["x", "y", "z"].map((id, i) => ({
        id,
        type: "statflow",
        position: { x: i, y: 0 },
        data: { type: id === "z" ? "r" : "a", params: {} },
      })),
      edges: [{ id: "e", source: "x", sourceHandle: "table", target: "y", targetHandle: "table" }],
    });
    const s = useWorkflow.getState();
    const c = (source: string, sh: string, target: string) => ({
      source,
      sourceHandle: sh,
      target,
      targetHandle: "table",
    });
    expect(s.connectionProblem(c("x", "table", "x"))?.key).toBe("connect.sameNode");
    expect(s.connectionProblem(c("y", "table", "x"))?.key).toBe("connect.loop");
    expect(s.connectionProblem(c("z", "report", "y"))).toEqual({
      key: "connect.types",
      values: { out: "report_block", inp: "table" },
    });
    expect(s.connectionProblem(c("x", "table", "z"))).toBeNull();
  });

  it("records who set a parameter", () => {
    useWorkflow.getState().updateParams("y", { column: "age" });
    const node = useWorkflow.getState().nodes.find((n) => n.id === "y");
    expect(node?.data.provenance?.column?.by).toBe("user");
    expect(
      useWorkflow
        .getState()
        .toWorkflow()
        .nodes.find((n) => n.id === "y")?.provenance?.column?.by,
    ).toBe("user");
  });
});
