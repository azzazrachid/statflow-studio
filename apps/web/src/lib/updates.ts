// Updates from GitHub Releases (desktop app only). Signed by the release workflow; the Tauri updater refuses
// anything whose signature does not match the public key built into the app. Nothing is checked unless the
// person asks, or has turned on "check when StatFlow starts" (off by default).
import { isTauri } from "./platform";

export const AUTO_CHECK_KEY = "statflow.updateCheck";

export type UpdateState =
  | { kind: "unsupported" } // browser / dev mode: no updater
  | { kind: "none"; current: string }
  | { kind: "available"; current: string; version: string; notes: string; date?: string }
  | { kind: "error"; message: string };

interface Pending {
  download: (
    onEvent?: (e: { event: string; data?: { contentLength?: number; chunkLength?: number } }) => void,
  ) => Promise<void>;
  install: () => Promise<void>;
}
let pending: Pending | null = null;

export const autoCheckEnabled = (): boolean => localStorage.getItem(AUTO_CHECK_KEY) === "1";
export const setAutoCheck = (on: boolean): void => localStorage.setItem(AUTO_CHECK_KEY, on ? "1" : "0");

export async function checkForUpdate(): Promise<UpdateState> {
  if (!isTauri()) return { kind: "unsupported" };
  try {
    const [{ check }, { getVersion }] = await Promise.all([
      import("@tauri-apps/plugin-updater"),
      import("@tauri-apps/api/app"),
    ]);
    const current = await getVersion();
    const update = await check();
    if (!update) {
      pending = null;
      return { kind: "none", current };
    }
    pending = update;
    return {
      kind: "available",
      current,
      version: update.version,
      notes: update.body ?? "",
      date: update.date ?? undefined,
    };
  } catch (e) {
    return { kind: "error", message: e instanceof Error ? e.message : String(e) };
  }
}

/** Download, verify and install the update found by checkForUpdate, then restart. Reports 0–1 progress. */
export async function installUpdate(onProgress: (fraction: number | null) => void): Promise<void> {
  if (!pending) throw new Error("No update to install.");
  const { invoke } = await import("@tauri-apps/api/core");
  let total = 0;
  let done = 0;
  await pending.download((e) => {
    if (e.event === "Started") total = e.data?.contentLength ?? 0;
    else if (e.event === "Progress") {
      done += e.data?.chunkLength ?? 0;
      onProgress(total ? done / total : null);
    } else if (e.event === "Finished") onProgress(1);
  });
  // the installer replaces core/ too: stop the engine first so Windows does not keep its files locked
  await invoke("stop_engine");
  await pending.install();
  const { relaunch } = await import("@tauri-apps/plugin-process");
  await relaunch(); // on Windows the installer has already closed the app; elsewhere this restarts it
}
