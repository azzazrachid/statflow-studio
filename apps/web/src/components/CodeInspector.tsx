import { Check, Code2, Copy, Download, Save, X } from "lucide-react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { CodeView, EquivalenceClaim, ParamLines } from "../api/types";
import { downloadText, isTauri, pickSaveAs } from "../lib/platform";
import { useWorkflow } from "../store/workflow";
import { nodeName } from "./nodeMeta";

const CodeEditor = lazy(() => import("./CodeEditor"));

export type CodeTab = "executed" | "equivalent" | "standalone" | "dependencies" | "explanation";
type Lang = "python" | "r";
const TABS: CodeTab[] = ["executed", "equivalent", "standalone", "dependencies", "explanation"];
const EXT: Record<Lang, string> = { python: "py", r: "R" };
const DEBOUNCE_MS = 350;

export const LEVEL_STYLE: Record<EquivalenceClaim["level"], string> = {
  exact: "border-[var(--color-ok)] text-[var(--color-ok-text)]",
  tolerance: "border-[var(--color-accent)] text-[var(--color-accent-text)]",
  approximate: "border-[var(--color-warn)] text-[var(--color-warn-text)]",
  unverified: "border-base text-muted",
  not_available: "border-base text-muted",
};

/** What the workflow looks like to the code view: node types, settings and connections. */
function useWorkflowKey(): string {
  return useWorkflow((s) =>
    JSON.stringify([
      s.nodes.map((n) => [n.id, n.data.type, n.data.params, n.data.label ?? ""]),
      s.edges.map((e) => [e.source, e.sourceHandle, e.target, e.targetHandle]),
    ]),
  );
}

/** Lines of the current code that the hovered parameter controls. */
export function linesFor(lines: ParamLines | undefined, param: string | null): number[] {
  return (param && lines?.[param]) || [];
}

export function EquivalenceBadge({ claim, lang }: { claim: EquivalenceClaim; lang: Lang }) {
  const { t } = useTranslation();
  const tip = [t(`code.levelHint.${claim.level}`, { tolerance: claim.tolerance ?? "" }), claim.note ?? ""]
    .filter(Boolean)
    .join(" ");
  return (
    <span
      className={`rounded-full border px-1.5 py-px text-[10px] font-semibold ${LEVEL_STYLE[claim.level]}`}
      title={tip}
      data-testid={`equivalence-${lang}`}
      data-level={claim.level}
    >
      {lang === "python" ? "Python" : "R"} · {t(`code.level.${claim.level}`)}
      {claim.level === "tolerance" && claim.tolerance ? ` ${claim.tolerance}` : ""}
    </span>
  );
}

