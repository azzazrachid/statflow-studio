import { MathText } from "./MathText";
import {
  AlertTriangle,
  ChevronDown,
  FolderOpen,
  Info,
  Maximize2,
  Minimize2,
  Plus,
  Trash2,
  Zap,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { ColumnInfo, NodeManifest, ParameterSpec } from "../api/types";
import { OKABE_ITO } from "../lib/palette";
import { chooseBrowserFile, pickFilePath } from "../lib/platform";
import { paramDefaults, SUGGESTED_NEXT, useWorkflow } from "../store/workflow";
import {
  checkedColumns,
  issueText,
  NodeCheckContext,
  uiLevel,
  useNodeCheck,
  useNodeCheckContext,
} from "./nodeCheck";
import { CONFIG_CODES, nodeIcon, nodeName, nodeSummary, shortLabel, suggestedNext } from "./nodeMeta";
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

/** Is the parameter visible given the node's other parameter values (manifest ``visible_if``)? */
export function isVisible(spec: ParameterSpec, params: Record<string, unknown>): boolean {
  if (!spec.visible_if) return true;
  return Object.entries(spec.visible_if).every(([k, want]) => {
    const v = params[k];
    return Array.isArray(want) ? want.map(String).includes(String(v)) : String(want) === String(v);
  });
}

/** Required settings still empty, among those visible, with manifest defaults under the saved values. */
export function missingRequired(manifest: NodeManifest, params: Record<string, unknown>): ParameterSpec[] {
  const effective = { ...paramDefaults(manifest), ...params };
  return manifest.parameters.filter(
    (p) =>
      isVisible(p, effective) &&
      p.required &&
      (effective[p.id] === undefined || effective[p.id] === "" || effective[p.id] === null),
  );
}

/** Columns offered for a parameter. Categorical parameters also accept numeric codes with few values. */
export function columnChoices(columns: ColumnInfo[], kind: ParameterSpec["column_kind"]): ColumnInfo[] {
  if (!kind || kind === "any") return columns;
  if (kind === "numeric") return columns.filter((c) => c.kind === "numeric");
  const cats = columns.filter((c) => c.kind === "categorical");
  const codes = columns.filter((c) => c.kind === "numeric" && c.levels && c.levels.length <= 12);
  return [...cats, ...codes];
}

function columnText(c: ColumnInfo): string {
  return c.label ? `${c.name} — ${c.label}` : c.name;
}

/** Who set this parameter: the user, the assistant or a typed command (with when); defaults show nothing. */
function ProvenanceMark({ nodeId, param }: { nodeId: string; param: string }) {
  const { t, i18n } = useTranslation();
  const mark = useWorkflow((s) => s.nodes.find((n) => n.id === nodeId)?.data.provenance?.[param]);
  if (!mark) return null;
  const when = new Date(mark.at).toLocaleString(i18n.language);
  const text = t(`provenance.${mark.by}`, { when });
  return (
    <span
      className={`ms-1.5 rounded px-1 text-[9px] font-semibold uppercase ${
        mark.by !== "user"
          ? "bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]"
          : "bg-[var(--surface-2)] text-muted"
      }`}
      title={text}
      data-testid={`provenance-${param}`}
    >
      <span aria-hidden>{t(`provenance.${mark.by}Short`)}</span>
      <span className="sr-only">{text}</span>
    </span>
  );
}

export function ParamField({
  nodeId,
  spec,
  value,
  params,
  compact = false,
}: {
  nodeId: string;
  spec: ParameterSpec;
  value: unknown;
  params: Record<string, unknown>;
  /** On the canvas node: smaller, no description, ids that do not clash with the inspector. */
  compact?: boolean;
}) {
  const { t } = useTranslation();
  const update = useWorkflow((s) => s.updateParams);
  const setHover = useWorkflow((s) => s.setHoverParam);
  // the code inspector highlights the lines this parameter controls while it is pointed at or focused
  const hover = {
    onMouseEnter: () => setHover(spec.id),
    onMouseLeave: () => setHover(null),
    onFocus: () => setHover(spec.id),
    onBlur: () => setHover(null),
    "data-param": spec.id,
  };
  const check = useNodeCheckContext();
  const ranColumns = useUpstreamColumns(nodeId, spec.from_input);
  const ranLevels = useUpstreamColumns(nodeId, spec.levels_from ? "table" : undefined);
  // columns propagated from the current workflow first (known before any run), else the last run's
  const allColumns = checkedColumns(check, spec.from_input) ?? ranColumns;
  const levelSource = (spec.levels_from ? checkedColumns(check, "table") : null) ?? ranLevels;
  const issue = check.issues.find((i) => i.param === spec.id);
  const set = (v: unknown) => update(nodeId, { [spec.id]: v });
  const id = `${compact ? "n" : "p"}-${nodeId}-${spec.id}`;
  const errorId = `${id}-error`;
  const invalid = issue ? { "aria-invalid": true, "aria-describedby": errorId } : {};
  const columns = columnChoices(allColumns, spec.column_kind);
  const optionLabel = (o: string | number) =>
    spec.option_labels?.[String(o)] ?? (o === "auto" ? t("inspector.auto") : o === "\t" ? "Tab" : String(o));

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
              const path = await pickFilePath("data", spec.file_types);
              if (path) return set(path);
              const accept = (spec.file_types ?? ["csv"]).map((e) => `.${e}`).join(",");
              const f = await chooseBrowserFile(accept);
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
        <select
          id={id}
          className="input"
          value={String(value ?? "")}
          onChange={(e) => set(e.target.value)}
          {...invalid}
        >
          {spec.options?.map((o) => (
            <option key={String(o)} value={String(o)}>
              {optionLabel(o)}
            </option>
          ))}
        </select>
      );
      break;
    case "column": {
      const current = String(value ?? "");
      const known = columns.some((c) => c.name === current);
      control = (
        <select id={id} className="input" value={current} onChange={(e) => set(e.target.value)} {...invalid}>
          <option value="">
            {spec.placeholder ?? (spec.required ? t("inspector.choose") : t("inspector.none"))}
          </option>
          {current && !known && <option value={current}>{current}</option>}
          {columns.map((c) => (
            <option key={c.name} value={c.name}>
              {columnText(c)}
            </option>
          ))}
        </select>
      );
      break;
    }
    case "level": {
      const source = spec.levels_from ? String(params[spec.levels_from] ?? "") : "";
      const levels = levelSource.find((c) => c.name === source)?.levels ?? [];
      control = (
        <select
          id={id}
          className="input"
          value={String(value ?? "")}
          onChange={(e) => set(e.target.value)}
          disabled={!source}
        >
          <option value="">{t("inspector.auto")}</option>
          {levels.map((lv) => (
            <option key={lv} value={lv}>
              {lv}
            </option>
          ))}
        </select>
      );
      break;
    }
    case "columns": {
      const selected = new Set(Array.isArray(value) ? (value as string[]) : []);
      control = (
        <div
          className="flex flex-wrap gap-1"
          role="group"
          aria-labelledby={`${id}-label`}
          {...(issue ? { "aria-describedby": errorId } : {})}
        >
          {columns.length === 0 && <span className="text-xs text-muted">{t("inspector.noColumns")}</span>}
          {columns.map((c) => {
            const on = selected.has(c.name);
            return (
              <button
                key={c.name}
                type="button"
                aria-pressed={on}
                title={c.label}
                onClick={() => {
                  const next = new Set(selected);
                  if (on) next.delete(c.name);
                  else next.add(c.name);
                  set(columns.map((o) => o.name).filter((n) => next.has(n)));
                }}
                className={`min-h-6 rounded-full border px-2 py-0.5 text-xs ${
                  on
                    ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]"
                    : "border-base"
                }`}
              >
                {c.name}
              </button>
            );
          })}
        </div>
      );
      break;
    }
    case "color": {
      const current = String(value ?? spec.default ?? "#000000").toLowerCase();
      control = (
        <div className="flex flex-wrap items-center gap-1.5">
          <input
            id={id}
            type="color"
            className="h-7 w-10 cursor-pointer rounded border border-base bg-transparent p-0.5"
            value={/^#[0-9a-f]{6}$/.test(current) ? current : "#000000"}
            title={t("inspector.colorPick")}
            onChange={(e) => set(e.target.value)}
            {...invalid}
          />
          {OKABE_ITO.map((c) => (
            <button
              key={c}
              type="button"
              className={`h-5 w-5 rounded-full border ${
                current === c.toLowerCase()
                  ? "ring-2 ring-[var(--color-accent)] ring-offset-1"
                  : "border-base"
              }`}
              style={{ background: c }}
              aria-label={t("inspector.colorSwatch", { color: c })}
              aria-pressed={current === c.toLowerCase()}
              onClick={() => set(c.toLowerCase())}
            />
          ))}
        </div>
      );
      break;
    }
    case "boolean":
      control = (
        <input
          id={id}
          type="checkbox"
          className="h-4 w-4"
          checked={!!value}
          onChange={(e) => set(e.target.checked)}
        />
      );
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
          step={spec.step ?? (spec.type === "integer" ? 1 : "any")}
          {...invalid}
          onChange={(e) => set(e.target.value === "" ? spec.default : Number(e.target.value))}
        />
      );
      break;
    default:
      control = spec.multiline ? (
        <textarea
          id={id}
          className="input min-h-[4.5rem] font-mono text-xs"
          dir="auto"
          spellCheck={false}
          placeholder={spec.placeholder}
          value={String(value ?? "")}
          onChange={(e) => set(e.target.value)}
          {...invalid}
        />
      ) : (
        <input
          id={id}
          className="input"
          dir="auto"
          placeholder={spec.placeholder}
          value={String(value ?? "")}
          onChange={(e) => set(e.target.value)}
          {...invalid}
        />
      );
  }
  // an empty required setting is a choice still to make, not a mistake: say so calmly
  const toChoose = issue?.code === "required";
  const message = issue && (
    <p
      id={errorId}
      className={`text-[11px] font-medium leading-snug ${
        toChoose ? "text-[var(--color-accent-text)]" : "text-[var(--color-err-text)]"
      }`}
    >
      {toChoose ? t("inspector.chooseToContinue") : issueText(t, issue, spec)}
    </p>
  );
  const description = !compact && spec.description && (
    <p className="text-[11px] leading-snug text-muted">{spec.description}</p>
  );
  const mark = !compact && <ProvenanceMark nodeId={nodeId} param={spec.id} />;
  if (spec.type === "boolean") {
    return (
      <div className={compact ? "space-y-0.5" : "space-y-1"} {...hover}>
        <label
          htmlFor={id}
          className={`flex items-center gap-2 font-medium ${compact ? "text-[11px]" : "text-xs"}`}
        >
          {control}
          {spec.label}
          {mark}
        </label>
        {message}
        {description}
      </div>
    );
  }
  return (
    <div className={compact ? "space-y-0.5" : "space-y-1"} {...hover}>
      <label
        htmlFor={id}
        id={`${id}-label`}
        className={`block font-medium ${compact ? "text-[11px] text-muted" : "text-xs"}`}
      >
        {spec.label}
        {spec.required && (
          <span className="text-[var(--color-accent-text)]" title={t("inspector.requiredHint")}>
            {" "}
            *
          </span>
        )}
        {mark}
      </label>
      {control}
      {message}
      {description}
    </div>
  );
}

