import i18n from "../i18n";
import { backendInfo, type BackendInfo } from "../lib/platform";
import type {
  AgentEstimate,
  AgentEvent,
  AutoSetup,
  BuildResult,
  AgentModel,
  WsLanguage,
  WsConstant,
  WsFile,
  WsRunResult,
  WsStatus,
  WsVariable,
  ChangeEntry,
  DebateEvent,
  SavedDebate,
  ChangeSet,
  CertificateResult,
  CodeView,
  ChartWarning,
  DashboardData,
  DataEditResult,
  DiscoveryResult,
  Story,
  StoryInput,
  Mission,
  CodeLanguage,
  DraftResult,
  ExportResult,
  ReportOutline,
  GlossaryTerm,
  GuideResponse,
  GuideSettings,
  GuideStreamEvent,
  HardwareInfo,
  HardwareModel,
  HubDetail,
  HubIndex,
  HubWorkflow,
  ProviderStatus,
  PullEvent,
  SharingLevel,
  ValidationIssue,
  NodeCheck,
  NodeManifest,
  Pitfall,
  Plan,
  ProjectFile,
  ResearchDetail,
  ResearchIndex,
  ReportFormat,
  RunResponse,
  SampleFile,
  StoryPart,
  StudyAnalysis,
  StudyCheck,
  StudyConfig,
  StudyExport,
  StudySession,
  StudySessionSummary,
  StudyTexts,
  TemplateInfo,
  TelemetrySettingsInfo,
  TelemetrySummary,
  Workflow,
} from "./types";

export type KeyProvider = "anthropic" | "openai";
type KeyState = { has_key: boolean; has_keys: GuideSettings["has_keys"] };
export interface GuideAskBody {
  workflow: Workflow;
  question: string;
  language: string;
  level?: string;
  provider?: string;
  plan?: Plan | null;
  method?: string | null;
  history?: { role: "user" | "assistant"; content: string }[];
  sharing?: SharingLevel;
  turn_id?: string;
  context_node?: string | null;
}

let infoPromise: Promise<BackendInfo> | null = null;

function info(): Promise<BackendInfo> {
  infoPromise ??= backendInfo();
  return infoPromise;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { url, token } = await info();
  const headers = new Headers(init.headers);
  if (token) headers.set("X-StatFlow-Token", token);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(url + path, { ...init, headers });
  } catch {
    throw new ApiError("engine_unreachable", 0);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

/**
 * POST a JSON body and read server-sent events (``data: {...}`` lines) as they arrive. EventSource cannot
 * send the engine token, so this reads the fetch body stream. Aborting ``signal`` closes the connection.
 */
export async function streamEvents<E>(
  path: string,
  body: unknown,
  onEvent: (event: E) => void,
  signal?: AbortSignal,
): Promise<void> {
  const { url, token } = await info();
  const headers = new Headers({ "Content-Type": "application/json" });
  if (token) headers.set("X-StatFlow-Token", token);
  let res: Response;
  try {
    res = await fetch(url + path, { method: "POST", headers, body: JSON.stringify(body), signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") return;
    throw new ApiError("engine_unreachable", 0);
  }
  if (!res.ok || !res.body) {
    let detail = res.statusText;
    try {
      const b = await res.json();
      detail = typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(detail, res.status);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let cut: number;
      while ((cut = buffer.indexOf("\n\n")) >= 0) {
        const chunk = buffer.slice(0, cut);
        buffer = buffer.slice(cut + 2);
        for (const line of chunk.split("\n")) {
          if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)) as E);
        }
      }
    }
  } catch (e) {
    if ((e as Error).name !== "AbortError") throw e;
  }
}

/** Wait for the engine to answer /api/health (cold start of the frozen Python core). */
export async function waitForEngine(timeoutMs = 30000): Promise<{ version: string; nodes: number }> {
  const start = Date.now();
  for (;;) {
    try {
      return await request<{ version: string; nodes: number }>("/api/health");
    } catch (e) {
      if (Date.now() - start > timeoutMs) throw e;
      await new Promise((r) => setTimeout(r, 250));
    }
  }
}

