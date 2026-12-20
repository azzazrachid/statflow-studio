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
import type {
  ChangeActor,
  ChangeSet,
  NodeCheck,
  NodeManifest,
  NodeResult,
  Plan,
  ProjectFile,
  Provenance,
  Workflow,
} from "../api/types";
import { producesData } from "../components/nodeMeta";

export interface NodeData extends Record<string, unknown> {
  type: string;
  params: Record<string, unknown>;
  /** Added by the Flow Guide but not recommended by the rules engine (§9). */
  unverified?: boolean;
  /** Node version the parameters were written for (ADR 0023); absent in projects saved before it. */
  version?: string;
  /** Who set each parameter and when (shown in the inspector; never part of the cache key). */
  provenance?: Provenance;
  /** The user's own name for the node (double-click the title); the type is still shown. */
  label?: string;
}

export type RunPolicy = "auto" | "manual";
export type NodeDensity = "compact" | "standard" | "expanded";
export type FlowNode = Node<NodeData, "statflow">;

/** State *before* an action; ``label`` names the action that followed (time-travel history). */
export interface Snapshot {
  nodes: FlowNode[];
  edges: Edge[];
  label: string;
  actor: ChangeActor;
  at: number;
}

export interface Recent {
  title: string;
  path: string | null;
  at: number;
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
  /** Guided Journey: the question asked, the approved plan, and whether something was shared. */
  question: string;
  plan: Plan | null;
  shared: boolean;
  /** Per-project view settings saved in the .sflow file (story inputs, dashboard choices). */
  ui: Record<string, unknown>;
  /** ``quiet``: a change that does not by itself make the project "unsaved" (e.g. an unsaved chat). */
  setUi: (patch: Record<string, unknown>, opts?: { quiet?: boolean }) => void;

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
  /** Insert a preparation step right after the data source of ``nodeId``; everything downstream uses it. */
  insertAfterSource: (nodeId: string, type: string, params?: Record<string, unknown>) => string | null;
  select: (id: string | null) => void;
  undo: () => void;
  redo: () => void;
  /** Run the workflow. ``force``: nodes run even if heavy (manual policy); the toolbar forces all. */
  run: (force?: string[]) => Promise<void>;
  /** ▶ on a node: run it (and what it needs) now, whatever the run policy. */
  runNode: (id: string) => Promise<void>;
  scheduleRun: () => void;
  /** Why a connection is refused (types differ, loop, same node), or null when it is fine. */
  connectionProblem: (c: Connection | Edge) => { key: string; values?: Record<string, string> } | null;
  /** Validation of the selected node, shared by the inspector and the node on the canvas. */
  selectedCheck: NodeCheck | null;
  setSelectedCheck: (c: NodeCheck | null) => void;
  /** Parameters each node had when its result was computed: a node edited since then is "stale". */
  ranParams: Record<string, string>;
  renameNode: (id: string, label: string) => void;
  /** Point a node at another node type (e.g. its custom copy), keeping its settings; undoable. */
  changeNodeType: (id: string, type: string) => void;
  /** Node whose code is shown in the code inspector (double-click or </>), or null. */
  codeNodeId: string | null;
  openCode: (id: string | null) => void;
  /** Parameter under the pointer (inspector or node): the code inspector highlights the lines it controls. */
  hoverParam: string | null;
  setHoverParam: (id: string | null) => void;
  toWorkflow: () => Workflow;
  toProject: () => ProjectFile;
  loadProject: (p: ProjectFile, path?: string | null) => void;
  newProject: () => void;
  markSaved: (path: string | null) => void;
  toast: (t: Omit<Toast, "id">) => void;
  dismissToast: (id: number) => void;
  /** Replace the canvas with a workflow proposed by the Flow Guide, as one undoable AI step. */
  applyGuide: (workflow: Workflow, label: string) => void;
  /** Apply a validated change set (assistant, parser or diff-card edit) as one undoable step. */
  applyChangeSet: (changeSet: ChangeSet, actor: ChangeActor) => void;
  /** Incremented when the canvas should re-fit its view (project loaded, Guide applied a plan). */
  fitTick: number;
  /** Go back to the state before history entry ``index`` (itself an undoable step). */
  restore: (index: number) => void;
  setJourney: (patch: Partial<Pick<State, "question" | "plan" | "shared">>) => void;
}