function Suggestions({ nodeId, manifest }: { nodeId: string; manifest: NodeManifest }) {
  const { t } = useTranslation();
  const manifests = useWorkflow((s) => s.manifests);
  const addNode = useWorkflow((s) => s.addNode);
  const list = suggestedNext(manifest, manifests, SUGGESTED_NEXT);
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
  const { check, error: checkError } = useNodeCheck(node && manifest ? node.id : null);
  const setSelectedCheck = useWorkflow((s) => s.setSelectedCheck);
  useEffect(() => setSelectedCheck(check), [check, setSelectedCheck]);
  const [wide, setWide] = useState(() => localStorage.getItem("statflow.inspectorWide") === "1");
  const toggleWide = () => {
    localStorage.setItem("statflow.inspectorWide", wide ? "0" : "1");
    setWide(!wide);
  };
  const width = wide ? "w-[44rem]" : "w-[26rem]";

  if (!node || !manifest) {
    return (
      <aside
        className={`surface flex ${width} shrink-0 items-center justify-center border-s border-base p-6`}
      >
        <p className="text-center text-sm text-muted">{t("inspector.nothing")}</p>
      </aside>
    );
  }
  const Icon = nodeIcon(manifest);
  // visibility follows the values the node runs with: saved values over manifest defaults (as the engine does)
  const effective = { ...paramDefaults(manifest), ...node.data.params };
  const visible = manifest.parameters.filter((p) => isVisible(p, effective));
  const main = visible.filter((p) => ["essential", "standard"].includes(uiLevel(p.level)));
  const advanced = visible.filter((p) => uiLevel(p.level) === "advanced");
  const expert = visible.filter((p) => uiLevel(p.level) === "expert");
  const hasReport = Object.values(result?.outputs ?? {}).some((p) => p.kind === "report");
  const missing = missingRequired(manifest, node.data.params);
  const needsSetup =
    missing.length > 0 &&
    (!result || result.status !== "error" || CONFIG_CODES.has(result.error?.code ?? ""));

  return (
    <NodeCheckContext.Provider value={check}>
      <aside
        className={`surface flex ${width} shrink-0 flex-col overflow-y-auto border-s border-base transition-[width]`}
        aria-label={t("inspector.title")}
      >
        <header className="flex items-start gap-2 border-b border-base p-4">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]">
            <Icon size={18} aria-hidden />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="font-semibold">{nodeName(t, manifest)}</h2>
            <p className="text-xs text-muted">{nodeSummary(t, manifest)}</p>
          </div>
          <button
            type="button"
            className="btn !px-2"
            onClick={toggleWide}
            title={wide ? t("inspector.narrow") : t("inspector.widen")}
            aria-label={wide ? t("inspector.narrow") : t("inspector.widen")}
            aria-pressed={wide}
          >
            {wide ? <Minimize2 size={14} aria-hidden /> : <Maximize2 size={14} aria-hidden />}
          </button>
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
              {needsSetup && (
                <div
                  className="rounded-xl border border-[var(--color-accent)] bg-[var(--color-accent-soft)] p-3 text-xs"
                  role="status"
                  data-testid="setup-card"
                >
                  <p className="flex items-center gap-1.5 font-semibold text-[var(--color-accent-text)]">
                    <Sparkles size={13} aria-hidden /> {t("setup.title")}
                  </p>
                  <p className="mt-1 leading-relaxed">
                    {t("setup.body", {
                      count: missing.length,
                      fields: missing.map((p) => shortLabel(p.label)).join(", "),
                    })}
                  </p>
                </div>
              )}
              {checkError && (
                <p className="text-[11px] text-muted" role="status">
                  {t("inspector.checkFailed", { message: checkError })}
                </p>
              )}
              {main.map((p) => (
                <ParamField
                  key={p.id}
                  nodeId={node.id}
                  spec={p}
                  value={node.data.params[p.id]}
                  params={effective}
                />
              ))}
              {(
                [
                  ["advanced", advanced, t("inspector.advanced")],
                  ["expert", expert, t("inspector.expertOptions")],
                ] as const
              ).map(
                ([key, specs, title]) =>
                  specs.length > 0 && (
                    <details
                      key={key}
                      className="group"
                      open={specs.some((p) => check.issues.some((i) => i.param === p.id)) || undefined}
                    >
                      <summary className="flex cursor-pointer items-center gap-1 text-xs font-medium text-muted">
                        <ChevronDown size={13} className="transition group-open:rotate-180" aria-hidden />
                        {title}
                      </summary>
                      <div className="mt-3 space-y-3">
                        {specs.map((p) => (
                          <ParamField
                            key={p.id}
                            nodeId={node.id}
                            spec={p}
                            value={node.data.params[p.id]}
                            params={effective}
                          />
                        ))}
                      </div>
                    </details>
                  ),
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
            {needsSetup ? (
              <p className="text-xs text-muted" data-testid="setup-result">
                {t("setup.result")}
              </p>
            ) : (
              !result && <p className="text-xs text-muted">{t("inspector.noResult")}</p>
            )}
            {result?.error && !needsSetup && (
              <div
                role="alert"
                className="rounded-lg border border-[var(--color-err)] bg-[color-mix(in_srgb,var(--color-err)_8%,transparent)] p-3 text-xs"
              >
                <p className="flex items-center gap-1 font-semibold text-[var(--color-err-text)]">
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
            {result?.info?.interpretation && !hasReport && (
              <div className="rounded-lg border-s-4 border-[var(--color-accent)] bg-[var(--color-accent-soft)] p-3">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
                  {t("inspector.inWords")}
                </p>
                <p className="whitespace-pre-line text-sm leading-relaxed" data-testid="interpretation">
                  <MathText text={result.info.interpretation} />
                </p>
              </div>
            )}
            {result && result.warnings.length > 0 && (
              <ul className="space-y-1 text-xs text-[var(--color-warn-text)]">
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
                .map((o) => {
                  const preview = result.outputs![o.id];
                  const view = <PreviewView preview={preview} dark={dark} nodeId={node.id} />;
                  if (hasReport && preview.kind !== "report") {
                    // Data passed on to the next node: available, but folded so the report stays the focus.
                    return (
                      <details key={o.id} className="text-xs">
                        <summary className="cursor-pointer font-medium text-muted">
                          {t("inspector.outputData", { name: o.label ?? o.id })}
                        </summary>
                        <div className="mt-2">{view}</div>
                      </details>
                    );
                  }
                  return (
                    <div key={o.id}>
                      {manifest.outputs.length > 1 && !hasReport && (
                        <p className="mb-1 text-xs font-medium">{o.label ?? o.id}</p>
                      )}
                      {view}
                    </div>
                  );
                })}
          </section>

          <Suggestions nodeId={node.id} manifest={manifest} />
        </div>
      </aside>
    </NodeCheckContext.Provider>
  );
}
