import { MathText } from "./MathText";
import { ArrowRight, BookOpen, Check, Copy, Download, Wrench } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { GlossaryText } from "./Glossary";
import type { AssumptionCheck, CellFormat, Report, ReportTable } from "../api/types";
import { downloadText } from "../lib/platform";
import { useWorkflow } from "../store/workflow";
import { ChartView } from "./ResultView";

// ---------------------------------------------------------------- APA number formatting (mirrors stats/apa.py)
function finite(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function bounded(v: number, digits = 2): string {
  const s = v.toFixed(digits);
  return s.replace(/^(-?)0\./, "$1.");
}

export function formatValue(v: unknown, format: CellFormat): string {
  if (v === null || v === undefined || v === "") return "—";
  if (format === "text" || typeof v !== "number") return String(v);
  const n = finite(v);
  if (n === null) return "—";
  switch (format) {
    case "int":
      return Number.isInteger(n) ? String(n) : n.toFixed(1);
    case "df": // integer degrees of freedom stay integers; Welch-type df get two decimals (like apa.df_text)
      return Math.abs(n - Math.round(n)) < 1e-9 ? String(Math.round(n)) : n.toFixed(2);
    case "p":
      if (n < 0.001) return "< .001";
      if (n >= 0.9995) return "> .999";
      return bounded(n, 3);
    case "bounded":
      return bounded(n, 2);
    case "pct":
      return `${(n * 100).toFixed(1)}%`;
    case "num3":
      return n.toFixed(3);
    case "num4":
      return n.toFixed(4);
    default:
      return Math.abs(n) >= 1e6 ? n.toExponential(2) : n.toFixed(2);
  }
}

// ---------------------------------------------------------------- export helpers
function escapeHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

/** An APA-style table (no vertical lines; rules above and below the header and at the end). */
export function tableToHtml(table: ReportTable, number?: number): string {
  const cell = "padding:2pt 8pt;";
  const head = table.columns
    .map(
      (c) =>
        `<th style="${cell}border-top:1px solid #000;border-bottom:1px solid #000;text-align:${c.format === "text" ? "left" : "center"};font-weight:normal">${escapeHtml(c.label)}</th>`,
    )
    .join("");
  const body = table.rows
    .map((r, i) => {
      const last = i === table.rows.length - 1 ? "border-bottom:1px solid #000;" : "";
      return `<tr>${table.columns
        .map(
          (c) =>
            `<td style="${cell}${last}text-align:${c.format === "text" ? "left" : "right"}">${escapeHtml(formatValue(r[c.key], c.format))}</td>`,
        )
        .join("")}</tr>`;
    })
    .join("");
  const caption =
    `<p style="margin:0"><b>Table${number ? ` ${number}` : ""}</b></p>` +
    `<p style="margin:0 0 4pt 0"><i>${escapeHtml(table.title)}</i></p>`;
  const note = table.note ? `<p style="margin:4pt 0 0 0"><i>Note.</i> ${escapeHtml(table.note)}</p>` : "";
  return (
    `<div style="font-family:'Times New Roman',serif;font-size:12pt">${caption}<table style="border-collapse:collapse">` +
    `<thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>${note}</div>`
  );
}

export function tableToText(table: ReportTable): string {
  const lines = [table.columns.map((c) => c.label).join("\t")];
  for (const r of table.rows)
    lines.push(table.columns.map((c) => formatValue(r[c.key], c.format)).join("\t"));
  return `${table.title}\n${lines.join("\n")}${table.note ? `\nNote. ${table.note}` : ""}`;
}

export function tableToCsv(table: ReportTable): string {
  const q = (v: unknown) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n;]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [
    table.columns.map((c) => q(c.label)).join(","),
    ...table.rows.map((r) => table.columns.map((c) => q(r[c.key])).join(",")),
  ].join("\n");
}

export async function copyRich(html: string, text: string): Promise<boolean> {
  try {
    if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/html": new Blob([html], { type: "text/html" }),
          "text/plain": new Blob([text], { type: "text/plain" }),
        }),
      ]);
      return true;
    }
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------- explanation level (persisted)
const LEVEL_KEY = "statflow.explanationLevel";
function useLevel(): [number, (n: number) => void] {
  const [level, setLevel] = useState<number>(() => Number(localStorage.getItem(LEVEL_KEY) ?? 2) || 2);
  return [
    level,
    (n) => {
      localStorage.setItem(LEVEL_KEY, String(n));
      setLevel(n);
    },
  ];
}

