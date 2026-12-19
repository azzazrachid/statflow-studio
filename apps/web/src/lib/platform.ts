// Platform helpers: the same UI runs inside the Tauri desktop shell and in a plain browser (dev mode).

export const isTauri = (): boolean =>
  typeof window !== "undefined" && "__TAURI_INTERNALS__" in (window as unknown as Record<string, unknown>);

export interface BackendInfo {
  url: string;
  token: string;
}

export async function backendInfo(): Promise<BackendInfo> {
  if (isTauri()) {
    const { invoke } = await import("@tauri-apps/api/core");
    // waits until the Python core has started (see apps/desktop/src-tauri/src/sidecar.rs)
    const info = await invoke<{ port: number; token: string }>("backend_info");
    return { url: `http://127.0.0.1:${info.port}`, token: info.token };
  }
  return { url: import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8765", token: "" };
}

/** Native file dialog in the desktop app; returns an absolute path or null. */
export const DATA_EXTENSIONS = [
  "csv",
  "txt",
  "tsv",
  "xlsx",
  "xlsm",
  "sav",
  "zsav",
  "por",
  "dta",
  "parquet",
  "pq",
  "sqlite",
  "sqlite3",
  "db",
];

export async function pickFilePath(kind: "data" | "project", extensions?: string[]): Promise<string | null> {
  if (!isTauri()) return null;
  const { open } = await import("@tauri-apps/plugin-dialog");
  const filters =
    kind === "data"
      ? [{ name: "Data", extensions: extensions ?? DATA_EXTENSIONS }]
      : [{ name: "StatFlow project", extensions: ["sflow"] }];
  const res = await open({ multiple: false, directory: false, filters });
  return typeof res === "string" ? res : null;
}

export async function pickSavePath(defaultName: string): Promise<string | null> {
  if (!isTauri()) return null;
  const { save } = await import("@tauri-apps/plugin-dialog");
  return await save({
    defaultPath: defaultName,
    filters: [{ name: "StatFlow project", extensions: ["sflow"] }],
  });
}

/** Desktop "Save as" for exports (reports, code). Returns null in the browser. */
export async function pickSaveAs(
  defaultName: string,
  label: string,
  extensions: string[],
): Promise<string | null> {
  if (!isTauri()) return null;
  const { save } = await import("@tauri-apps/plugin-dialog");
  return await save({ defaultPath: defaultName, filters: [{ name: label, extensions }] });
}

/** Browser fallback: let the user choose a file with a hidden <input type=file>. */
export function chooseBrowserFile(accept: string): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.onchange = () => resolve(input.files?.[0] ?? null);
    input.oncancel = () => resolve(null);
    input.click();
  });
}

export function downloadText(filename: string, text: string, mime = "application/json"): void {
  const url = URL.createObjectURL(new Blob([text], { type: mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Subscribe to files dropped on the desktop window (Tauri gives real paths). */
export async function onDesktopFileDrop(handler: (paths: string[]) => void): Promise<() => void> {
  if (!isTauri()) return () => {};
  const { getCurrentWebview } = await import("@tauri-apps/api/webview");
  return await getCurrentWebview().onDragDropEvent((event) => {
    if (event.payload.type === "drop") handler(event.payload.paths);
  });
}

/** Path of a .sflow/.csv file the app was launched with (file association), if any. */
export async function launchFile(): Promise<string | null> {
  if (!isTauri()) return null;
  const { invoke } = await import("@tauri-apps/api/core");
  return await invoke<string | null>("launch_file");
}
