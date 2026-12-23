import { describe, expect, it } from "vitest";
import type { NodeManifest, NodeResult } from "../api/types";
import type { FlowNode } from "../store/workflow";
import { journeyDone, nextStep } from "./JourneyBar";

const manifest = (id: string, category: string, parameters: NodeManifest["parameters"] = []) =>
  ({
    id,
    name: id,
    category,
    version: "1",
    engine: "python",
    inputs: [],
    outputs: [],
    parameters,
    help: { summary: "" },
  }) as NodeManifest;

const manifests: Record<string, NodeManifest> = {
  "io.read_csv": manifest("io.read_csv", "io"),
  "stats.t_test": manifest("stats.t_test", "stats", [
    { id: "outcome", type: "column", label: "Outcome", required: true },
    { id: "group", type: "column", label: "Groups", required: true },
  ]),
};

const node = (id: string, type: string, params: Record<string, unknown> = {}) =>
  ({ id, type: "statflow", position: { x: 0, y: 0 }, data: { type, params } }) as unknown as FlowNode;

const state = (nodes: FlowNode[], results: Record<string, NodeResult> = {}) => ({
  nodes,
  manifests,
  results,
  question: "",
  shared: false,
});

describe("journey", () => {
  it("does not count an analysis whose required settings are still empty", () => {
    const done = journeyDone(state([node("r", "io.read_csv"), node("t", "stats.t_test")]));
    expect(done.connect).toBe(true);
    expect(done.analyse).toBe(false);
    expect(nextStep(done)).toBe("explore");
  });

  it("counts an analysis once its required settings are chosen", () => {
    const done = journeyDone(
      state([
        node("r", "io.read_csv"),
        node("t", "stats.t_test", { outcome: "final_grade", group: "tutoring" }),
      ]),
    );
    expect(done.analyse).toBe(true);
    expect(nextStep(done)).toBe("interpret");
  });
});
