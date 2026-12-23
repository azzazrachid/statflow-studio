import { Handle, Position, type NodeProps } from "@xyflow/react";
import { AlertTriangle, CircleHelp, Code2, Play } from "lucide-react";
import type { TFunction } from "i18next";
import { memo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { NodeCheck, NodeResult, NodeStatus, ParameterSpec, Preview } from "../api/types";
import { useDock } from "../store/dock";
import { paramDefaults, useWorkflow, type FlowNode as FlowNodeT, type NodeDensity } from "../store/workflow";
import { isVisible, ParamField } from "./Inspector";
import { NodeCheckContext, uiLevel } from "./nodeCheck";
import { nodeIcon, nodeName, nodeSummary, STATUS_STYLE, CONFIG_CODES, shortLabel } from "./nodeMeta";

/** Port colours by data type (Okabe–Ito, distinguishable with colour-vision deficiency; the type is also named). */
export const PORT_COLOURS: Record<string, string> = {
  table: "#0072B2",
  report_block: "#009E73",
  chart: "#E69F00",
  text: "#CC79A7",
};
const MAX_INLINE = 4;
const INLINE_TYPES = new Set(["column", "columns", "enum", "boolean", "integer", "number", "level"]);

/** "Variable: study_hours" — what an unselected node shows instead of its widgets. */
function settingText(spec: ParameterSpec, value: unknown, t: TFunction): string | null {
  if (value === undefined || value === null || value === "") return null;
  if (Array.isArray(value)) return value.length ? value.join(", ") : null;
  if (spec.type === "boolean") return value ? t("node.yes") : null;
  if (spec.type === "enum") return spec.option_labels?.[String(value)] ?? String(value);
  return String(value);
}
const NO_CHECK: NodeCheck = { issues: [], ports: {} };

/** What the node badge says (brief §5.2): not configured · ready · running · done (duration) · up to date ·
 * changed since the result (stale) · waiting · warnings · needs attention. */
export type Badge =
  "unconfigured" | "ready" | "running" | "done" | "cached" | "stale" | "pending" | "warning" | "error";

export function nodeBadge(
  result: NodeResult | undefined,
  running: boolean,
  missingRequired: boolean,
  edited = false,
): Badge {
  if (running && (!result || result.status !== "pending")) return "running";
  if (result && edited && result.status !== "pending") return "stale";
  if (!result) return missingRequired ? "unconfigured" : "ready";
  if (result.status === "pending") return "pending";
  if (result.status === "skipped") return missingRequired ? "unconfigured" : "ready";
  if (result.status === "error")
    return CONFIG_CODES.has(result.error?.code ?? "") || missingRequired ? "unconfigured" : "error";
  const light = result.info?.status;
  if (result.warnings.length || light === "amber" || light === "red") return "warning";
  return result.status === "cached" ? "cached" : "done";
}

const BADGE_STYLE: Record<Badge, string> = {
  unconfigured: "border border-dashed border-[var(--border)] text-muted",
  ready: "bg-[var(--surface-2)] text-muted",
  running: "bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]",
  done: "bg-[color-mix(in_srgb,var(--color-ok)_18%,transparent)] text-[var(--text)]",
  cached: "bg-[color-mix(in_srgb,var(--color-ok)_12%,transparent)] text-[var(--text)]",
  pending: "border border-[var(--color-accent)] text-[var(--color-accent-text)]",
  stale: "border border-dashed border-[var(--color-warn)] text-[var(--text)]",
  warning: "bg-[var(--color-warn)] text-black",
  error: "bg-[var(--color-err)] text-white",
};
const BADGE_TO_STATUS: Record<Badge, NodeStatus> = {
  unconfigured: "idle",
  ready: "idle",
  running: "running",
  done: "done",
  cached: "cached",
  pending: "pending",
  stale: "idle",
  warning: "done",
  error: "error",
};

function fmt(v: number): string {
  if (Number.isInteger(v)) return String(v);
  const a = Math.abs(v);
  return a !== 0 && (a < 0.001 || a >= 1e5) ? v.toExponential(2) : v.toPrecision(3).replace(/\.?0+$/, "");
}

/** The headline number of a result: the statistic people look for first, from the real output. */
export function keyNumber(p: Preview | undefined): string | null {
  if (!p || p.kind !== "report") return null; // a table's size is already the preview line
  const v = p.values;
  const num = (k: string) => (typeof v[k] === "number" ? (v[k] as number) : null);
  for (const [key, label] of [
    ["auc", "AUC"],
    ["p", "p"],
    ["r", "r"],
    ["rho", "ρ"],
    ["mean", "M"],
  ] as const) {
    const x = num(key);
    if (x === null) continue;
    if (key === "p") return x < 0.001 ? "p < .001" : `p = ${fmt(x).replace(/^0\./, ".")}`;
    return `${label} = ${fmt(x)}`;
  }
  return null;
}

function miniPreview(p: Preview | undefined, t: TFunction): string | null {
  if (!p) return null;
  if (p.kind === "table") return t("inspector.rows", { rows: p.n_rows, cols: p.n_cols });
  if (p.kind === "chart") return String((p.spec.description as string) ?? "");
  if (p.kind === "text") return p.text.split("\n")[0] ?? null;
  if (p.kind === "report") return p.answer;
  return null;
}

function nUsed(p: Preview | undefined): { used: number; excluded: number } | null {
  if (!p || p.kind !== "report") return null;
  const n = p.values.n;
  if (typeof n !== "number") return null;
  const ex = p.values.n_excluded ?? p.values.missing;
  return { used: n, excluded: typeof ex === "number" ? ex : 0 };
}

function FlowNodeImpl({ id, data, selected }: NodeProps<FlowNodeT>) {
  const { t } = useTranslation();
  const manifest = useWorkflow((s) => s.manifests[data.type]);
  const result = useWorkflow((s) => s.results[id]);
  const running = useWorkflow((s) => s.running);
  const highlighted = useDock((d) => d.highlight === id);
  const pulsing = useDock((d) => d.pulse.includes(id));
  const density = useWorkflow((s) => (s.ui.nodeDensity as NodeDensity | undefined) ?? "standard");
  const check = useWorkflow((s) => (selected && s.selectedId === id ? s.selectedCheck : null)) ?? NO_CHECK;
  const runNode = useWorkflow((s) => s.runNode);
  const select = useWorkflow((s) => s.select);
  const openCode = useWorkflow((s) => s.openCode);

  const params = manifest ? { ...paramDefaults(manifest), ...data.params } : data.params;
  const visible = (manifest?.parameters ?? []).filter((p) => isVisible(p, params));
  const missingSpecs = visible.filter(
    (p: ParameterSpec) =>
      p.required && (params[p.id] === undefined || params[p.id] === "" || params[p.id] === null),
  );
  const missingRequired = missingSpecs.length > 0;
  const ran = useWorkflow((s) => s.ranParams[id]);
  const renameNode = useWorkflow((s) => s.renameNode);
  const [renaming, setRenaming] = useState(false);
  const edited = ran !== undefined && ran !== JSON.stringify(data.params);
  const badge = nodeBadge(result, running, missingRequired, edited);
  const typeName = nodeName(t, manifest, data.type);
  const style = STATUS_STYLE[BADGE_TO_STATUS[badge]];
  const Icon = nodeIcon(manifest);
  const firstOutput = manifest?.outputs[0]?.id;
  const out = firstOutput ? result?.outputs?.[firstOutput] : undefined;
  const key = keyNumber(out);
  const preview = miniPreview(out, t);
  const counts = nUsed(out);
  const inputs = manifest?.inputs ?? [];
  const outputs = manifest?.outputs ?? [];
  // the settings that define the analysis; colours, titles and files stay in the inspector
  const essentials = visible
    .filter((p) => uiLevel(p.level) === "essential" && INLINE_TYPES.has(p.type))
    .slice(0, MAX_INLINE);
  const editing = selected && density !== "compact";
  const seed = typeof params.seed === "number" && visible.some((p) => p.id === "seed") ? params.seed : null;
  const width = density === "compact" ? "w-52" : density === "expanded" ? "w-80" : "w-64";
  const ms = result?.duration_ms;
  const badgeText =
    badge === "done" && ms !== undefined && ms > 0
      ? `${t("node.badge.done")} · ${ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`}`
      : t(`node.badge.${badge}`);
  const portTop = (i: number) => 26 + i * 20;

  return (
    <div
      dir="auto"
      className={`surface ${width} rounded-xl border-2 shadow-sm ${style.ring} ${
        selected || highlighted
          ? "ring-2 ring-[var(--color-accent)] ring-offset-2 ring-offset-[var(--surface-2)]"
          : ""
      } ${pulsing ? "motion-safe:animate-pulse" : ""}`}
      data-testid={`node-${id}`}
      data-highlight={highlighted || undefined}
      data-pulse={pulsing || undefined}
      data-badge={badge}
    >
      {inputs.map((p, i) => (
        <Handle
          key={p.id}
          type="target"
          id={p.id}
          position={Position.Left}
          style={{ top: portTop(i), background: PORT_COLOURS[p.type] ?? "#999", width: 10, height: 10 }}
          title={t("node.port", {
            label: p.label ?? p.id,
            type: t(`node.types.${p.type}`, { defaultValue: p.type }),
          })}
          data-port-type={p.type}
        />
      ))}

      <div className="flex items-center gap-2 px-3 pt-2.5">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]">
          <Icon size={16} aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          {renaming ? (
            <input
              className="nodrag input !h-6 !py-0 text-sm font-semibold"
              defaultValue={data.label ?? typeName}
              aria-label={t("node.rename")}
              autoFocus
              onBlur={(e) => {
                renameNode(id, e.target.value === typeName ? "" : e.target.value);
                setRenaming(false);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") (e.target as HTMLInputElement).blur();
                if (e.key === "Escape") setRenaming(false);
              }}
            />
          ) : (
            <div
              className="truncate font-semibold"
              onDoubleClick={(e) => {
                e.stopPropagation(); // double-clicking the name renames; elsewhere it opens the code
                setRenaming(true);
              }}
              title={t("node.renameHint")}
            >
              {data.label ?? typeName}
            </div>
          )}
          {data.label && !renaming && <div className="truncate text-[10px] text-muted">{typeName}</div>}
        </div>
        {data.unverified && (
          <span
            className="rounded border border-[var(--color-warn)] px-1 text-[10px] font-semibold text-[var(--color-warn-text)]"
            title={t("guide.unverifiedNode")}
            data-testid="unverified"
          >
            {t("guide.unverifiedShort")}
          </span>
        )}
      </div>
      <div className="flex items-center gap-1.5 px-3 pt-1">
        <span
          className={`rounded-full px-1.5 py-px text-[10px] font-semibold ${BADGE_STYLE[badge]}`}
          title={result?.status === "pending" ? result.error?.why : t(`node.badgeHint.${badge}`)}
          data-testid={`badge-${id}`}
        >
          {badge === "running" && (
            <span
              className="me-1 inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--color-accent)] align-middle"
              aria-hidden
            />
          )}
          {badgeText}
        </span>
        {!!result?.warnings.length && (
          <span
            className="flex items-center gap-0.5 text-[10px] font-semibold text-[var(--color-warn-text)]"
            title={result.warnings.join("\n")}
          >
            <AlertTriangle size={11} aria-hidden />
            {result.warnings.length}
            <span className="sr-only">{t("node.warnings", { count: result.warnings.length })}</span>
          </span>
        )}
        {key && density !== "compact" && (
          <span className="ms-auto font-mono text-[11px] font-semibold" data-testid={`key-${id}`}>
            {key}
          </span>
        )}
      </div>

      {density !== "compact" && (
        <>
          <div className="min-h-[1.5rem] px-3 pt-1 text-xs text-muted">
            {badge === "unconfigured" ? (
              // a new node asks for its choices; it has not failed (no red until something is wrong)
              <span
                className="flex items-start gap-1 font-medium text-[var(--color-accent-text)]"
                data-testid={`setup-${id}`}
              >
                <span className="line-clamp-2">
                  {missingSpecs.length
                    ? t("node.chooseHint", {
                        fields: missingSpecs.map((p) => shortLabel(p.label)).join(", "),
                      })
                    : result?.error?.message}
                </span>
              </span>
            ) : result?.status === "error" || result?.status === "pending" ? (
              <span
                className={`flex items-start gap-1 ${result.status === "error" ? "text-[var(--color-err-text)]" : ""}`}
              >
                {result.status === "error" && (
                  <AlertTriangle size={13} className="mt-px shrink-0" aria-hidden />
                )}
                <span className="line-clamp-2">{result.error?.message}</span>
              </span>
            ) : (
              <span className={density === "expanded" ? "line-clamp-4" : "line-clamp-2"}>
                {preview ?? nodeSummary(t, manifest)}
              </span>
            )}
          </div>
          {essentials.length > 0 && editing && (
            <NodeCheckContext.Provider value={check}>
              <div
                className="nodrag nowheel nopan mx-3 mt-2 space-y-1.5 border-t border-base pt-2"
                data-testid={`inline-${id}`}
              >
                {essentials.map((p) => (
                  <ParamField key={p.id} nodeId={id} spec={p} value={params[p.id]} params={params} compact />
                ))}
              </div>
            </NodeCheckContext.Provider>
          )}
          {essentials.length > 0 && !editing && (
            <dl className="mx-3 mt-1.5 space-y-0.5 text-[11px]" data-testid={`settings-${id}`}>
              {essentials.map((p) => {
                const text = settingText(p, params[p.id], t);
                return (
                  <div key={p.id} className="flex gap-1">
                    <dt className="shrink-0 text-muted">{p.label}:</dt>
                    <dd
                      className={`truncate ${text ? "font-medium" : "italic text-muted"}`}
                      title={text ?? ""}
                    >
                      {text ?? (p.required ? t("node.toChoose") : "—")}
                    </dd>
                  </div>
                );
              })}
            </dl>
          )}
        </>
      )}

      <div className="mt-2 flex items-center gap-2 border-t border-base px-3 py-1 text-[10px] text-muted">
        {counts && density !== "compact" ? (
          <span title={t("node.nHint")}>
            {t("node.nUsed", { n: counts.used })}
            {counts.excluded > 0 && ` · ${t("node.nExcluded", { n: counts.excluded })}`}
          </span>
        ) : null}
        {seed !== null && density !== "compact" && <span>{t("node.seed", { seed })}</span>}
        <span className="flex-1" />
        <button
          type="button"
          className="nodrag rounded p-0.5 hover:bg-[var(--surface-2)]"
          onClick={() => select(id)}
          title={manifest?.help.summary ?? t("inspector.help")}
          aria-label={t("node.help", { name: data.label ?? typeName })}
        >
          <CircleHelp size={13} aria-hidden />
        </button>
        <button
          type="button"
          className="nodrag rounded p-0.5 hover:bg-[var(--surface-2)]"
          onClick={() => openCode(id)}
          title={t("node.code")}
          aria-label={t("node.codeNamed", { name: data.label ?? typeName })}
          data-testid={`code-${id}`}
        >
          <Code2 size={13} aria-hidden />
        </button>
        <button
          type="button"
          className="nodrag rounded p-0.5 hover:bg-[var(--surface-2)]"
          onClick={() => void runNode(id)}
          title={t("node.run")}
          aria-label={t("node.runNamed", { name: data.label ?? typeName })}
          data-testid={`run-${id}`}
        >
          <Play size={13} aria-hidden />
        </button>
      </div>

      {outputs.map((p, i) => (
        <Handle
          key={p.id}
          type="source"
          id={p.id}
          position={Position.Right}
          style={{ top: portTop(i), background: PORT_COLOURS[p.type] ?? "#999", width: 10, height: 10 }}
          title={t("node.port", {
            label: p.label ?? p.id,
            type: t(`node.types.${p.type}`, { defaultValue: p.type }),
          })}
          data-port-type={p.type}
        />
      ))}
    </div>
  );
}

export const FlowNode = memo(FlowNodeImpl);
