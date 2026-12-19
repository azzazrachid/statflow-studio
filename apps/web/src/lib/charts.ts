import type { NodeResult } from "../api/types";

/** Render a Vega-Lite spec off-screen to a base64 PNG (for Word/PDF/HTML reports). */
export async function specToPng(spec: Record<string, unknown>, scale = 2): Promise<string> {
  const [{ default: embed }, interp] = await Promise.all([import("vega-embed"), import("vega-interpreter")]);
  const host = document.createElement("div");
  host.style.cssText = "position:fixed;left:-10000px;top:0;width:640px";
  document.body.appendChild(host);
  try {
    const r = await embed(host, spec as never, {
      ast: true,
      expr: interp.expressionInterpreter,
      actions: false,
      renderer: "canvas",
      config: { background: "white", font: "Inter Variable, sans-serif" },
    });
    const url = await r.view.toImageURL("png", scale);
    r.finalize();
    return url.replace(/^data:image\/png;base64,/, "");
  } finally {
    host.remove();
  }
}

/** PNGs per node: chart nodes and the charts inside results (e.g. scree or residual plots). */
export async function chartImages(results: Record<string, NodeResult>): Promise<Record<string, string[]>> {
  const out: Record<string, string[]> = {};
  for (const [id, res] of Object.entries(results)) {
    for (const p of Object.values(res.outputs ?? {})) {
      const specs = p.kind === "chart" ? [p.spec] : p.kind === "report" ? p.charts : [];
      for (const spec of specs) {
        try {
          (out[id] ??= []).push(await specToPng(spec));
        } catch {
          /* a chart that cannot render is reported as missing in the document */
        }
      }
    }
  }
  return out;
}

export function downloadBase64(filename: string, b64: string, mime: string): void {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