/** Code inspector (brief §6.2): beside the settings, non-modal; double-click a node or press </>. */
export function CodeInspector({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const nodeId = useWorkflow((s) => s.codeNodeId);
  const node = useWorkflow((s) => s.nodes.find((n) => n.id === s.codeNodeId));
  const manifest = useWorkflow((s) => (node ? s.manifests[node.data.type] : undefined));
  const hoverParam = useWorkflow((s) => s.hoverParam);
  const openCode = useWorkflow((s) => s.openCode);
  const key = useWorkflowKey();
  const [view, setView] = useState<CodeView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<CodeTab>("executed");
  const [lang, setLang] = useState<Lang>("r");
  const [file, setFile] = useState(0);
  const [copied, setCopied] = useState(false);
  const [draft, setDraft] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // live, debounced: any change to the workflow refreshes the code
  useEffect(() => {
    if (!nodeId) return;
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const v = await api.nodeCode(useWorkflow.getState().toWorkflow(), nodeId);
        if (!cancelled) {
          setView(v);
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof ApiError ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [nodeId, key]);

  useEffect(() => {
    setFile(0);
    setDraft(null);
    setMessage(null);
  }, [nodeId, node?.data.type]);

  const custom = Boolean(node?.data.type.startsWith("custom."));
  const current = useMemo(() => {
    if (!view) return null;
    if (tab === "executed") {
      const f = view.executed.files[Math.min(file, view.executed.files.length - 1)];
      return {
        code: f.code,
        language: "python" as Lang,
        lines: f.role === "node" ? view.executed.param_lines : undefined,
        name: f.path.split("/").pop() ?? "impl.py",
      };
    }
    if (tab === "equivalent") {
      const e = view.equivalent.find((x) => x.language === lang) ?? view.equivalent[0];
      return {
        code: e.code,
        language: e.language,
        lines: e.param_lines,
        name: `${view.type}.${EXT[e.language]}`,
      };
    }
    if (tab === "standalone") {
      const s = view.standalone[lang];
      return {
        code: s.code,
        language: lang,
        lines: s.param_lines,
        name: `${view.type}_standalone.${EXT[lang]}`,
      };
    }
    return null;
  }, [view, tab, lang, file]);

  if (!nodeId || !node || !manifest) return null;
  const name = node.data.label ?? nodeName(t, manifest);
  const editable = custom && tab === "executed" && file === 0;

  const copy = async () => {
    if (!current) return;
    await navigator.clipboard.writeText(draft ?? current.code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const download = async () => {
    if (!current) return;
    const text = draft ?? current.code;
    if (isTauri()) {
      const ext = current.name.split(".").pop() ?? "txt";
      const path = await pickSaveAs(current.name, t(`code.lang.${current.language}`), [ext]);
      if (path) setMessage(t("code.saved", { path: (await api.saveText(path, text)).path }));
    } else downloadText(current.name, text, "text/plain");
  };
  const customize = async () => {
    try {
      const res = await api.customizeNode(node.data.type);
      useWorkflow.getState().setManifests(await api.nodes());
      useWorkflow.getState().changeNodeType(node.id, res.type);
      setTab("executed");
      setMessage(t("code.customized", { path: res.path }));
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : String(e));
    }
  };
  const saveSource = async () => {
    if (draft === null) return;
    try {
      await api.saveNodeSource(node.data.type, draft);
      setDraft(null);
      setMessage(t("code.sourceSaved"));
      void useWorkflow.getState().runNode(node.id);
    } catch (e) {
      let text = e instanceof ApiError ? e.message : String(e);
      try {
        text = (JSON.parse(text) as { message: string }).message;
      } catch {
        /* plain text */
      }
      setMessage(text);
    }
  };

  return (
    <aside
      className="surface flex w-[38rem] max-w-[45vw] shrink-0 flex-col border-s border-base"
      aria-label={t("code.title", { name })}
      data-testid="code-inspector"
    >
      <header className="flex items-center gap-2 border-b border-base px-3 py-2">
        <Code2 size={16} aria-hidden className="text-[var(--color-accent-text)]" />
        <h2 className="min-w-0 flex-1 truncate text-sm font-semibold">{t("code.title", { name })}</h2>
        {view &&
          view.equivalent.map((e) => <EquivalenceBadge key={e.language} claim={e.claim} lang={e.language} />)}
        <button
          type="button"
          className="btn !px-2"
          onClick={() => openCode(null)}
          aria-label={t("code.close")}
          title={t("code.close")}
        >
          <X size={14} aria-hidden />
        </button>
      </header>

      <div role="tablist" aria-label={t("code.tabs")} className="flex gap-1 border-b border-base px-2 pt-1">
        {TABS.map((id) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            className={`rounded-t px-2 py-1 text-xs ${tab === id ? "bg-[var(--surface-2)] font-semibold" : "text-muted"}`}
            onClick={() => setTab(id)}
            data-testid={`code-tab-${id}`}
          >
            {t(`code.tab.${id}`)}
          </button>
        ))}
      </div>

      {current && (
        <div className="flex flex-wrap items-center gap-2 px-3 py-1.5 text-xs">
          {tab === "executed" && view && (
            <select
              className="input !h-7 max-w-[60%] !py-0 text-xs"
              value={file}
              onChange={(e) => setFile(Number(e.target.value))}
              aria-label={t("code.file")}
            >
              {view.executed.files.map((f, i) => (
                <option key={f.path} value={i}>
                  {f.role === "node"
                    ? t("code.nodeFile", { path: f.path })
                    : t("code.helperFile", { path: f.path })}
                </option>
              ))}
            </select>
          )}
          {(tab === "equivalent" || tab === "standalone") && (
            <div
              className="flex overflow-hidden rounded border border-base"
              role="group"
              aria-label={t("code.language")}
            >
              {(["python", "r"] as Lang[]).map((l) => (
                <button
                  key={l}
                  type="button"
                  className={`px-2 py-0.5 ${lang === l ? "bg-[var(--color-accent-soft)] font-semibold" : ""}`}
                  aria-pressed={lang === l}
                  onClick={() => setLang(l)}
                  data-testid={`code-lang-${l}`}
                >
                  {t(`code.lang.${l}`)}
                </button>
              ))}
            </div>
          )}
          <span className="flex-1" />
          {loading && <span className="text-muted">{t("code.updating")}</span>}
          {editable && draft !== null && (
            <button type="button" className="btn btn-primary !h-7" onClick={() => void saveSource()}>
              <Save size={13} aria-hidden /> {t("code.saveSource")}
            </button>
          )}
          <button type="button" className="btn !h-7" onClick={() => void copy()} data-testid="code-copy">
            {copied ? <Check size={13} aria-hidden /> : <Copy size={13} aria-hidden />}
            {copied ? t("code.copied") : t("code.copy")}
          </button>
          <button
            type="button"
            className="btn !h-7"
            onClick={() => void download()}
            data-testid="code-download"
          >
            <Download size={13} aria-hidden /> {t("code.download")}
          </button>
        </div>
      )}

      {message && (
        <p className="mx-3 mb-1 rounded bg-[var(--surface-2)] px-2 py-1 text-xs" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="mx-3 my-2 text-xs text-[var(--color-err-text)]" role="alert">
          {t("code.failed", { message: error })}
        </p>
      )}
      {!view && !error && <p className="p-4 text-xs text-muted">{t("code.loading")}</p>}

      {view && tab === "executed" && (
        <p className="px-3 pb-1 text-[11px] leading-snug text-muted">
          {file === 0 ? t("code.executedNote") : t("code.helperNote")}
        </p>
      )}
      {view && tab === "executed" && file === 0 && (
        <details className="mx-3 mb-1 text-[11px]">
          <summary className="cursor-pointer text-muted">{t("code.callSummary")}</summary>
          <pre
            className="mt-1 max-h-40 overflow-auto rounded bg-[var(--surface-2)] p-2 font-mono"
            data-testid="code-call"
          >
            {view.executed.call}
          </pre>
        </details>
      )}
      {view && tab === "equivalent" && (
        <p className="px-3 pb-1 text-[11px] leading-snug text-muted">
          {t(
            `code.levelHint.${view.equivalent.find((e) => e.language === lang)?.claim.level ?? "unverified"}`,
            {
              tolerance: view.equivalent.find((e) => e.language === lang)?.claim.tolerance ?? "",
            },
          )}{" "}
          {view.equivalent.find((e) => e.language === lang)?.claim.note ?? ""}
        </p>
      )}
      {view && tab === "standalone" && (
        <p className="px-3 pb-1 text-[11px] leading-snug text-muted">{t("code.standaloneNote")}</p>
      )}

      {current && (
        <div className="min-h-0 flex-1 border-t border-base" data-testid={`code-view-${tab}`}>
          <Suspense fallback={<p className="p-4 text-xs text-muted">{t("code.loading")}</p>}>
            <CodeEditor
              code={editable && draft !== null ? draft : current.code}
              language={current.language}
              highlight={linesFor(current.lines, hoverParam)}
              dark={dark}
              label={t("code.editorLabel", { name: current.name })}
              readOnly={!editable}
              onChange={editable ? (c) => setDraft(c === current.code ? null : c) : undefined}
            />
          </Suspense>
          {/* the text itself, for tests and screen readers that do not enter the editor */}
          <pre className="sr-only" data-testid={`code-text-${tab}`}>
            {current.code}
          </pre>
        </div>
      )}

      {view && tab === "dependencies" && <Dependencies view={view} />}
      {view && tab === "explanation" && <Explanation view={view} />}

      {view && (
        <details className="border-t border-base px-3 py-2 text-xs">
          <summary className="cursor-pointer font-medium">{t("code.expert")}</summary>
          {custom ? (
            <p className="mt-1 text-muted">{t("code.customHint")}</p>
          ) : (
            <div className="mt-1 space-y-1">
              <p className="text-muted">{t("code.customizeHint")}</p>
              <button
                type="button"
                className="btn !h-7"
                onClick={() => void customize()}
                data-testid="code-customize"
              >
                {t("code.customize")}
              </button>
            </div>
          )}
        </details>
      )}
    </aside>
  );
}

function Dependencies({ view }: { view: CodeView }) {
  const { t } = useTranslation();
  return (
    <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-3 text-xs" data-testid="code-dependencies">
      {(["python", "r"] as Lang[]).map((l) => (
        <section key={l}>
          <h3 className="mb-1 font-semibold">{t(`code.lang.${l}`)}</h3>
          <table className="w-full border-collapse">
            <thead>
              <tr className="text-start text-muted">
                <th className="py-0.5 text-start font-medium">{t("code.package")}</th>
                <th className="py-0.5 text-start font-medium">{t("code.version")}</th>
                <th className="py-0.5 text-start font-medium">{t("code.licence")}</th>
              </tr>
            </thead>
            <tbody>
              {view.dependencies[l].map((d) => (
                <tr key={d.package} className="border-t border-base align-top" title={d.citation}>
                  <td className="py-1 pe-2 font-medium">{d.package}</td>
                  <td className="py-1 pe-2 font-mono">{d.version || t("code.versionR")}</td>
                  <td className="py-1">{d.licence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
      <section>
        <h3 className="mb-1 font-semibold">{t("code.cite")}</h3>
        <ul className="list-disc space-y-1 ps-4">
          {[...view.dependencies.python, ...view.dependencies.r]
            .filter((d) => d.citation)
            .map((d) => (
              <li key={d.package}>{d.citation}</li>
            ))}
        </ul>
      </section>
    </div>
  );
}

function Explanation({ view }: { view: CodeView }) {
  const { t } = useTranslation();
  const e = view.explanation;
  return (
    <div
      className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3 text-xs leading-relaxed"
      data-testid="code-explanation"
    >
      {e.summary && <p className="font-medium">{e.summary}</p>}
      {e.plain && <p>{e.plain}</p>}
      <section>
        <h3 className="mb-1 font-semibold">{t("code.settingsUsed")}</h3>
        <ul className="space-y-1">
          {e.settings.map((s) => (
            <li key={s.id}>
              <span className="font-medium">{s.label}:</span> {s.value}
              {s.default && <span className="text-muted"> ({t("code.default")})</span>}
              {s.description && <span className="block text-[11px] text-muted">{s.description}</span>}
            </li>
          ))}
        </ul>
      </section>
      <section className="flex flex-wrap gap-2">
        <EquivalenceBadge claim={e.equivalence.python} lang="python" />
        <EquivalenceBadge claim={e.equivalence.r} lang="r" />
      </section>
      <p className="text-[11px] text-muted">{t("code.explanationNote")}</p>
    </div>
  );
}
