import {
  AlertCircle,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Code2,
  Crosshair,
  Database,
  FileText,
  History,
  ListChecks,
  Play,
  Sparkles,
  SquareChartGantt,
  Wrench,
} from "lucide-react";
import type { TFunction } from "i18next";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { NodeResult, Preview, ValidationIssue } from "../api/types";
import { DOCK_TABS, MIN_HEIGHT, maxHeight, useDock, type DockTab, type LayoutPreset } from "../store/dock";
import { useWorkflow, type FlowNode } from "../store/workflow";
import { HistoryPanel } from "./HistoryPanel";
import { MathText } from "./MathText";
import { CONFIG_CODES, nodeName } from "./nodeMeta";
import { CodeTab } from "./CodeTab";
import { EditableTable } from "./EditableTable";
import { ReportTab } from "./ReportTab";
import { PreviewView } from "./ResultView";

type TablePreview = Extract<Preview, { kind: "table" }>;
const ICONS: Record<DockTab, typeof Sparkles> = {
  assistant: Sparkles,
  results: SquareChartGantt,
  data: Database,
  issues: ListChecks,
  report: FileText,
  code: Code2,
  history: History,
};

/** The name a node shows on the canvas (its own label, else its type's name). */
export function nodeLabel(
  t: TFunction,
  node: FlowNode | undefined,
  manifests: Record<string, unknown>,
): string {
  if (!node) return "?";
  const m = (manifests as Record<string, Parameters<typeof nodeName>[1]>)[node.data.type];
  return (node.data.label as string | undefined) || nodeName(t, m, node.data.type);
}

/** Go to node: select it and centre it on the canvas. */
function GoTo({ id }: { id: string }) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      className="btn !px-1.5 !py-0.5 text-xs"
      onClick={() => useDock.getState().centreOn(id)}
      data-testid={`goto-${id}`}
    >
      <Crosshair size={12} aria-hidden /> {t("dock.goTo")}
    </button>
  );
}

// ----------------------------------------------------------------------------- Issues
export interface Issue {
  node: string;
  kind: "validation" | "error" | "warning" | "stale";
  severity: "error" | "warning" | "info";
  message: string;
  detail?: string;
  param?: string;
  /** an empty required setting: a choice still to make, shown calmly and not counted as a problem */
  todo?: boolean;
}

/** Validation problems from the engine, run errors and warnings, and nodes edited since their last run. */
export function collectIssues(
  nodes: FlowNode[],
  results: Record<string, NodeResult>,
  ranParams: Record<string, string>,
  validation: Record<string, ValidationIssue[]>,
): Issue[] {
  const out: Issue[] = [];
  for (const n of nodes) {
    const checks = validation[n.id] ?? [];
    for (const v of checks)
      out.push({
        node: n.id,
        kind: "validation",
        severity: v.severity,
        message: v.message,
        param: v.param,
        ...(v.code === "required" && { todo: true }),
      });
    const r = results[n.id];
    // a run stopped by a setting already listed above is not shown twice, nor a run that stopped only
    // because a required setting is still empty (the choice to make is listed instead)
    const listed = new Set(checks.map((v) => v.message));
    const settingUp = checks.some((v) => v.code === "required") && CONFIG_CODES.has(r?.error?.code ?? "");
    if (r?.status === "error" && r.error && !listed.has(r.error.message) && !settingUp)
      out.push({
        node: n.id,
        kind: "error",
        severity: "error",
        message: r.error.message,
        detail: r.error.fix,
      });
    for (const w of r?.warnings ?? [])
      out.push({ node: n.id, kind: "warning", severity: "warning", message: w });
    const ran = ranParams[n.id];
    if (ran !== undefined && ran !== JSON.stringify(n.data.params))
      out.push({ node: n.id, kind: "stale", severity: "info", message: "" });
  }
  const rank = (i: Issue) => (i.todo ? 2 : { error: 0, warning: 1, info: 3 }[i.severity]);
  return out.sort((a, b) => rank(a) - rank(b));
}

/** Real problems (red badge) apart from choices still to make (calm badge). */
export function countProblems(issues: Issue[]): { problems: number; todo: number } {
  const todo = issues.filter((i) => i.todo).length;
  return { problems: issues.filter((i) => !i.todo && i.severity !== "info").length, todo };
}

