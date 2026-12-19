import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { Preview } from "../api/types";
import { ReportView } from "./ReportView";

export function formatCell(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") {
    if (Number.isInteger(v)) return String(v);
    const a = Math.abs(v);
    if (a !== 0 && a < 0.001) return v.toExponential(2);
    return v.toFixed(a >= 100 ? 1 : a >= 1 ? 2 : 3);
  }
  return String(v);
}

export function TableView({ preview }: { preview: Extract<Preview, { kind: "table" }> }) {
  const { t } = useTranslation();
  return (
    <div>
      <p className="mb-1 text-xs text-muted">
        {t("inspector.rows", { rows: preview.n_rows, cols: preview.n_cols })}
        {preview.truncated && <> · {t("inspector.truncated", { n: preview.rows.length })}</>}
      </p>
      <div
        className="max-h-72 overflow-auto rounded-lg border border-base"
        dir="ltr"
        tabIndex={0}
        role="region"
        aria-label={t("inspector.tableRegion")}
      >
        <table className="w-full border-collapse text-xs tabular-nums">
          <thead className="surface-3 sticky top-0">
            <tr>
              {preview.columns.map((c) => (
                <th
                  key={c.name}
                  scope="col"
                  title={`${c.dtype}${c.missing ? ` · ${c.missing} missing` : ""}`}
                  className="whitespace-nowrap border-b border-base px-2 py-1 text-start font-semibold"
                >
                  {c.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.rows.map((row, i) => (
              <tr key={i} className="odd:bg-[var(--surface-2)]">
                {row.map((cell, j) => (
                  <td
                    key={j}
                    className={`whitespace-nowrap px-2 py-0.5 ${
                      preview.columns[j]?.kind === "numeric" ? "text-end" : "text-start"
                    } ${cell === null ? "text-muted" : ""}`}
                  >
                    {formatCell(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ChartView({ spec, dark }: { spec: Record<string, unknown>; dark: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let disposed = false;
    let finalize: (() => void) | undefined;
    void Promise.all([import("vega-embed"), import("vega-interpreter")]).then(
      ([{ default: embed }, interp]) => {
        if (disposed || !ref.current) return;
        void embed(ref.current, spec as never, {
          // CSP-safe: evaluate Vega expressions with an interpreter instead of eval/new Function
          ast: true,
          expr: interp.expressionInterpreter,
          actions: { export: true, source: false, compiled: false, editor: false },
          renderer: "svg",
          theme: dark ? "dark" : undefined,
          config: { background: "transparent", font: "Inter Variable, sans-serif" },
        }).then((r) => {
          if (disposed) r.finalize();
          else finalize = () => r.finalize();
        });
      },
    );
    return () => {
      disposed = true;
      finalize?.();
    };
  }, [spec, dark]);
  return (
    <div ref={ref} className="w-full" dir="ltr" role="img" aria-label={String(spec.description ?? "chart")} />
  );
}

export function PreviewView({ preview, dark, nodeId }: { preview: Preview; dark: boolean; nodeId?: string }) {
  switch (preview.kind) {
    case "report":
      return <ReportView report={preview} dark={dark} nodeId={nodeId} />;
    case "table":
      return <TableView preview={preview} />;
    case "chart":
      return <ChartView spec={preview.spec} dark={dark} />;
    case "text":
      return <p className="whitespace-pre-line text-sm leading-relaxed">{preview.text}</p>;
    case "scalar":
      return <p className="text-lg font-semibold tabular-nums">{formatCell(preview.value)}</p>;
    default:
      return <pre className="text-xs">{preview.repr}</pre>;
  }
}