const LIGHT: Record<AssumptionCheck["status"], string> = {
  green: "bg-[var(--color-ok)]",
  amber: "bg-[var(--color-warn)]",
  red: "bg-[var(--color-err)]",
  grey: "bg-gray-400",
};

function CopyButton({ onCopy, label }: { onCopy: () => Promise<boolean>; label: string }) {
  const { t } = useTranslation();
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="btn !px-2 !py-1 text-xs"
      onClick={async () => {
        if (await onCopy()) {
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        }
      }}
      title={label}
    >
      {done ? <Check size={13} aria-hidden /> : <Copy size={13} aria-hidden />}
      {done ? t("report.copied") : label}
    </button>
  );
}

export function ReportTableView({ table, number }: { table: ReportTable; number?: number }) {
  const { t } = useTranslation();
  return (
    <figure className="space-y-1">
      <figcaption className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold">{table.title}</span>
        <span className="flex gap-1">
          <CopyButton
            label={t("report.copyWord")}
            onCopy={() => copyRich(tableToHtml(table, number), tableToText(table))}
          />
          <button
            type="button"
            className="btn !px-2 !py-1 text-xs"
            onClick={() =>
              downloadText(
                `${table.title.replace(/[^\p{L}\p{N}]+/gu, "_")}.csv`,
                "\ufeff" + tableToCsv(table),
                "text/csv;charset=utf-8",
              )
            }
            title={t("report.downloadCsv")}
            aria-label={t("report.downloadCsv")}
          >
            <Download size={13} aria-hidden />
          </button>
        </span>
      </figcaption>
      <div className="max-h-80 overflow-auto rounded-lg border border-base" dir="ltr">
        <table className="w-full border-collapse text-xs tabular-nums">
          <thead className="surface-3 sticky top-0">
            <tr>
              {table.columns.map((c) => (
                <th
                  key={c.key}
                  scope="col"
                  className={`whitespace-nowrap border-b border-base px-2 py-1 font-semibold ${c.format === "text" ? "text-start" : "text-end"}`}
                >
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((r, i) => (
              <tr key={i} className="odd:bg-[var(--surface-2)]">
                {table.columns.map((c) => (
                  <td
                    key={c.key}
                    className={`whitespace-nowrap px-2 py-0.5 ${c.format === "text" ? "text-start" : "text-end"}`}
                  >
                    {c.format === "text" && ["green", "amber", "red"].includes(String(r[c.key])) ? (
                      <span className={`inline-block h-2.5 w-2.5 rounded-full ${LIGHT[r[c.key] as "red"]}`} />
                    ) : (
                      formatValue(r[c.key], c.format)
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.note && <p className="text-[11px] text-muted">{table.note}</p>}
    </figure>
  );
}

export function ReportView({ report, nodeId, dark }: { report: Report; nodeId?: string; dark: boolean }) {
  const { t } = useTranslation();
  const [level, setLevel] = useLevel();
  const addNode = useWorkflow((s) => s.addNode);
  const insertAfterSource = useWorkflow((s) => s.insertAfterSource);
  const manifests = useWorkflow((s) => s.manifests);
  const problems = report.assumptions.filter((a) => a.status === "red" || a.status === "amber");
  const isFix = (node: string) => manifests[node]?.category === "prep";

  const copyAll = () => {
    const parts = [report.answer, level >= 2 ? report.explanation : "", report.technical].filter(Boolean);
    const html =
      `<div style="font-family:'Times New Roman',serif;font-size:12pt">` +
      parts.map((p) => `<p>${escapeHtml(p)}</p>`).join("") +
      report.tables.map((tb, i) => tableToHtml(tb, i + 1)).join("<br/>") +
      `</div>`;
    const text = [...parts, ...report.tables.map(tableToText)].join("\n\n");
    return copyRich(html, text);
  };

  return (
    <article className="space-y-3" data-testid="report">
      <div className="flex items-center justify-between gap-2">
        <div
          role="radiogroup"
          aria-label={t("report.level")}
          className="flex rounded-lg border border-base p-0.5 text-xs"
        >
          {[1, 2, 3].map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={level === n}
              onClick={() => setLevel(n)}
              className={`rounded-md px-2 py-0.5 ${level === n ? "bg-[var(--color-accent)] text-white" : ""}`}
              data-testid={`level-${n}`}
            >
              {t(`report.level${n}`)}
            </button>
          ))}
        </div>
        <CopyButton label={t("report.copyAll")} onCopy={copyAll} />
      </div>

      <div className="rounded-lg border-s-4 border-[var(--color-accent)] bg-[var(--color-accent-soft)] p-3">
        <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
          {t("report.answer")}
        </p>
        <p className="text-sm font-medium leading-relaxed whitespace-pre-line" data-testid="report-answer">
          <MathText text={report.answer} />
        </p>
        {level >= 2 && report.explanation && (
          <p className="mt-2 text-sm leading-relaxed whitespace-pre-line" data-testid="report-explanation">
            <GlossaryText text={report.explanation} />
          </p>
        )}
      </div>

      {report.assumptions.length > 0 && (
        <section aria-label={t("report.checks")}>
          <h4 className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
            {t("report.checks")}
          </h4>
          <ul className="space-y-1">
            {report.assumptions.map((a, i) => (
              <li key={`${a.id}-${i}`} className="text-xs" dir="ltr">
                <details open={a.status === "red"}>
                  <summary className="flex cursor-pointer items-center gap-2">
                    <span
                      className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${LIGHT[a.status]}`}
                      aria-hidden
                    />
                    <span className="sr-only">{t(`report.status.${a.status}`)}</span>
                    <span className="font-medium">{a.label}</span>
                  </summary>
                  <p className="ms-4.5 mt-1 leading-snug text-muted">{a.detail}</p>
                  {a.fix && <p className="ms-4.5 mt-0.5 leading-snug">→ {a.fix}</p>}
                </details>
              </li>
            ))}
          </ul>
        </section>
      )}

      {report.alternatives.length > 0 && (
        <section className="space-y-1">
          <h4 className="text-[11px] font-semibold uppercase tracking-wide text-muted">
            {isFix(report.alternatives[0].node) ? t("report.fixes") : t("report.alternatives")}
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {report.alternatives.map((alt, i) => (
              <button
                key={`${alt.node}-${i}`}
                type="button"
                className="btn text-xs"
                title={alt.reason}
                data-testid={`alt-${alt.node}`}
                onClick={() =>
                  isFix(alt.node) && nodeId
                    ? insertAfterSource(nodeId, alt.node, alt.params)
                    : addNode(alt.node, { connectFrom: nodeId, params: alt.params })
                }
              >
                {isFix(alt.node) ? <Wrench size={13} aria-hidden /> : <ArrowRight size={13} aria-hidden />}
                {alt.label}
                {alt.params.columns && Array.isArray(alt.params.columns)
                  ? `: ${(alt.params.columns as string[]).join(", ")}`
                  : ""}
              </button>
            ))}
          </div>
        </section>
      )}

      {problems.length === 0 && report.assumptions.length > 0 && level === 1 && (
        <p className="text-xs text-muted">{t("report.allGreen")}</p>
      )}

      {level >= 3 && (
        <>
          {report.technical && (
            <section>
              <h4 className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
                {t("report.technical")}
              </h4>
              <p
                className="rounded-lg bg-[var(--surface-2)] p-2 font-serif text-sm"
                data-testid="report-technical"
              >
                <MathText text={report.technical} />
              </p>
            </section>
          )}
          {report.tables.map((tb, i) => (
            <ReportTableView key={`${tb.title}-${i}`} table={tb} number={i + 1} />
          ))}
          {report.charts.map((c, i) => (
            <ChartView key={i} spec={c} dark={dark} />
          ))}
          {report.citations.length > 0 && (
            <details className="text-[11px] text-muted">
              <summary className="flex cursor-pointer items-center gap-1">
                <BookOpen size={12} aria-hidden /> {t("report.references")}
              </summary>
              <ul className="mt-1 space-y-1 ps-4" dir="ltr">
                {report.citations.map((c) => (
                  <li key={c} className="list-disc">
                    {c}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}
      {level < 3 && report.tables.length > 0 && (
        <button
          type="button"
          className="text-xs text-[var(--color-accent-text)] underline"
          onClick={() => setLevel(3)}
        >
          {t("report.showDetails", { n: report.tables.length })}
        </button>
      )}
    </article>
  );
}