export const api = {
  /** Node manifests with labels and help in the interface language (English fallback). */
  nodes: (language: string = i18n.language) =>
    request<NodeManifest[]>(`/api/nodes?language=${encodeURIComponent(language)}`),
  /** Result sentences come back in the interface language; numbers and the cache do not depend on it. */
  /** ``manual``: heavy nodes wait for an explicit run; ``force`` lists the nodes the user ran (▶). */
  run: (workflow: Workflow, targets?: string[], opts: { manual?: boolean; force?: string[] } = {}) =>
    request<RunResponse>("/api/workflow/run", {
      method: "POST",
      body: JSON.stringify({ workflow, targets, language: i18n.language, ...opts }),
    }),
  /** Parameter problems and incoming columns of one node, without running the analysis (ADR 0025). */
  checkNode: (workflow: Workflow, nodeId: string) =>
    request<NodeCheck>("/api/nodes/validate", {
      method: "POST",
      body: JSON.stringify({ workflow, node_id: nodeId }),
    }),
  /** Executed, equivalent and standalone code of one node, its packages and a plain explanation. */
  nodeCode: (workflow: Workflow, nodeId: string) =>
    request<CodeView>("/api/nodes/code", {
      method: "POST",
      body: JSON.stringify({ workflow, node_id: nodeId, language: i18n.language }),
    }),
  /** "Edit as custom node": copy a node into the user's own toolbox; the built-in one is untouched. */
  customizeNode: (type: string) =>
    request<{ type: string; path: string }>("/api/nodes/customize", {
      method: "POST",
      body: JSON.stringify({ type }),
    }),
  saveNodeSource: (type: string, code: string) =>
    request<{ saved: boolean }>("/api/nodes/source", {
      method: "PUT",
      body: JSON.stringify({ type, code }),
    }),
  saveText: (path: string, content: string) =>
    request<{ path: string }>("/api/files/save-text", {
      method: "POST",
      body: JSON.stringify({ path, content }),
    }),
  sampleData: () => request<SampleFile[]>("/api/sample-data"),
  upload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file, file.name);
    return request<{ path: string; name: string; size: number }>("/api/files/upload", {
      method: "POST",
      body: fd,
    });
  },
  saveProject: (path: string, project: ProjectFile) =>
    request<{ path: string }>("/api/project/save", {
      method: "POST",
      body: JSON.stringify({ path, project }),
    }),
  loadProject: (path: string) =>
    request<ProjectFile>("/api/project/load", { method: "POST", body: JSON.stringify({ path }) }),
  templates: () => request<TemplateInfo[]>("/api/templates"),
  template: (id: string) => request<ProjectFile>(`/api/templates/${encodeURIComponent(id)}`),
  saveTemplate: (body: { title: string; description: string; workflow: Workflow }) =>
    request<TemplateInfo>("/api/templates", { method: "POST", body: JSON.stringify(body) }),
  deleteTemplate: (id: string) =>
    request<{ deleted: boolean }>(`/api/templates/${encodeURIComponent(id)}`, { method: "DELETE" }),
  glossary: (lang: string) =>
    request<{ language: string; terms: Record<string, GlossaryTerm> }>(
      `/api/knowledge/glossary?lang=${encodeURIComponent(lang)}`,
    ),
  pitfalls: (workflow: Workflow, question = "", plan: Plan | null = null) =>
    request<{ pitfalls: Pitfall[] }>("/api/advisor/pitfalls", {
      method: "POST",
      body: JSON.stringify({ workflow, question, plan }),
    }),
  guideAsk: (body: GuideAskBody) =>
    request<GuideResponse>("/api/guide/ask", { method: "POST", body: JSON.stringify(body) }),
  guideAskStream: (body: GuideAskBody, onEvent: (e: GuideStreamEvent) => void, signal?: AbortSignal) =>
    streamEvents<GuideStreamEvent>("/api/guide/ask/stream", body, onEvent, signal),
  /** Multi-agent debate (Preview): messages stream in as agents speak; cancel with guideCancel(turn_id). */
  agentsDebateStream: (
    body: {
      workflow: Workflow;
      question: string;
      language: string;
      sharing: SharingLevel;
      turn_id: string;
      plan?: Plan | null;
      provider?: string;
    },
    onEvent: (e: DebateEvent) => void,
    signal?: AbortSignal,
  ) => streamEvents<DebateEvent>("/api/agents/recommend/stream", body, onEvent, signal),
  guideCancel: (turn_id: string) =>
    request<{ cancelled: boolean }>("/api/guide/cancel", {
      method: "POST",
      body: JSON.stringify({ turn_id }),
    }),
  providerStatus: (provider?: string, refresh = false) =>
    request<ProviderStatus>(
      `/api/guide/provider/status?refresh=${refresh}${provider ? `&provider=${encodeURIComponent(provider)}` : ""}`,
    ),
  providerModels: (provider: string, url?: string) =>
    request<{ available: boolean; models: string[]; detail?: string }>(
      `/api/guide/models?provider=${encodeURIComponent(provider)}${url ? `&url=${encodeURIComponent(url)}` : ""}`,
    ),
  hardware: () => request<HardwareInfo>("/api/guide/hardware"),
  ollamaSize: (name: string) =>
    request<{ name: string; size: number; fits: HardwareModel["fits"] }>(
      `/api/guide/ollama/size?name=${encodeURIComponent(name)}`,
    ),
  ollamaPull: (name: string, onEvent: (e: PullEvent) => void, signal?: AbortSignal) =>
    streamEvents<PullEvent>("/api/guide/ollama/pull", { name }, onEvent, signal),
  workflowIssues: (workflow: Workflow) =>
    request<{ issues: Record<string, ValidationIssue[]> }>("/api/workflow/issues", {
      method: "POST",
      body: JSON.stringify({ workflow }),
    }),
  /** Validate a change set as a whole (diff card edits, "apply to the others"); nothing is applied. */
  validateChanges: (
    workflow: Workflow,
    changeSet: { intent: string; changes: Partial<ChangeEntry>[]; explanation?: string },
    allowedNodes: string[] | null,
  ) =>
    request<ChangeSet>("/api/changes/validate", {
      method: "POST",
      body: JSON.stringify({ workflow, change_set: changeSet, allowed_nodes: allowedNodes }),
    }),
  guideExplain: (body: { workflow: Workflow; question: string; plan: Plan | null; level?: string }) =>
    request<{ message: string; story: StoryPart[]; pitfalls: Pitfall[] }>("/api/guide/explain", {
      method: "POST",
      body: JSON.stringify({ language: i18n.language, ...body }),
    }),
  discover: (body: { workflow: Workflow; node_id: string; language?: string; limit?: number }) =>
    request<DiscoveryResult>("/api/insights/discover", { method: "POST", body: JSON.stringify(body) }),
  story: (body: { workflow: Workflow; language: string } & Partial<StoryInput>) =>
    request<Story>("/api/story", { method: "POST", body: JSON.stringify(body) }),
  storyHtml: (
    body: {
      workflow: Workflow;
      language: string;
      charts: Record<string, string[]>;
      chart_titles: Record<string, string>;
      path?: string;
    } & Partial<StoryInput>,
  ) =>
    request<{ filename: string; content?: string; path?: string }>("/api/story", {
      method: "POST",
      body: JSON.stringify({ ...body, format: "html" }),
    }),
  dashboard: (workflow: Workflow, language: string) =>
    request<DashboardData>("/api/dashboard", {
      method: "POST",
      body: JSON.stringify({ workflow, language }),
    }),
  dashboardHtml: (body: {
    workflow: Workflow;
    language: string;
    title: string;
    kpis: string[];
    charts: string[];
    images: Record<string, string>;
    footer: boolean;
    path?: string;
  }) =>
    request<{ filename: string; content?: string; path?: string }>("/api/dashboard", {
      method: "POST",
      body: JSON.stringify({ ...body, format: "html" }),
    }),
  chartWarnings: (spec: Record<string, unknown>, language: string) =>
    request<ChartWarning[]>("/api/dashboard/warnings", {
      method: "POST",
      body: JSON.stringify({ spec, language }),
    }),
  missions: (language: string) =>
    request<Mission[]>(`/api/academy/missions?language=${encodeURIComponent(language)}`),
  checkMission: (mission_id: string, workflow: Workflow) =>
    request<{ mission_id: string; steps: (boolean | null)[] }>("/api/academy/check", {
      method: "POST",
      body: JSON.stringify({ mission_id, workflow }),
    }),
  // multi-agent configuration (Stage 3)
  agentsEstimate: (workflow: Workflow, question: string, settings?: Partial<GuideSettings>) =>
    request<AgentEstimate>("/api/agents/estimate", {
      method: "POST",
      body: JSON.stringify({
        workflow,
        question,
        language: i18n.language,
        ...(settings ? { settings } : {}),
      }),
    }),
  agentsAutoSetup: (preference: "private" | "balanced" | "quality") =>
    request<AutoSetup>("/api/agents/auto-setup", { method: "POST", body: JSON.stringify({ preference }) }),
  // a whole workflow from a research goal (Stage 7): one change set, confirmed in the interface
  guideBuild: (workflow: Workflow, question: string) =>
    request<BuildResult>("/api/guide/build", {
      method: "POST",
      body: JSON.stringify({ workflow, question, language: i18n.language }),
    }),
  // code workspace (ADR 0029)
  wsStatus: (ws: string) => request<WsStatus>(`/api/workspace/status?ws=${encodeURIComponent(ws)}`),
  wsRun: (ws: string, language: WsLanguage, code: string) =>
    request<WsRunResult>("/api/workspace/run", {
      method: "POST",
      body: JSON.stringify({ ws, language, code }),
    }),
  wsLoad: (ws: string, language: WsLanguage, workflow: Workflow, node_id: string, name: string) =>
    request<{ name: string; rows: number; columns: number; vars: WsVariable[] }>("/api/workspace/load", {
      method: "POST",
      body: JSON.stringify({ ws, language, workflow, node_id, name }),
    }),
  wsReset: (ws: string, language: WsLanguage) =>
    request<{ reset: boolean }>("/api/workspace/reset", {
      method: "POST",
      body: JSON.stringify({ ws, language }),
    }),
  wsStop: (ws: string) =>
    request<{ stopped: boolean }>("/api/workspace/stop", { method: "POST", body: JSON.stringify({ ws }) }),
  wsFiles: (ws: string) =>
    request<{ folder: string; files: WsFile[] }>(`/api/workspace/files?ws=${encodeURIComponent(ws)}`),
  wsReadFile: (ws: string, path: string) =>
    request<{ path: string; content: string }>(
      `/api/workspace/file?ws=${encodeURIComponent(ws)}&path=${encodeURIComponent(path)}`,
    ),
  wsWriteFile: (ws: string, path: string, content: string) =>
    request<{ path: string }>("/api/workspace/file", {
      method: "PUT",
      body: JSON.stringify({ ws, path, content }),
    }),
  wsConstants: (code: string) =>
    request<{ constants: WsConstant[] }>("/api/workspace/constants", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),
  wsSaveNode: (body: { name: string; code: string; params: string[]; seed: number; summary?: string }) =>
    request<{ type: string; name: string; params: string[] }>("/api/workspace/save-node", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  agentStart: (ws: string, model: string, sharing: SharingLevel) =>
    request<{ models: AgentModel[]; model: string }>("/api/workspace/agent/start", {
      method: "POST",
      body: JSON.stringify({ ws, model, sharing }),
    }),
  agentStream: (
    body: { ws: string; model: string; sharing: SharingLevel; prompt: string },
    onEvent: (e: AgentEvent) => void,
    signal?: AbortSignal,
  ) => streamEvents<AgentEvent>("/api/workspace/agent/stream", body, onEvent, signal),
  agentDecide: (ws: string, id: string, allow: boolean) =>
    request<{ decided: boolean }>("/api/workspace/agent/decide", {
      method: "POST",
      body: JSON.stringify({ ws, id, allow }),
    }),
  agentCancel: (ws: string) =>
    request<{ cancelled: boolean }>("/api/workspace/agent/cancel", {
      method: "POST",
      body: JSON.stringify({ ws }),
    }),
  guideSettings: () => request<GuideSettings>("/api/guide/settings"),
  saveGuideSettings: (changes: Partial<GuideSettings>) =>
    request<GuideSettings>("/api/guide/settings", { method: "PUT", body: JSON.stringify(changes) }),
  saveKey: (key: string, provider: KeyProvider = "anthropic") =>
    request<KeyState>("/api/guide/key", { method: "PUT", body: JSON.stringify({ key, provider }) }),
  deleteKey: (provider: KeyProvider = "anthropic") =>
    request<KeyState>(`/api/guide/key?provider=${provider}`, { method: "DELETE" }),
  ollamaModels: (url?: string) =>
    request<{ available: boolean; models: string[]; detail?: string }>(
      `/api/guide/ollama/models${url ? `?url=${encodeURIComponent(url)}` : ""}`,
    ),
  exportReport: (body: {
    workflow: Workflow;
    format: ReportFormat;
    title: string;
    author: string;
    language: string;
    level: string;
    theme: string;
    charts: Record<string, string[]>;
    path?: string;
    outline?: ReportOutline;
    debates?: SavedDebate[];
  }) => request<ExportResult>("/api/export/report", { method: "POST", body: JSON.stringify(body) }),
  draftSection: (body: {
    workflow: Workflow;
    section: "intro" | "results" | "discussion";
    language: string;
    sharing?: string;
  }) => request<DraftResult>("/api/guide/draft", { method: "POST", body: JSON.stringify(body) }),
  exportCode: (body: {
    workflow: Workflow;
    language: CodeLanguage;
    title: string;
    quarto_engine?: string;
    path?: string;
  }) => request<ExportResult>("/api/export/code", { method: "POST", body: JSON.stringify(body) }),
  studyConfig: () => request<StudyConfig>("/api/study/config"),
  studyTexts: (language: string = i18n.language) =>
    request<StudyTexts>(`/api/study/texts?lang=${encodeURIComponent(language)}`),
  studyStart: (body: {
    condition: string;
    set: string;
    profile?: Record<string, unknown>;
    participant?: string;
  }) => request<StudySession>("/api/study/sessions", { method: "POST", body: JSON.stringify(body) }),
  studySessions: () => request<StudySessionSummary[]>("/api/study/sessions"),
  studySession: (participant: string, condition = "") =>
    request<StudySession>(
      `/api/study/sessions/${encodeURIComponent(participant)}${condition ? `?condition=${encodeURIComponent(condition)}` : ""}`,
    ),
  studyUpdate: (participant: string, body: Record<string, unknown>, condition = "") =>
    request<StudySession>(
      `/api/study/sessions/${encodeURIComponent(participant)}${condition ? `?condition=${encodeURIComponent(condition)}` : ""}`,
      { method: "PATCH", body: JSON.stringify(body) },
    ),
  studyCheck: (body: { task_id: string; set: string; workflow: Workflow }) =>
    request<StudyCheck>("/api/study/check", { method: "POST", body: JSON.stringify(body) }),
  studyExport: (participants?: string[]) =>
    request<StudyExport>("/api/study/export", {
      method: "POST",
      body: JSON.stringify({ participants: participants ?? null }),
    }),
  studyAnalysis: (participants?: string[]) =>
    request<StudyAnalysis>("/api/study/analysis", {
      method: "POST",
      body: JSON.stringify({ participants: participants ?? null }),
    }),
  telemetrySettings: () => request<TelemetrySettingsInfo>("/api/telemetry/settings"),
  setTelemetry: (enabled: boolean) =>
    request<{ enabled: boolean }>("/api/telemetry/settings", {
      method: "PUT",
      body: JSON.stringify({ enabled }),
    }),
  telemetryEvent: (event: string, props: Record<string, unknown> = {}) =>
    request<{ recorded: boolean }>("/api/telemetry/events", {
      method: "POST",
      body: JSON.stringify({ event, props }),
    }),
  telemetrySummary: () => request<TelemetrySummary>("/api/telemetry/summary"),
  telemetryExport: (format = "jsonl") =>
    request<{ format: string; text: string }>(`/api/telemetry/export?format=${format}`),
  telemetryClear: () => request<{ cleared: number }>("/api/telemetry", { method: "DELETE" }),
  certificate: (body: {
    workflow: Workflow;
    result_hashes: Record<string, string>;
    title: string;
    language: string;
    format: string;
    verify?: boolean;
    path?: string;
  }) =>
    request<CertificateResult>("/api/reproducibility/certificate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  hub: (filter: { q?: string; category?: string; method?: string } = {}) => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(filter)) if (v) params.set(k, v);
    const qs = params.toString();
    return request<HubIndex>(`/api/hub${qs ? `?${qs}` : ""}`);
  },
  hubInstalled: () => request<HubWorkflow[]>("/api/hub/installed"),
  hubDetail: (id: string) => request<HubDetail>(`/api/hub/${encodeURIComponent(id)}`),
  hubInstall: (id: string) =>
    request<{ installed: boolean; workflow: HubWorkflow }>(`/api/hub/${encodeURIComponent(id)}/install`, {
      method: "POST",
    }),
  hubUninstall: (id: string) =>
    request<{ uninstalled: boolean }>(`/api/hub/${encodeURIComponent(id)}`, { method: "DELETE" }),
  researchProjects: () => request<ResearchIndex>("/api/research"),
  researchCreate: (body: { title: string; kind?: string; language?: string }) =>
    request<ResearchDetail>("/api/research", { method: "POST", body: JSON.stringify(body) }),
  researchProject: (id: string) => request<ResearchDetail>(`/api/research/${encodeURIComponent(id)}`),
  researchUpdate: (id: string, patch: Record<string, unknown>) =>
    request<ResearchDetail>(`/api/research/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ patch }),
    }),
  researchDelete: (id: string) =>
    request<{ deleted: boolean }>(`/api/research/${encodeURIComponent(id)}`, { method: "DELETE" }),
  dataEdit: (body: {
    workflow: Workflow;
    node_id: string;
    edits: Record<string, unknown>[];
    title?: string;
    expected_hash?: string | null;
  }) => request<DataEditResult>("/api/data/edit", { method: "POST", body: JSON.stringify(body) }),
};