/** Validation of every node, refreshed shortly after each change (same engine as the inspector). */
function useValidation(): Record<string, ValidationIssue[]> {
  const sig = useWorkflow((s) =>
    JSON.stringify([
      s.nodes.map((n) => [n.id, n.data.type, n.data.params, n.data.version]),
      s.edges.map((e) => [e.source, e.sourceHandle, e.target, e.targetHandle]),
      Object.keys(s.results).length,
    ]),
  );
  const [issues, setIssues] = useState<Record<string, ValidationIssue[]>>({});
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      const wf = useWorkflow.getState().toWorkflow();
      if (!wf.nodes.length) return setIssues({});
      api
        .workflowIssues(wf)
        .then((r) => live && setIssues(r.issues))
        .catch(() => live && setIssues({}));
    }, 500);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [sig]);
  return issues;
}

export function useIssues(): Issue[] {
  const validation = useValidation();
  const nodes = useWorkflow((s) => s.nodes);
  const results = useWorkflow((s) => s.results);
  const ranParams = useWorkflow((s) => s.ranParams);
  return useMemo(
    () => collectIssues(nodes, results, ranParams, validation),
    [nodes, results, ranParams, validation],
  );
}

/** A calm empty state instead of a bare line of text. */
function Empty({ icon: Icon, text }: { icon: typeof Sparkles; text: string }) {
  return (
    <div className="flex h-full min-h-28 flex-col items-center justify-center gap-2 p-6 text-center text-sm text-muted">
      <Icon size={22} aria-hidden className="opacity-50" />
      <p>{text}</p>
    </div>
  );
}

