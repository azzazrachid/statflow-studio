/**
 * Local usage log of the interface (Phase 4, §14.2): fire-and-forget events, nothing leaves the PC.
 *
 * Only event names and small numbers are sent to the local engine; never data values, file names or
 * question texts.
 */

import { api } from "../api/client";
import { useWorkflow } from "../store/workflow";

export type Props = Record<string, number | string | boolean>;

/** Record one event in the local log (the engine drops it when the log is off). */
export function track(event: string, props: Props = {}): void {
  const record = api.telemetryEvent;
  if (typeof record !== "function") return; // a test double without the endpoint
  void record(event, props).catch(() => {});
}

/**
 * Follow the workflow store and record runs, errors and the first result of the session.
 * Returns the unsubscribe function.
 */
export function watchTelemetry(): () => void {
  let firstResult = false;
  return useWorkflow.subscribe((s, prev) => {
    if (s.runError && s.runError !== prev.runError) track("run_error", { code: 0 });
    if (s.results === prev.results) return;
    const statuses = Object.values(s.results);
    if (!statuses.length) return;
    const errors = statuses.filter((r) => r.status === "error").length;
    track("run", { nodes: statuses.length, done: statuses.length - errors, errors });
    if (!firstResult && statuses.some((r) => r.status === "done" || r.status === "cached")) {
      firstResult = true;
      track("first_result", { ms: Math.round(performance.now()) });
    }
  });
}
