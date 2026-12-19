import i18n from "../i18n";
import { backendInfo, type BackendInfo } from "../lib/platform";
import type {
  CodeView,
  ChartWarning,
  DashboardData,
  DiscoveryResult,
  Story,
  StoryInput,
  Mission,
  CodeLanguage,
  ExportResult,
  GlossaryTerm,
  GuideResponse,
  GuideSettings,
  NodeCheck,
  NodeManifest,
  Pitfall,
  Plan,
  ProjectFile,
  ReportFormat,
  RunResponse,
  SampleFile,
  StoryPart,
  TemplateInfo,
  Workflow,
} from "./types";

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
  guideAsk: (body: {
    workflow: Workflow;
    question: string;
    language: string;
    level?: string;
    provider?: string;
    plan?: Plan | null;
    method?: string | null;
  }) => request<GuideResponse>("/api/guide/ask", { method: "POST", body: JSON.stringify(body) }),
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
  guideSettings: () => request<GuideSettings>("/api/guide/settings"),
  saveGuideSettings: (changes: Partial<GuideSettings>) =>
    request<GuideSettings>("/api/guide/settings", { method: "PUT", body: JSON.stringify(changes) }),
  saveKey: (key: string) =>
    request<{ has_key: boolean }>("/api/guide/key", { method: "PUT", body: JSON.stringify({ key }) }),
  deleteKey: () => request<{ has_key: boolean }>("/api/guide/key", { method: "DELETE" }),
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
  }) => request<ExportResult>("/api/export/report", { method: "POST", body: JSON.stringify(body) }),
  exportCode: (body: {
    workflow: Workflow;
    language: CodeLanguage;
    title: string;
    quarto_engine?: string;
    path?: string;
  }) => request<ExportResult>("/api/export/code", { method: "POST", body: JSON.stringify(body) }),
};
