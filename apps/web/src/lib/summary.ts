import type { NodeResult, Report } from "../api/types";
import type { Snapshot } from "../store/workflow";

export interface Finding {
  nodeId: string;
  type: string;
  answer: string;
}

export interface SessionStats {
  minutes: number;
  yourSteps: number;
  guideSteps: number;
  findings: Finding[];
  charts: number;
}

/** Everything here is counted from the session's own history and results — nothing is estimated. */
export function sessionStats(
  past: Snapshot[],
  results: Record<string, NodeResult>,
  types: Record<string, string>,
  start: number,
  now = Date.now(),
): SessionStats {
  const recent = past.filter((h) => h.at >= start && h.label !== "move");
  const findings: Finding[] = [];
  let charts = 0;
  for (const [id, r] of Object.entries(results)) {
    if (r.status === "error") continue;
    for (const p of Object.values(r.outputs ?? {})) {
      if (p.kind === "report" && (p as Report).answer) {
        findings.push({ nodeId: id, type: types[id] ?? "", answer: (p as Report).answer });
      }
      if (p.kind === "chart") charts++;
    }
  }
  return {
    minutes: Math.max(0, Math.round((now - start) / 60000)),
    yourSteps: recent.filter((h) => h.actor !== "ai").length,
    guideSteps: recent.filter((h) => h.actor === "ai").length,
    findings,
    charts,
  };
}

/** The first analysis result of this session, if any (for the first-result celebration). */
export function firstAnswer(results: Record<string, NodeResult>): Finding | null {
  for (const [id, r] of Object.entries(results)) {
    for (const p of Object.values(r.outputs ?? {})) {
      if (p.kind === "report" && (p as Report).answer && r.status !== "error") {
        return { nodeId: id, type: "", answer: (p as Report).answer };
      }
    }
  }
  return null;
}
