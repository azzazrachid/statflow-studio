import {
  addEdge,
  type Connection,
  type Edge,
  type EdgeChangeset,
  type Node,
  type NodeChangeset,
} from "@xyflow/react";
import { create } from "zustand";
import { api, ApiError } from "../api/client";
import type { NodeManifest, NodeResult, ProjectFile, Workflow } from "../api/types";

export interface NodeData extends Record<string, unknown> {
  type: string;
  params: Record<string, unknown>;
}
export type FlowNode = Node<NodeData, "statflow">;

interface Snapshot {
  nodes: FlowNode[];
  edges: Edge[];
}

export interface Toast {
  id: number;
  kind: "info" | "error" | "success";
  message: string;
  undo?: boolean;
}

interface State {
  manifests: Record<string, NodeManifest>;
  nodes: FlowNode[];
  edges: Edge[];
  results: Record<string, NodeResult>;
  running: boolean;
  runError: string | null;
  selectedId: string | null;
  title: string;
  projectPath: string | null;
  dirty: boolean;
  past: Snapshot[];
  future: Snapshot[];
  toasts: Toast[];
  lastRunMs: number | null;

  setManifests: (list: NodeManifest[]) => void;
  addNode: (
    type: string,
    opts?: { position?: { x: number; y: number }; connectFrom?: string; params?: Record<string, unknown> },
  ) => string | null;
  updateParams: (id: string, patch: Record<string, unknown>) => void;
  onNodesChange: (changes: NodeChangeset<FlowNode>) => void;
  onEdgesChange: (changes: EdgeChangeset<Edge>) => void;
  onConnect: (c: Connection) => void;
  isValidConnection: (c: Connection | Edge) => boolean;
  removeNode: (id: string) => void;
  select: (id: string | null) => void;
  undo: () => void;
  redo: () => void;
  run: () => Promise<void>;
  scheduleRun: () => void;
  toWorkflow: () => Workflow;
  toProject: () => ProjectFile;
  loadProject: (p: ProjectFile, path?: string | null) => void;
  newProject: () => void;
  markSaved: (path: string | null) => void;
  toast: (t: Omit<Toast, "id">) => void;
  dismissToast: (id: number) => void;
}

const MAX_HISTORY = 100;
let nodeCounter = 0;
let runCounter = 0;
let runTimer: ReturnType<typeof setTimeout> | null = null;
let toastCounter = 0;
let lastCoalesceKey = "";
let lastCoalesceAt = 0;

/** Rule-based "Suggested next" (max 3, Hick–Hyman law). Phase 2 replaces this with knowledge/methods.yaml. */
export const SUGGESTED_NEXT: Record<string, string[]> = {
  "io.read_csv": ["explore.describe", "viz.histogram"],
  "explore.describe": ["viz.histogram"],
};

/**
 * Nodes whose table output is a *summary* (not the data). A node added "after" them is connected to their
 * data source instead — a histogram suggested from Describe should plot the data, not the summary table.
 */
export const SUMMARY_NODES = new Set(["explore.describe"]);

function newId(type: string, existing: FlowNode[]): string {
  const base = type.split(".")[1] ?? "node";
  let id: string;
  do {
    nodeCounter += 1;
    id = `${base}_${nodeCounter}`;
  } while (existing.some((n) => n.id === id));
  return id;
}

function defaults(m: NodeManifest): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const p of m.parameters) if (p.default !== undefined) out[p.id] = p.default;
  return out;
}

function outputType(state: State, nodeId: string, port: string | null | undefined) {
  const n = state.nodes.find((x) => x.id === nodeId);
  const m = n && state.manifests[n.data.type];
  return m?.outputs.find((o) => o.id === port)?.type;
}

function inputType(state: State, nodeId: string, port: string | null | undefined) {
  const n = state.nodes.find((x) => x.id === nodeId);
  const m = n && state.manifests[n.data.type];
  return m?.inputs.find((o) => o.id === port)?.type;
}

