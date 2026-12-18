import { backendInfo, type BackendInfo } from "../lib/platform";
import type { NodeManifest, ProjectFile, RunResponse, SampleFile, Workflow } from "./types";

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
  nodes: () => request<NodeManifest[]>("/api/nodes"),
  run: (workflow: Workflow, targets?: string[]) =>
    request<RunResponse>("/api/workflow/run", {
      method: "POST",
      body: JSON.stringify({ workflow, targets }),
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
};
