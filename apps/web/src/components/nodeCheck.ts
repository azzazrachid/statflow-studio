/** Parameter checks and incoming columns for the selected node, from the shared validation engine (ADR 0025). */
import type { TFunction } from "i18next";
import { createContext, useContext, useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import type { ColumnInfo, NodeCheck, ParameterSpec, ParamLevel, ValidationIssue } from "../api/types";
import { useWorkflow } from "../store/workflow";

const DEBOUNCE_MS = 400;
const NO_CHECK: NodeCheck = { issues: [], ports: {} };

export const NodeCheckContext = createContext<NodeCheck>(NO_CHECK);
export const useNodeCheckContext = () => useContext(NodeCheckContext);

/** What the inspector groups by: v1 manifests said beginner/expert or nothing (ADR 0023). */
export function uiLevel(level: ParamLevel | undefined): Exclude<ParamLevel, "beginner"> {
  if (level === "beginner") return "essential";
  return level ?? "standard";
}

/** Parameters, edges and versions only: moving a node on the canvas does not trigger a new check. */
function signature(s: ReturnType<typeof useWorkflow.getState>): string {
  return JSON.stringify([
    s.nodes.map((n) => [n.id, n.data.type, n.data.params, n.data.version]),
    s.edges.map((e) => [e.source, e.sourceHandle, e.target, e.targetHandle]),
  ]);
}

/** Validates the node shortly after each change (debounced); the last answer wins. */
export function useNodeCheck(nodeId: string | null): { check: NodeCheck; error: string | null } {
  const sig = useWorkflow(signature);
  const [state, setState] = useState<{ id: string | null; check: NodeCheck; error: string | null }>({
    id: null,
    check: NO_CHECK,
    error: null,
  });
  useEffect(() => {
    if (!nodeId) return;
    let live = true;
    const timer = setTimeout(async () => {
      try {
        const check = await api.checkNode(useWorkflow.getState().toWorkflow(), nodeId);
        if (live) setState({ id: nodeId, check, error: null });
      } catch (e) {
        // an unknown node (just deleted) or an engine restart: keep the form usable, say why once
        if (live)
          setState({ id: nodeId, check: NO_CHECK, error: e instanceof ApiError ? e.message : String(e) });
      }
    }, DEBOUNCE_MS);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [nodeId, sig]);
  return state.id === nodeId ? { check: state.check, error: state.error } : { check: NO_CHECK, error: null };
}

/** Columns reaching ``port`` according to the engine's propagation (used before the first run). */
export function checkedColumns(check: NodeCheck, port: string | undefined): ColumnInfo[] | null {
  if (!port) return null;
  return check.ports[port] ?? null;
}

/** The issue message in the interface language; English from the engine when a key is missing. */
export function issueText(t: TFunction, issue: ValidationIssue, spec?: ParameterSpec): string {
  const v = issue.values ?? {};
  const kind = (k: unknown) => t(`validation.kinds.${String(k)}`, { defaultValue: String(k) });
  if (issue.code === "constraint") return issue.message;
  return t(`validation.${issue.code}`, {
    defaultValue: issue.message,
    ...v,
    label: spec?.label ?? v.label,
    kind: kind(v.kind),
    expected: kind(v.expected),
  });
}
