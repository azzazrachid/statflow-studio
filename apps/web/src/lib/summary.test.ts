import { describe, expect, it } from "vitest";
import type { NodeResult } from "../api/types";
import type { Snapshot } from "../store/workflow";
import { firstAnswer, sessionStats } from "./summary";

const snap = (label: string, actor: "user" | "ai", at: number) =>
  ({ nodes: [], edges: [], label, actor, at }) as unknown as Snapshot;
const report = (answer: string) => ({ kind: "report", answer }) as never;

describe("session summary", () => {
  const results: Record<string, NodeResult> = {
    t: { status: "done", outputs: { report: report("Yes — grades differ.") } } as unknown as NodeResult,
    h: { status: "done", outputs: { chart: { kind: "chart", spec: {} } } } as unknown as NodeResult,
    bad: { status: "error", outputs: { report: report("ignored") } } as unknown as NodeResult,
  };

  it("counts only this session's real actions and results", () => {
    const past = [
      snap("add:x", "user", 50),
      snap("add:y", "user", 150),
      snap("move", "user", 160),
      snap("ai:q", "ai", 170),
    ];
    const st = sessionStats(past, results, { t: "stats.t_test_independent" }, 100, 100 + 5 * 60000);
    expect(st).toMatchObject({ minutes: 5, yourSteps: 1, guideSteps: 1, charts: 1 });
    expect(st.findings).toEqual([
      { nodeId: "t", type: "stats.t_test_independent", answer: "Yes — grades differ." },
    ]);
  });

  it("finds the first answer, skipping errors", () => {
    expect(firstAnswer(results)?.nodeId).toBe("t");
    expect(firstAnswer({})).toBeNull();
  });
});