export const useWorkflow = create<State>((set, get) => {
  const snapshot = (coalesceKey?: string) => {
    const now = Date.now();
    if (coalesceKey && coalesceKey === lastCoalesceKey && now - lastCoalesceAt < 1500) {
      lastCoalesceAt = now;
      return;
    }
    lastCoalesceKey = coalesceKey ?? "";
    lastCoalesceAt = now;
    const { nodes, edges, past } = get();
    set({ past: [...past.slice(-MAX_HISTORY + 1), { nodes, edges }], future: [], dirty: true });
  };

  return {
    manifests: {},
    nodes: [],
    edges: [],
    results: {},
    running: false,
    runError: null,
    selectedId: null,
    title: "Untitled analysis",
    projectPath: null,
    dirty: false,
    past: [],
    future: [],
    toasts: [],
    lastRunMs: null,

    setManifests: (list) => set({ manifests: Object.fromEntries(list.map((m) => [m.id, m])) }),

    addNode: (type, opts = {}) => {
      const state = get();
      const m = state.manifests[type];
      if (!m) return null;
      snapshot();
      const id = newId(type, state.nodes);
      let position = opts.position;
      let from = opts.connectFrom ? state.nodes.find((n) => n.id === opts.connectFrom) : undefined;
      if (from && SUMMARY_NODES.has(from.data.type)) {
        const upstream = state.edges.find((e) => e.target === from!.id && e.targetHandle === "table");
        from = upstream ? state.nodes.find((n) => n.id === upstream.source) : from;
      }
      if (!position && from) {
        const siblings = state.edges.filter((e) => e.source === from.id).length;
        position = { x: from.position.x + 280, y: from.position.y + siblings * 150 };
      }
      position ??= {
        x: 80 + (state.nodes.length % 4) * 280,
        y: 80 + Math.floor(state.nodes.length / 4) * 160,
      };
      const node: FlowNode = {
        id,
        type: "statflow",
        position,
        data: { type, params: { ...defaults(m), ...(opts.params ?? {}) } },
      };
      let edges = state.edges;
      if (from) {
        const fm = state.manifests[from.data.type];
        const input = m.inputs[0];
        const output = fm?.outputs.find((o) => input && o.type === input.type);
        if (input && output) {
          edges = addEdge(
            {
              source: from.id,
              sourceHandle: output.id,
              target: id,
              targetHandle: input.id,
              id: `e_${from.id}_${id}`,
            },
            edges,
          );
        }
      }
      set({
        nodes: [...state.nodes.map((n) => ({ ...n, selected: false })), { ...node, selected: true }],
        edges,
        selectedId: id,
      });
      get().scheduleRun();
      return id;
    },

    updateParams: (id, patch) => {
      snapshot(`params:${id}:${Object.keys(patch).join(",")}`);
      set({
        nodes: get().nodes.map((n) =>
          n.id === id ? { ...n, data: { ...n.data, params: { ...n.data.params, ...patch } } } : n,
        ),
      });
      get().scheduleRun();
    },

    onNodesChange: (changeset) => {
      const changes = changeset.toArray();
      const structural = changes.some((c) => c.type === "remove" || c.type === "add");
      const moved = changes.some((c) => c.type === "position" && !c.dragging);
      if (structural) snapshot();
      else if (moved) snapshot("move");
      const nodes = changeset.applyTo(get().nodes);
      const selected = nodes.find((n) => n.selected);
      const removed = new Set(changes.filter((c) => c.type === "remove").map((c) => c.id));
      set({
        nodes,
        selectedId: selected?.id ?? (removed.has(get().selectedId ?? "") ? null : get().selectedId),
        results: removed.size
          ? Object.fromEntries(Object.entries(get().results).filter(([k]) => !removed.has(k)))
          : get().results,
      });
      if (structural) get().scheduleRun();
    },

    onEdgesChange: (changeset) => {
      const changes = changeset.toArray();
      if (changes.some((c) => c.type === "remove")) snapshot();
      set({ edges: changeset.applyTo(get().edges) });
      if (changes.some((c) => c.type === "remove")) get().scheduleRun();
    },

    isValidConnection: (c) => {
      const s = get();
      if (c.source === c.target) return false;
      const out = outputType(s, c.source, c.sourceHandle);
      const inp = inputType(s, c.target, c.targetHandle);
      return !!out && out === inp;
    },

    onConnect: (c) => {
      if (!get().isValidConnection(c)) return;
      snapshot();
      // an input accepts one connection: replace an existing one
      const edges = get().edges.filter((e) => !(e.target === c.target && e.targetHandle === c.targetHandle));
      set({ edges: addEdge({ ...c, id: `e_${c.source}_${c.target}_${c.targetHandle}` }, edges) });
      get().scheduleRun();
    },

    removeNode: (id) => {
      snapshot();
      const { nodes, edges, results } = get();
      const rest = { ...results };
      delete rest[id];
      set({
        nodes: nodes.filter((n) => n.id !== id),
        edges: edges.filter((e) => e.source !== id && e.target !== id),
        results: rest,
        selectedId: get().selectedId === id ? null : get().selectedId,
      });
      get().toast({ kind: "info", message: "toast.nodeRemoved", undo: true });
      get().scheduleRun();
    },

    select: (id) => set({ selectedId: id, nodes: get().nodes.map((n) => ({ ...n, selected: n.id === id })) }),

    undo: () => {
      const { past, future, nodes, edges } = get();
      const prev = past[past.length - 1];
      if (!prev) return;
      lastCoalesceKey = "";
      set({
        past: past.slice(0, -1),
        future: [{ nodes, edges }, ...future],
        nodes: prev.nodes,
        edges: prev.edges,
      });
      get().scheduleRun();
    },

    redo: () => {
      const { past, future, nodes, edges } = get();
      const next = future[0];
      if (!next) return;
      lastCoalesceKey = "";
      set({
        future: future.slice(1),
        past: [...past, { nodes, edges }],
        nodes: next.nodes,
        edges: next.edges,
      });
      get().scheduleRun();
    },

    toWorkflow: () => ({
      nodes: get().nodes.map((n) => ({
        id: n.id,
        type: n.data.type,
        params: n.data.params,
        position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
      })),
      edges: get().edges.map((e) => ({
        id: e.id,
        source: e.source,
        source_port: e.sourceHandle ?? "",
        target: e.target,
        target_port: e.targetHandle ?? "",
      })),
    }),

    run: async () => {
      if (runTimer) clearTimeout(runTimer);
      const workflow = get().toWorkflow();
      if (workflow.nodes.length === 0) {
        set({ results: {}, runError: null });
        return;
      }
      const ticket = ++runCounter;
      set({ running: true });
      const t0 = performance.now();
      try {
        const res = await api.run(workflow);
        if (ticket !== runCounter) return; // a newer run superseded this one
        set({ results: res.results, running: false, runError: null, lastRunMs: performance.now() - t0 });
      } catch (e) {
        if (ticket !== runCounter) return;
        const msg = e instanceof ApiError ? e.message : String(e);
        set({ running: false, runError: msg });
      }
    },

    // live results (jamovi-style): re-run shortly after any change; unchanged nodes come from the cache
    scheduleRun: () => {
      if (runTimer) clearTimeout(runTimer);
      runTimer = setTimeout(() => void get().run(), 350);
    },

    toProject: () => ({
      format: "statflow-project",
      format_version: 1,
      title: get().title,
      workflow: get().toWorkflow(),
      result_hashes: Object.fromEntries(
        Object.entries(get().results)
          .filter(([, r]) => r.hash)
          .map(([k, r]) => [k, r.hash as string]),
      ),
      ui: {},
    }),

    loadProject: (p, path = null) => {
      const nodes: FlowNode[] = p.workflow.nodes.map((n) => ({
        id: n.id,
        type: "statflow",
        position: n.position,
        data: { type: n.type, params: n.params ?? {} },
      }));
      const edges: Edge[] = p.workflow.edges.map((e, i) => ({
        id: e.id ?? `e_${i}`,
        source: e.source,
        sourceHandle: e.source_port,
        target: e.target,
        targetHandle: e.target_port,
      }));
      set({
        nodes,
        edges,
        title: p.title,
        projectPath: path,
        results: {},
        past: [],
        future: [],
        dirty: false,
        selectedId: null,
      });
      void get().run();
    },

    newProject: () =>
      set({
        nodes: [],
        edges: [],
        results: {},
        title: "Untitled analysis",
        projectPath: null,
        past: [],
        future: [],
        dirty: false,
        selectedId: null,
      }),

    markSaved: (path) => set({ projectPath: path, dirty: false }),

    toast: (t) => {
      const id = ++toastCounter;
      set({ toasts: [...get().toasts, { ...t, id }] });
      setTimeout(() => get().dismissToast(id), 6000);
    },
    dismissToast: (id) => set({ toasts: get().toasts.filter((t) => t.id !== id) }),
  };
});
