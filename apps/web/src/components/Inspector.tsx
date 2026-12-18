import { AlertTriangle, ChevronDown, FolderOpen, Info, Plus, Trash2, Zap } from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { ColumnInfo, NodeManifest, ParameterSpec } from "../api/types";
import { chooseBrowserFile, pickFilePath } from "../lib/platform";
import { SUGGESTED_NEXT, useWorkflow } from "../store/workflow";
import { nodeIcon, nodeName, nodeSummary } from "./nodeMeta";
import { PreviewView } from "./ResultView";

function useUpstreamColumns(nodeId: string, port: string | undefined): ColumnInfo[] {
  return useWorkflow((s) => {
    if (!port) return EMPTY;
    const edge = s.edges.find((e) => e.target === nodeId && e.targetHandle === port);
    if (!edge) return EMPTY;
    const p = s.results[edge.source]?.outputs?.[edge.sourceHandle ?? ""];
    return p && p.kind === "table" ? p.columns : EMPTY;
  });
}
const EMPTY: ColumnInfo[] = [];

function fileLabel(v: string): string {
  if (!v) return "";
  if (v.startsWith("sample://")) return v.slice(9);
  return v.split(/[\\/]/).pop() ?? v;
}

function ParamField({ nodeId, spec, value }: { nodeId: string; spec: ParameterSpec; value: unknown }) {
  const { t } = useTranslation();
  const update = useWorkflow((s) => s.updateParams);
  const columns = useUpstreamColumns(nodeId, spec.from_input);
  const set = (v: unknown) => update(nodeId, { [spec.id]: v });
  const id = `p-${nodeId}-${spec.id}`;
  const kindOk = (c: ColumnInfo) =>
    !spec.column_kind || spec.column_kind === "any" || c.kind === spec.column_kind;

  let control: React.ReactNode;
  switch (spec.type) {
    case "file":
      control = (
        <div className="flex items-center gap-2">
          <span className="input flex items-center truncate" title={String(value ?? "")}>
            {fileLabel(String(value ?? "")) || "—"}
          </span>
          <button
            type="button"
            className="btn shrink-0"
            onClick={async () => {
              const path = await pickFilePath("data");
              if (path) return set(path);
              const f = await chooseBrowserFile(".csv,.txt,.tsv");
              if (f) set((await api.upload(f)).path);
            }}
          >
            <FolderOpen size={14} aria-hidden /> {t("inspector.chooseFile")}
          </button>
        </div>
      );
      break;
    case "enum":
      control = (
        <select id={id} className="input" value={String(value ?? "")} onChange={(e) => set(e.target.value)}>
          {spec.options?.map((o) => (
            <option key={String(o)} value={String(o)}>
              {o === "auto" ? t("inspector.auto") : o === "\t" ? "Tab" : String(o)}
            </option>
          ))}
        </select>
      );
      break;
    case "column":
      control = (
        <select id={id} className="input" value={String(value ?? "")} onChange={(e) => set(e.target.value)}>
          <option value="">{t("inspector.auto")}</option>
          {columns.filter(kindOk).map((c) => (
            <option key={c.name} value={c.name}>
              {c.name}
            </option>
          ))}
        </select>
      );
      break;
    case "columns": {
      const selected = new Set(Array.isArray(value) ? (value as string[]) : []);
      const options = columns.filter(kindOk);
      control = (
        <div className="space-y-1">
          <p className="text-xs text-muted">{selected.size === 0 ? t("inspector.allNumeric") : null}</p>
          <div className="flex flex-wrap gap-1">
            {options.map((c) => {
              const on = selected.has(c.name);
              return (
                <button
                  key={c.name}
                  type="button"
                  aria-pressed={on}
                  onClick={() => {
                    const next = new Set(selected);
                    if (on) next.delete(c.name);
                    else next.add(c.name);
                    set(options.map((o) => o.name).filter((n) => next.has(n)));
                  }}
                  className={`rounded-full border px-2 py-0.5 text-xs ${
                    on
                      ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] text-[var(--color-accent)]"
                      : "border-base"
                  }`}
                >
                  {c.name}
                </button>
              );
            })}
          </div>
        </div>
      );
      break;
    }
    case "boolean":
      control = <input id={id} type="checkbox" checked={!!value} onChange={(e) => set(e.target.checked)} />;
      break;
    case "integer":
    case "number":
      control = (
        <input
          id={id}
          className="input"
          type="number"
          value={value === null || value === undefined ? "" : String(value)}
          min={spec.minimum}
          max={spec.maximum}
          step={spec.type === "integer" ? 1 : "any"}
          onChange={(e) => set(e.target.value === "" ? spec.default : Number(e.target.value))}
        />
      );
      break;
    default:
      control = (
        <input id={id} className="input" value={String(value ?? "")} onChange={(e) => set(e.target.value)} />
      );
  }
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-xs font-medium">
        {spec.label}
      </label>
      {control}
      {spec.description && <p className="text-[11px] leading-snug text-muted">{spec.description}</p>}
    </div>
  );
}