const MAX_HISTORY = 100;
let nodeCounter = 0;
let runCounter = 0;
let runTimer: ReturnType<typeof setTimeout> | null = null;
let toastCounter = 0;
let lastCoalesceKey = "";
let lastCoalesceAt = 0;

const READERS = [
  "io.read_csv",
  "io.read_excel",
  "io.read_spss",
  "io.read_stata",
  "io.read_parquet",
  "io.read_sqlite",
  "survey.read_survey",
];
const AFTER_DATA = ["explore.data_quality", "explore.describe", "explore.data_dictionary"];

/** Rule-based "Suggested next" (max 3, Hick–Hyman law). Phase 2 replaces this with knowledge/methods.yaml. */
export const SUGGESTED_NEXT: Record<string, string[]> = {
  ...Object.fromEntries(READERS.map((r) => [r, AFTER_DATA])),
  "explore.data_quality": ["explore.describe", "explore.frequencies", "explore.data_dictionary"],
  "explore.data_dictionary": ["explore.describe", "explore.frequencies"],
  "explore.describe": ["viz.histogram", "viz.box_plot", "stats.correlation"],
  "explore.frequencies": ["viz.bar_chart", "explore.crosstab"],
  "explore.crosstab": ["stats.chi_square", "viz.bar_chart"],
  "viz.histogram": ["explore.describe", "viz.box_plot"],
  "viz.box_plot": ["stats.t_test_independent", "stats.anova_oneway"],
  "viz.scatter_plot": ["stats.correlation", "stats.linear_regression"],
  "viz.bar_chart": ["stats.chi_square", "stats.anova_oneway"],
  "stats.correlation": ["viz.scatter_plot", "stats.linear_regression"],
  "stats.t_test_independent": ["viz.box_plot", "stats.mann_whitney"],
  "stats.t_test_paired": ["stats.wilcoxon"],
  "stats.anova_oneway": ["viz.box_plot", "stats.kruskal_wallis"],
  "stats.kruskal_wallis": ["viz.box_plot"],
  "stats.mann_whitney": ["viz.box_plot"],
  "stats.chi_square": ["viz.bar_chart"],
  "stats.linear_regression": ["viz.scatter_plot"],
  "stats.logistic_regression": ["explore.crosstab"],
  "survey.read_survey": ["survey.reverse_items", "survey.reliability", "explore.describe"],
  "survey.reverse_items": ["survey.reliability", "survey.scale_score", "survey.efa"],
  "survey.reliability": ["survey.scale_score", "survey.efa"],
  "survey.scale_score": ["explore.describe", "stats.t_test_independent", "stats.correlation"],
  "survey.efa": ["survey.reliability", "survey.scale_score"],
};

/**
 * A node added "after" a summary (a test, a chart, Describe…) is connected to the data that summary was
 * computed from: a histogram suggested from Describe should plot the data, not the summary table.
 */
export function dataSource(
  nodes: FlowNode[],
  edges: Edge[],
  manifests: Record<string, NodeManifest>,
  start: FlowNode | undefined,
): FlowNode | undefined {
  let cur = start;
  for (let depth = 0; cur && depth < 20; depth++) {
    if (producesData(manifests[cur.data.type])) return cur;
    const m = manifests[cur.data.type];
    const firstTableInput = m?.inputs.find((i) => i.type === "table")?.id;
    const up = edges.find((e) => e.target === cur!.id && e.targetHandle === firstTableInput);
    if (!up) return cur;
    cur = nodes.find((n) => n.id === up.source);
  }
  return cur;
}

/** Directly under ``src``, below every node already in that column, so an inserted step never overlaps. */
export function freeSpotBelow(nodes: FlowNode[], src: FlowNode): { x: number; y: number } {
  const column = nodes.filter((n) => Math.abs(n.position.x - src.position.x) < 240);
  return { x: src.position.x, y: Math.max(...column.map(bottom)) + GAP };
}