function IssuesTab({ issues }: { issues: Issue[] }) {
  const { t } = useTranslation();
  const s = useWorkflow();
  if (!issues.length) return <Empty icon={ListChecks} text={t("dock.noIssues")} />;
  const fix = (i: Issue) => {
    useDock.getState().centreOn(i.node);
    if (i.kind === "stale") return void s.runNode(i.node);
    // open the node's settings and put the cursor on the parameter at fault
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const field = document.querySelector<HTMLElement>(
          `[data-param="${CSS.escape(i.param ?? "")}"] input, [data-param="${CSS.escape(i.param ?? "")}"] select`,
        );
        field?.focus();
      }),
    );
  };
  return (
    <ul className="divide-y divide-[var(--border)] text-sm" data-testid="issues-list">
      {issues.map((i, k) => {
        const node = s.nodes.find((n) => n.id === i.node);
        const Icon = i.todo
          ? Wrench
          : i.severity === "error"
            ? AlertCircle
            : i.severity === "warning"
              ? AlertTriangle
              : Play;
        return (
          <li
            key={`${i.node}-${i.kind}-${k}`}
            className="flex items-start gap-2 px-3 py-2"
            data-kind={i.kind}
          >
            <Icon
              size={15}
              className={`mt-0.5 shrink-0 ${
                i.todo
                  ? "text-[var(--color-accent-text)]"
                  : i.severity === "error"
                    ? "text-[var(--color-err-text)]"
                    : i.severity === "warning"
                      ? "text-[var(--color-warn-text)]"
                      : "text-muted"
              }`}
              aria-label={i.todo ? t("dock.severity.todo") : t(`dock.severity.${i.severity}`)}
            />
            <div className="min-w-0 flex-1">
              <p className="font-medium">{nodeLabel(t, node, s.manifests)}</p>
              <p className="text-xs" dir="auto">
                {i.kind === "stale" ? t("dock.stale") : i.message}
              </p>
              {i.detail && <p className="text-xs text-muted">{i.detail}</p>}
            </div>
            <GoTo id={i.node} />
            {(i.kind === "stale" || (i.kind === "validation" && i.param)) && (
              <button
                type="button"
                className="btn !px-1.5 !py-0.5 text-xs"
                onClick={() => fix(i)}
                disabled={s.running}
              >
                {i.kind === "stale" ? <Play size={12} aria-hidden /> : <Wrench size={12} aria-hidden />}
                {i.kind === "stale" ? t("dock.runAgain") : t("dock.fix")}
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}

// ----------------------------------------------------------------------------- Results and data
/**
 * The node the Results and Data tabs show: the selected one if it has what the tab shows, else the last node
 * that has it (for Data: data sources and preparation steps first, so the viewer shows the data itself).
 */
function useFocusNode(
  want: (r: NodeResult) => boolean,
  prefer?: (category: string) => boolean,
): FlowNode | undefined {
  const nodes = useWorkflow((s) => s.nodes);
  const results = useWorkflow((s) => s.results);
  const manifests = useWorkflow((s) => s.manifests);
  const selectedId = useWorkflow((s) => s.selectedId);
  const has = (n: FlowNode) => !!results[n.id] && want(results[n.id]);
  const selected = nodes.find((n) => n.id === selectedId);
  if (selected && has(selected)) return selected;
  const last = [...nodes].reverse();
  return (
    (prefer && last.find((n) => has(n) && prefer(manifests[n.data.type]?.category ?? ""))) || last.find(has)
  );
}

const hasReport = (r: NodeResult) => Object.values(r.outputs ?? {}).some((p) => p.kind === "report");
const tableOf = (r: NodeResult | undefined): TablePreview | undefined =>
  Object.values(r?.outputs ?? {}).find((p): p is TablePreview => p.kind === "table");

function ResultsTab({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const s = useWorkflow();
  const node = useFocusNode((r) => r.status !== "error" && (hasReport(r) || !!r.info.interpretation));
  if (!node) return <Empty icon={SquareChartGantt} text={t("dock.noResults")} />;
  const r = s.results[node.id];
  return (
    <div className="space-y-2 p-3" data-testid="dock-results">
      <div className="flex items-center gap-2">
        <h3 className="flex-1 text-sm font-semibold">{nodeLabel(t, node, s.manifests)}</h3>
        <GoTo id={node.id} />
      </div>
      {r.info.interpretation && (
        <p className="whitespace-pre-line text-sm leading-relaxed">
          <MathText text={r.info.interpretation} />
        </p>
      )}
      {Object.entries(r.outputs ?? {})
        .filter(([, p]) => p.kind === "report" || p.kind === "chart")
        .map(([id, p]) => (
          <PreviewView key={id} preview={p} dark={dark} nodeId={node.id} />
        ))}
    </div>
  );
}

function DataTab() {
  const { t } = useTranslation();
  const s = useWorkflow();
  const node = useFocusNode(
    (r) => !!tableOf(r),
    (category) => category === "io" || category === "prep",
  );
  const table = tableOf(node ? s.results[node.id] : undefined);
  if (!node || !table) return <Empty icon={Database} text={t("dock.noData")} />;
  return (
    <div className="space-y-1 p-3" data-testid="dock-data">
      <div className="flex items-center gap-2">
        <h3 className="flex-1 text-sm font-semibold">{nodeLabel(t, node, s.manifests)}</h3>
        <GoTo id={node.id} />
      </div>
      <p className="text-xs text-muted" data-testid="data-preview-count">
        {t("dock.preview", { shown: table.rows.length, total: table.n_rows })}
      </p>
      <EditableTable preview={table} nodeId={node.id} />
    </div>
  );
}

// ----------------------------------------------------------------------------- dock frame
function ResizeHandle() {
  const { t } = useTranslation();
  const height = useDock((d) => d.height);
  const setHeight = useDock((d) => d.setHeight);
  const start = useRef<{ y: number; h: number } | null>(null);
  return (
    <div
      role="separator"
      aria-orientation="horizontal"
      aria-label={t("dock.resize")}
      aria-valuemin={MIN_HEIGHT}
      aria-valuemax={maxHeight()}
      aria-valuenow={height}
      tabIndex={0}
      className="group flex h-2 shrink-0 cursor-row-resize items-center justify-center bg-transparent focus:outline-none"
      onPointerDown={(e) => {
        start.current = { y: e.clientY, h: height };
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={(e) => {
        if (start.current) setHeight(start.current.h + (start.current.y - e.clientY));
      }}
      onPointerUp={() => (start.current = null)}
      onKeyDown={(e) => {
        if (e.key === "ArrowUp") setHeight(height + 24);
        else if (e.key === "ArrowDown") setHeight(height - 24);
        else return;
        e.preventDefault();
      }}
      data-testid="dock-resize"
    >
      <span
        aria-hidden
        className="h-0.5 w-10 rounded-full bg-[var(--border)] transition-all group-hover:w-16 group-hover:bg-[var(--color-accent)] group-focus:bg-[var(--color-accent)]"
      />
    </div>
  );
}

export function Dock({
  dark,
  assistant,
  onExport,
}: {
  dark: boolean;
  assistant: ReactNode;
  onExport: () => void;
}) {
  const { t } = useTranslation();
  const d = useDock();
  const issues = useIssues();
  const { problems, todo } = countProblems(issues);
  const tabId = (tab: DockTab) => `dock-tab-${tab}`;
  return (
    <section
      className="surface relative flex shrink-0 flex-col border-t border-base shadow-[0_-10px_30px_-24px_rgba(0,0,0,0.5)]"
      style={d.open ? { height: d.height } : undefined}
      aria-label={t("dock.label")}
      data-testid="dock"
      data-open={d.open}
    >
      {d.open && <ResizeHandle />}
      <div className="flex items-center gap-2 border-b border-base bg-[var(--surface-2)] px-2 py-1.5">
        <div
          role="tablist"
          aria-label={t("dock.label")}
          className="flex min-w-0 flex-1 items-center gap-0.5 overflow-x-auto"
        >
          {DOCK_TABS.map((tab) => {
            const Icon = ICONS[tab];
            const active = d.open && d.tab === tab;
            return (
              <button
                key={tab}
                id={tabId(tab)}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls="dock-panel"
                tabIndex={active || (!d.open && d.tab === tab) ? 0 : -1}
                className={`group flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs whitespace-nowrap transition-colors ${
                  active
                    ? "bg-[var(--surface)] font-semibold text-[var(--color-accent-text)] shadow-[inset_0_0_0_1px_var(--color-accent)]"
                    : "text-[var(--text-muted)] hover:bg-[var(--surface-3)] hover:text-[var(--text)]"
                }`}
                onClick={() => (active ? d.setOpen(false) : d.show(tab))}
                onKeyDown={(e) => {
                  if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
                  e.preventDefault();
                  const i = DOCK_TABS.indexOf(tab);
                  const step = e.key === "ArrowRight" ? 1 : DOCK_TABS.length - 1;
                  const next = DOCK_TABS[(i + step) % DOCK_TABS.length];
                  d.show(next);
                  document.getElementById(tabId(next))?.focus();
                }}
                data-testid={tabId(tab)}
              >
                <Icon size={14} aria-hidden className={active ? "" : "opacity-70 group-hover:opacity-100"} />
                {t(`dock.tabs.${tab}`)}
                {tab === "issues" && problems > 0 && (
                  <span className="ms-0.5 min-w-4 rounded-full bg-[var(--color-err)] px-1 text-center text-[10px] leading-4 font-semibold text-white tabular-nums">
                    {problems}
                  </span>
                )}
                {tab === "issues" && problems === 0 && todo > 0 && (
                  <span
                    className="ms-0.5 min-w-4 rounded-full bg-[var(--color-accent-soft)] px-1 text-center text-[10px] leading-4 font-semibold text-[var(--color-accent-text)] tabular-nums"
                    title={t("dock.todoHint")}
                    data-testid="issues-todo"
                  >
                    {todo}
                  </span>
                )}
              </button>
            );
          })}
        </div>
        <select
          className="input !w-auto !py-0.5 text-xs"
          value={d.preset ?? ""}
          onChange={(e) => e.target.value && d.applyPreset(e.target.value as LayoutPreset)}
          aria-label={t("dock.layout")}
          title={t("dock.layout")}
          data-testid="layout-preset"
        >
          <option value="">{t("dock.layout")}</option>
          {(["beginner", "analyst", "expert"] as const).map((p) => (
            <option key={p} value={p}>
              {t(`dock.presets.${p}`)}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn !px-1.5 !py-0.5"
          onClick={d.toggle}
          aria-label={d.open ? t("dock.collapse") : t("dock.expand")}
          title={`${d.open ? t("dock.collapse") : t("dock.expand")} (Ctrl+J)`}
          aria-expanded={d.open}
          data-testid="dock-toggle"
        >
          {d.open ? <ChevronDown size={14} aria-hidden /> : <ChevronUp size={14} aria-hidden />}
        </button>
      </div>
      {d.open && (
        <div
          id="dock-panel"
          role="tabpanel"
          aria-labelledby={tabId(d.tab)}
          className="min-h-0 flex-1 overflow-auto"
        >
          {d.tab === "assistant" && assistant}
          {d.tab === "results" && <ResultsTab dark={dark} />}
          {d.tab === "data" && <DataTab />}
          {d.tab === "issues" && <IssuesTab issues={issues} />}
          {d.tab === "report" && <ReportTab onExport={onExport} />}
          {d.tab === "code" && <CodeTab dark={dark} />}
          {d.tab === "history" && <HistoryPanel docked />}
        </div>
      )}
    </section>
  );
}