function Suggestions({ nodeId, manifest }: { nodeId: string; manifest: NodeManifest }) {
  const { t } = useTranslation();
  const manifests = useWorkflow((s) => s.manifests);
  const addNode = useWorkflow((s) => s.addNode);
  const outTypes = new Set(manifest.outputs.map((o) => o.type));
  const ruled = (SUGGESTED_NEXT[manifest.id] ?? []).filter((id) => manifests[id]);
  const compatible = Object.values(manifests)
    .filter((m) => m.inputs[0] && outTypes.has(m.inputs[0].type) && !ruled.includes(m.id))
    .map((m) => m.id);
  const list = [...ruled, ...compatible].slice(0, 3);
  if (!list.length) return null;
  return (
    <section>
      <h3 className="mb-1.5 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-muted">
        <Zap size={12} aria-hidden /> {t("inspector.suggested")}
      </h3>
      <div className="flex flex-wrap gap-1.5">
        {list.map((id) => {
          const Icon = nodeIcon(manifests[id]);
          return (
            <button
              key={id}
              type="button"
              className="btn"
              onClick={() => addNode(id, { connectFrom: nodeId })}
              title={nodeSummary(t, manifests[id])}
              data-testid={`suggest-${id}`}
            >
              <Plus size={13} aria-hidden />
              <Icon size={14} aria-hidden /> {nodeName(t, manifests[id])}
            </button>
          );
        })}
      </div>
    </section>
  );
}