const GAP = 40;
/** Bottom edge of a node: its measured height once drawn (nodes grow with results), else a typical height. */
function bottom(n: FlowNode): number {
  return n.position.y + (n.measured?.height ?? 110);
}

function newId(type: string, existing: FlowNode[]): string {
  const base = type.split(".")[1] ?? "node";
  let id: string;
  do {
    nodeCounter += 1;
    id = `${base}_${nodeCounter}`;
  } while (existing.some((n) => n.id === id));
  return id;
}

/** Manifest defaults of a node's parameters. */
export function paramDefaults(m: NodeManifest): Record<string, unknown> {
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
  const snapshot = (coalesceKey?: string, label = "edit", actor: ChangeActor = "user") => {
    const now = Date.now();
    if (coalesceKey && coalesceKey === lastCoalesceKey && now - lastCoalesceAt < 1500) {
      lastCoalesceAt = now;
      return;
    }
    lastCoalesceKey = coalesceKey ?? "";
    lastCoalesceAt = now;
    const { nodes, edges, past } = get();
    set({
      past: [...past.slice(-MAX_HISTORY + 1), { nodes, edges, label, actor, at: now }],
      future: [],
      dirty: true,
    });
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
    question: "",
    plan: null,
    shared: false,
    ui: {},
    fitTick: 0,

    setManifests: (list) => set({ manifests: Object.fromEntries(list.map((m) => [m.id, m])) }),

    addNode: (type, opts = {}) => {
      const state = get();
      const m = state.manifests[type];
      if (!m) return null;
      snapshot(undefined, `add:${type}`);
      const id = newId(type, state.nodes);
      let position = opts.position;
      const from = dataSource(
        state.nodes,
        state.edges,
        state.manifests,
        opts.connectFrom ? state.nodes.find((n) => n.id === opts.connectFrom) : undefined,
      );
      if (!position && from) {
        // right of the source, below the nodes it already feeds (their real heights: no overlap)
        const fed = new Set(state.edges.filter((e) => e.source === from.id).map((e) => e.target));
        const siblings = state.nodes.filter((n) => fed.has(n.id));
        const x = from.position.x + (from.measured?.width ?? 256) + 64;
        position = { x, y: siblings.length ? Math.max(...siblings.map(bottom)) + GAP : from.position.y };
      }
      position ??= {
        x: 80 + (state.nodes.length % 4) * 280,
        y: 80 + Math.floor(state.nodes.length / 4) * 160,
      };
      const node: FlowNode = {
        id,
        type: "statflow",
        position,
        data: { type, params: { ...paramDefaults(m), ...(opts.params ?? {}) }, version: m.version },
      };
      let edges = state.edges;
      if (from) {
        const fm = state.manifests[from.data.type];
        const input = m.inputs[0];
        const output =
          fm?.outputs.find((o) => input && o.type === input.type && o.id === input.id) ??
          fm?.outputs.find((o) => input && o.type === input.type);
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
      snapshot(`params:${id}:${Object.keys(patch).join(",")}`, `params:${id}`);
      const at = Date.now();
      const mark = Object.fromEntries(Object.keys(patch).map((k) => [k, { by: "user" as const, at }]));
      set({
        nodes: get().nodes.map((n) =>
          n.id === id
            ? {
                ...n,
                data: {
                  ...n.data,
                  params: { ...n.data.params, ...patch },
                  provenance: { ...n.data.provenance, ...mark },
                },
              }
            : n,
        ),
      });
      get().scheduleRun();
    },

    onNodesChange: (changeset) => {
      const changes = changeset.toArray();
      const structural = changes.some((c) => c.type === "remove" || c.type === "add");
      const moved = changes.some((c) => c.type === "position" && !c.dragging);
      if (structural) snapshot(undefined, "remove");
      else if (moved) snapshot("move", "move");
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
      if (changes.some((c) => c.type === "remove")) snapshot(undefined, "disconnect");
      set({ edges: changeset.applyTo(get().edges) });
      if (changes.some((c) => c.type === "remove")) get().scheduleRun();
    },

    isValidConnection: (c) => get().connectionProblem(c) === null,

    connectionProblem: (c) => {
      const s = get();
      if (c.source === c.target) return { key: "connect.sameNode" };
      const out = outputType(s, c.source, c.sourceHandle);
      const inp = inputType(s, c.target, c.targetHandle);
      if (!out || !inp) return { key: "connect.unknown" };
      if (out !== inp) return { key: "connect.types", values: { out, inp } };
      // the target must not already lead back to the source (the workflow is a DAG)
      const seen = new Set<string>();
      const stack = [c.target];
      while (stack.length) {
        const id = stack.pop() as string;
        if (id === c.source) return { key: "connect.loop" };
        if (seen.has(id)) continue;
        seen.add(id);
        for (const e of s.edges) if (e.source === id) stack.push(e.target);
      }
      return null;
    },

    selectedCheck: null,
    setSelectedCheck: (c) => set({ selectedCheck: c }),
    changeNodeType: (id, type) => {
      snapshot(undefined, `custom:${type}`);
      set({
        nodes: get().nodes.map((n) => (n.id === id ? { ...n, data: { ...n.data, type } } : n)),
        dirty: true,
      });
      get().scheduleRun();
    },
    codeNodeId: null,
    openCode: (id) => set(id ? { codeNodeId: id, selectedId: id } : { codeNodeId: null }),
    hoverParam: null,
    setHoverParam: (id) => {
      if (get().hoverParam !== id) set({ hoverParam: id });
    },
    ranParams: {},
    renameNode: (id, label) => {
      snapshot(undefined, `rename:${id}`);
      set({
        nodes: get().nodes.map((n) =>
          n.id === id ? { ...n, data: { ...n.data, label: label.trim() || undefined } } : n,
        ),
        dirty: true,
      });
    },

    onConnect: (c) => {
      if (!get().isValidConnection(c)) return;
      snapshot(undefined, "connect");
      // an input accepts one connection: replace an existing one
      const edges = get().edges.filter((e) => !(e.target === c.target && e.targetHandle === c.targetHandle));
      set({ edges: addEdge({ ...c, id: `e_${c.source}_${c.target}_${c.targetHandle}` }, edges) });
      get().scheduleRun();
    },

    removeNode: (id) => {
      snapshot(undefined, `remove:${get().nodes.find((n) => n.id === id)?.data.type ?? ""}`);
      const { nodes, edges, results } = get();
      const rest = { ...results };
      delete rest[id];
      set({
        nodes: nodes.filter((n) => n.id !== id),
        edges: edges.filter((e) => e.source !== id && e.target !== id),
        results: rest,
        ...(get().codeNodeId === id ? { codeNodeId: null } : {}),
        selectedId: get().selectedId === id ? null : get().selectedId,
      });
      get().toast({ kind: "info", message: "toast.nodeRemoved", undo: true });
      get().scheduleRun();
    },

    insertAfterSource: (nodeId, type, params = {}) => {
      const state = get();
      const m = state.manifests[type];
      const start = state.nodes.find((n) => n.id === nodeId);
      const src = dataSource(state.nodes, state.edges, state.manifests, start);
      if (!m || !src || !m.inputs[0] || !m.outputs[0]) return null;
      const srcOut = state.manifests[src.data.type]?.outputs.find((o) => o.type === "table")?.id;
      if (!srcOut) return null;
      snapshot(undefined, `add:${type}`);
      const id = newId(type, state.nodes);
      const node: FlowNode = {
        id,
        type: "statflow",
        position: freeSpotBelow(state.nodes, src),
        data: { type, params: { ...paramDefaults(m), ...params }, version: m.version },
      };
      const out = m.outputs.find((o) => o.type === "table")!.id;
      const edges = state.edges.map((e) =>
        e.source === src.id && e.sourceHandle === srcOut
          ? { ...e, id: `e_${id}_${e.target}_${e.targetHandle}`, source: id, sourceHandle: out }
          : e,
      );
      edges.push({
        id: `e_${src.id}_${id}`,
        source: src.id,
        sourceHandle: srcOut,
        target: id,
        targetHandle: m.inputs[0].id,
      });
      set({ nodes: [...state.nodes, node], edges });
      get().toast({ kind: "success", message: "toast.fixAdded" });
      get().scheduleRun();
      return id;
    },

    select: (id) => set({ selectedId: id, nodes: get().nodes.map((n) => ({ ...n, selected: n.id === id })) }),

    undo: () => {
      const { past, future, nodes, edges } = get();
      const prev = past[past.length - 1];
      if (!prev) return;
      lastCoalesceKey = "";
      set({
        past: past.slice(0, -1),
        future: [{ ...prev, nodes, edges }, ...future],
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
        past: [...past, { ...next, nodes, edges }],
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
        ...(n.data.version ? { version: n.data.version } : {}),
        ...(n.data.provenance && Object.keys(n.data.provenance).length
          ? { provenance: n.data.provenance }
          : {}),
        ...(n.data.label ? { label: n.data.label } : {}),
      })),
      edges: get().edges.map((e) => ({
        id: e.id,
        source: e.source,
        source_port: e.sourceHandle ?? "",
        target: e.target,
        target_port: e.targetHandle ?? "",
      })),
    }),

    run: async (force) => {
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
        const manual = get().ui.runPolicy === "manual";
        const res = await api.run(workflow, undefined, manual ? { manual, force: force ?? [] } : {});
        if (ticket !== runCounter) return; // a newer run superseded this one
        const migrated = res.migrated ?? {};
        const nodes = Object.keys(migrated).length
          ? // saved parameters brought up to the current node version: show what actually runs (not an edit)
            get().nodes.map((n) =>
              migrated[n.id]
                ? {
                    ...n,
                    data: { ...n.data, params: migrated[n.id].params, version: migrated[n.id].version },
                  }
                : n,
            )
          : get().nodes;
        set({
          nodes,
          results: res.results,
          ranParams: Object.fromEntries(workflow.nodes.map((n) => [n.id, JSON.stringify(n.params)])),
          running: false,
          runError: null,
          lastRunMs: performance.now() - t0,
        });
      } catch (e) {
        if (ticket !== runCounter) return;
        const msg = e instanceof ApiError ? e.message : String(e);
        set({ running: false, runError: msg });
      }
    },

    runNode: (id) => get().run([id]),

    // live results (jamovi-style): re-run shortly after any change; unchanged nodes come from the cache
    scheduleRun: () => {
      if (runTimer) clearTimeout(runTimer);
      runTimer = setTimeout(() => void get().run(), 350);
    },

    setUi: (patch, opts) => set({ ui: { ...get().ui, ...patch }, ...(opts?.quiet ? {} : { dirty: true }) }),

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
      // the assistant conversation is saved with the project only if the user chose to keep it
      ui: Object.fromEntries(
        Object.entries(get().ui).filter(([k]) => k !== "conversation" || get().ui.keepConversation === true),
      ),
    }),

    loadProject: (p, path = null) => {
      const nodes: FlowNode[] = p.workflow.nodes.map((n) => ({
        id: n.id,
        type: "statflow",
        position: n.position,
        data: {
          type: n.type,
          params: n.params ?? {},
          ...(n.version ? { version: n.version } : {}),
          ...(n.provenance ? { provenance: n.provenance } : {}),
          ...(n.label ? { label: n.label } : {}),
        },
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
        codeNodeId: null,
        question: "",
        plan: null,
        shared: false,
        ui: p.ui ?? {},
        fitTick: get().fitTick + 1,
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
        codeNodeId: null,
        ui: {},
        question: "",
        plan: null,
        shared: false,
      }),

    markSaved: (path) => set({ projectPath: path, dirty: false }),

    toast: (t) => {
      const id = ++toastCounter;
      set({ toasts: [...get().toasts, { ...t, id }] });
      setTimeout(() => get().dismissToast(id), 6000);
    },
    dismissToast: (id) => set({ toasts: get().toasts.filter((t) => t.id !== id) }),

    applyGuide: (workflow, label) => {
      snapshot(undefined, label, "ai");
      const old = new Map(get().nodes.map((n) => [n.id, n]));
      const nodes: FlowNode[] = workflow.nodes.map((n) => {
        const prev = old.get(n.id);
        const unverified = (n as { unverified?: boolean }).unverified;
        const params = n.params ?? {};
        const at = Date.now();
        const provenance: Provenance = { ...prev?.data.provenance };
        for (const [k, v] of Object.entries(params))
          if (JSON.stringify(prev?.data.params[k]) !== JSON.stringify(v)) provenance[k] = { by: "ai", at };
        return {
          id: n.id,
          type: "statflow",
          position: prev?.position ?? n.position,
          data: {
            type: n.type,
            params,
            ...(Object.keys(provenance).length ? { provenance } : {}),
            ...(unverified ? { unverified: true } : {}),
            ...(n.version
              ? { version: n.version }
              : prev?.data.version
                ? { version: prev.data.version }
                : {}),
          },
        };
      });
      const edges: Edge[] = workflow.edges.map((e, i) => ({
        id: e.id ?? `e_${e.source}_${e.target}_${i}`,
        source: e.source,
        sourceHandle: e.source_port,
        target: e.target,
        targetHandle: e.target_port,
      }));
      set({ nodes, edges, fitTick: get().fitTick + 1 });
      void get().run();
    },

    applyChangeSet: (cs, actor) => {
      snapshot(undefined, `change:${cs.intent}`, actor);
      const at = Date.now();
      let nodes = get().nodes;
      let edges = get().edges;
      const removed = new Set<string>();
      for (const c of cs.changes) {
        if (c.op === "set" && c.node_id && c.param) {
          const param = c.param;
          nodes = nodes.map((n) =>
            n.id === c.node_id
              ? {
                  ...n,
                  data: {
                    ...n.data,
                    params: { ...n.data.params, [param]: c.to },
                    provenance: { ...n.data.provenance, [param]: { by: actor, at } },
                  },
                }
              : n,
          );
        } else if (c.op === "add_node" && c.node?.type) {
          const spec = c.node;
          const m = get().manifests[spec.type];
          const id = spec.id && !nodes.some((n) => n.id === spec.id) ? spec.id : newId(spec.type, nodes);
          nodes = [
            ...nodes,
            {
              id,
              type: "statflow",
              position: spec.position ?? { x: 0, y: 0 },
              data: {
                type: spec.type,
                params: { ...(m ? paramDefaults(m) : {}), ...(spec.params ?? {}) },
                version: m?.version,
                ...(spec.label ? { label: spec.label } : {}),
              },
            },
          ];
          for (const [k, inp] of (spec.inputs ?? []).entries()) {
            edges = addEdge(
              {
                id: `e_${inp.source}_${id}_${k}`,
                source: inp.source,
                sourceHandle: inp.source_port ?? "table",
                target: id,
                targetHandle: inp.target_port ?? "table",
              },
              edges,
            );
          }
        } else if (c.op === "remove_node" && c.node_id) {
          removed.add(c.node_id);
        } else if (c.op === "connect" && c.source && c.target) {
          edges = addEdge(
            {
              id: `e_${c.source}_${c.target}_${c.target_port}`,
              source: c.source,
              sourceHandle: c.source_port,
              target: c.target,
              targetHandle: c.target_port,
            },
            edges.filter((e) => !(e.target === c.target && e.targetHandle === c.target_port)),
          );
        } else if (c.op === "disconnect") {
          edges = edges.filter(
            (e) =>
              !(
                e.source === c.source &&
                e.sourceHandle === c.source_port &&
                e.target === c.target &&
                e.targetHandle === c.target_port
              ),
          );
        }
      }
      const results = { ...get().results };
      for (const id of removed) delete results[id];
      set({
        nodes: nodes.filter((n) => !removed.has(n.id)),
        edges: edges.filter((e) => !removed.has(e.source) && !removed.has(e.target)),
        results,
        selectedId: removed.has(get().selectedId ?? "") ? null : get().selectedId,
      });
      get().scheduleRun();
    },

    restore: (index) => {
      const target = get().past[index];
      if (!target) return;
      snapshot(undefined, "restore");
      set({ nodes: target.nodes, edges: target.edges });
      get().scheduleRun();
    },

    setJourney: (patch) => set(patch),
  };
});