export function Inspector({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const selectedId = useWorkflow((s) => s.selectedId);
  const node = useWorkflow((s) => s.nodes.find((n) => n.id === s.selectedId));
  const manifest = useWorkflow((s) => (node ? s.manifests[node.data.type] : undefined));
  const result = useWorkflow((s) => (selectedId ? s.results[selectedId] : undefined));
  const removeNode = useWorkflow((s) => s.removeNode);

  if (!node || !manifest) {
    return (
      <aside className="surface flex w-[26rem] shrink-0 items-center justify-center border-s border-base p-6">
        <p className="text-center text-sm text-muted">{t("inspector.nothing")}</p>
      </aside>
    );
  }
  const Icon = nodeIcon(manifest);
  const beginner = manifest.parameters.filter((p) => p.level !== "expert");
  const expert = manifest.parameters.filter((p) => p.level === "expert");

  return (
    <aside
      className="surface flex w-[26rem] shrink-0 flex-col overflow-y-auto border-s border-base"
      aria-label={t("inspector.title")}
    >
      <header className="flex items-start gap-2 border-b border-base p-4">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--color-accent-soft)] text-[var(--color-accent)]">
          <Icon size={18} aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="font-semibold">{nodeName(t, manifest)}</h2>
          <p className="text-xs text-muted">{nodeSummary(t, manifest)}</p>
        </div>
        <button
          type="button"
          className="btn !px-2"
          onClick={() => removeNode(node.id)}
          title={t("inspector.remove")}
          aria-label={t("inspector.remove")}
        >
          <Trash2 size={14} aria-hidden />
        </button>
      </header>

      <div className="space-y-5 p-4">
        {manifest.help.plain && (
          <details className="rounded-lg bg-[var(--surface-2)] p-3 text-xs">
            <summary className="flex cursor-pointer items-center gap-1 font-medium">
              <Info size={13} aria-hidden /> {t("inspector.help")}
            </summary>
            <p className="mt-2 leading-relaxed">{manifest.help.plain}</p>
            {manifest.help.when_to_use && (
              <p className="mt-2 leading-relaxed">✓ {manifest.help.when_to_use}</p>
            )}
            {manifest.help.when_not_to_use && (
              <p className="mt-1 leading-relaxed">✗ {manifest.help.when_not_to_use}</p>
            )}
          </details>
        )}

        {manifest.parameters.length > 0 && (
          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">
              {t("inspector.settings")}
            </h3>
            {beginner.map((p) => (
              <ParamField key={p.id} nodeId={node.id} spec={p} value={node.data.params[p.id]} />
            ))}
            {expert.length > 0 && (
              <details className="group">
                <summary className="flex cursor-pointer items-center gap-1 text-xs font-medium text-muted">
                  <ChevronDown size={13} className="transition group-open:rotate-180" aria-hidden />
                  {t("inspector.advanced")}
                </summary>
                <div className="mt-3 space-y-3">
                  {expert.map((p) => (
                    <ParamField key={p.id} nodeId={node.id} spec={p} value={node.data.params[p.id]} />
                  ))}
                </div>
              </details>
            )}
          </section>
        )}

        <section className="space-y-3" aria-live="polite">
          <h3 className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-muted">
            <span>{t("inspector.results")}</span>
            {result && result.status !== "error" && result.status !== "skipped" && (
              <span className="font-normal normal-case tracking-normal">
                {result.status === "cached"
                  ? t("inspector.cached")
                  : t("inspector.duration", { ms: Math.round(result.duration_ms) })}
              </span>
            )}
          </h3>
          {!result && <p className="text-xs text-muted">{t("inspector.noResult")}</p>}
          {result?.error && (
            <div
              role="alert"
              className="rounded-lg border border-[var(--color-err)] bg-[color-mix(in_srgb,var(--color-err)_8%,transparent)] p-3 text-xs"
            >
              <p className="flex items-center gap-1 font-semibold text-[var(--color-err)]">
                <AlertTriangle size={14} aria-hidden /> {result.error.message}
              </p>
              {result.error.why && (
                <p className="mt-1">
                  <b>{t("inspector.why")}:</b> {result.error.why}
                </p>
              )}
              {result.error.fix && (
                <p className="mt-1">
                  <b>{t("inspector.fix")}:</b> {result.error.fix}
                </p>
              )}
            </div>
          )}
          {result?.info?.interpretation && (
            <div className="rounded-lg border-s-4 border-[var(--color-accent)] bg-[var(--color-accent-soft)] p-3">
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
                {t("inspector.inWords")}
              </p>
              <p className="whitespace-pre-line text-sm leading-relaxed" dir="ltr">
                {result.info.interpretation}
              </p>
            </div>
          )}
          {result && result.warnings.length > 0 && (
            <ul className="space-y-1 text-xs text-[var(--color-warn)]">
              {result.warnings.map((w) => (
                <li key={w} className="flex gap-1">
                  <AlertTriangle size={13} className="mt-px shrink-0" aria-hidden /> {w}
                </li>
              ))}
            </ul>
          )}
          {result?.outputs &&
            manifest.outputs
              .filter((o) => result.outputs?.[o.id] && result.outputs[o.id].kind !== "text")
              .map((o) => (
                <div key={o.id}>
                  {manifest.outputs.length > 1 && (
                    <p className="mb-1 text-xs font-medium">{o.label ?? o.id}</p>
                  )}
                  <PreviewView preview={result.outputs![o.id]} dark={dark} />
                </div>
              ))}
        </section>

        <Suggestions nodeId={node.id} manifest={manifest} />
      </div>
    </aside>
  );
}
