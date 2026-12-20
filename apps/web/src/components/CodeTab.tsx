/**
 * Code workspace (ADR 0029, Preview): an RStudio-like tab with a script editor, a Python or R console, the
 * variables and plots it produced, tables loaded from executed nodes, "Save as node", and the optional
 * OpenCode agent. Consoles run in their own process and stop when idle, so they cost no memory when unused.
 */
import { Eraser, FolderOpen, PackagePlus, Play, Save, Table2 } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, api } from "../api/client";
import type { WsLanguage, WsConstant, WsFile, WsRunResult, WsStatus, WsVariable } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { AgentPanel } from "./AgentPanel";
import { nodeLabel } from "./Dock";

const CodeEditor = lazy(() => import("./CodeEditor"));

type Side = "console" | "variables" | "plots" | "agent";
const STARTER: Record<WsLanguage, string> = {
  python: "# Python. Load a table from a node with the button above, then for example:\n# df.describe()\n",
  r: "# R. Load a table from a node with the button above, then for example:\n# summary(df)\n",
};
const FILE: Record<WsLanguage, string> = { python: "script.py", r: "script.R" };

/** One workspace per project, remembered in the project (an id only: the folder lives in the data folder). */
export function useWorkspaceId(): string {
  const id = useWorkflow((s) => s.ui.workspaceId as string | undefined);
  useEffect(() => {
    if (!id)
      useWorkflow
        .getState()
        .setUi({ workspaceId: `ws${Math.random().toString(36).slice(2, 10)}` }, { quiet: true });
  }, [id]);
  return id ?? "default";
}

export function errorText(e: unknown): string {
  if (!(e instanceof ApiError)) return String(e);
  try {
    const d = JSON.parse(e.message) as { message?: string };
    return d.message ?? e.message;
  } catch {
    return e.message;
  }
}

export function errorCode(e: unknown): string | null {
  if (!(e instanceof ApiError)) return null;
  try {
    return (JSON.parse(e.message) as { code?: string }).code ?? null;
  } catch {
    return null;
  }
}

interface Entry {
  code: string;
  result: WsRunResult;
}

export function CodeTab({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const ws = useWorkspaceId();
  const [language, setLanguage] = useState<WsLanguage>("python");
  const [path, setPath] = useState<string>(FILE.python);
  const [code, setCode] = useState(STARTER.python);
  const [saved, setSaved] = useState(STARTER.python);
  const [files, setFiles] = useState<WsFile[]>([]);
  const [status, setStatus] = useState<WsStatus | null>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [vars, setVars] = useState<WsVariable[]>([]);
  const [plots, setPlots] = useState<string[]>([]);
  const [side, setSide] = useState<Side>("console");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [saveNode, setSaveNode] = useState(false);

  const refreshFiles = useCallback(async () => {
    try {
      setFiles((await api.wsFiles(ws)).files);
    } catch {
      /* engine not ready */
    }
  }, [ws]);

  useEffect(() => {
    api.wsStatus(ws).then(setStatus, () => setStatus(null));
    void refreshFiles();
  }, [ws, refreshFiles]);

  const open = async (p: string) => {
    try {
      const f = await api.wsReadFile(ws, p);
      setPath(p);
      setCode(f.content);
      setSaved(f.content);
      setLanguage(p.toLowerCase().endsWith(".r") ? "r" : "python");
    } catch (e) {
      setNote(errorText(e));
    }
  };

  const save = async () => {
    try {
      await api.wsWriteFile(ws, path, code);
      setSaved(code);
      setNote(t("workspace.saved", { path }));
      void refreshFiles();
    } catch (e) {
      setNote(errorText(e));
    }
  };

  const run = async () => {
    setBusy(true);
    setNote(null);
    try {
      const result = await api.wsRun(ws, language, code);
      setEntries((list) => [...list.slice(-49), { code, result }]);
      setVars(result.vars);
      if (result.plots.length) {
        setPlots(result.plots);
        setSide("plots");
      } else setSide((s) => (s === "agent" ? s : "console"));
    } catch (e) {
      setNote(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const switchLanguage = (lang: WsLanguage) => {
    setLanguage(lang);
    setVars([]);
    if (code === saved && files.every((f) => f.path !== path)) {
      setCode(STARTER[lang]);
      setSaved(STARTER[lang]);
      setPath(FILE[lang]);
    }
  };

  const reset = async () => {
    await api.wsReset(ws, language).catch(() => undefined);
    setVars([]);
    setEntries([]);
    setPlots([]);
    setNote(t("workspace.resetDone"));
  };

  return (
    <div className="flex h-full min-h-0 flex-col" data-testid="code-tab">
      <div className="flex flex-wrap items-center gap-1.5 border-b border-base px-2 py-1 text-xs">
        <span className="rounded bg-[var(--surface-3)] px-1.5 py-0.5 text-[10px] font-semibold uppercase">
          {t("workspace.preview")}
        </span>
        <select
          className="input !w-auto !py-0.5 text-xs"
          value={language}
          onChange={(e) => switchLanguage(e.target.value as WsLanguage)}
          aria-label={t("workspace.language")}
          data-testid="ws-language"
        >
          <option value="python">Python</option>
          <option value="r" disabled={!status?.rscript}>
            {status && !status.rscript ? t("workspace.rMissing") : "R"}
          </option>
        </select>
        <label className="flex items-center gap-1">
          <FolderOpen size={13} aria-hidden />
          <span className="sr-only">{t("workspace.file")}</span>
          <select
            className="input !w-auto !py-0.5 text-xs"
            value={files.some((f) => f.path === path) ? path : ""}
            onChange={(e) => e.target.value && void open(e.target.value)}
            data-testid="ws-file"
          >
            <option value="">{path}</option>
            {files
              .filter((f) => f.text)
              .map((f) => (
                <option key={f.path} value={f.path}>
                  {f.path}
                </option>
              ))}
          </select>
        </label>
        <button
          type="button"
          className="btn !py-0.5 text-xs"
          onClick={save}
          disabled={code === saved && files.some((f) => f.path === path)}
          data-testid="ws-save"
        >
          <Save size={13} aria-hidden /> {t("workspace.save")}
        </button>
        <button
          type="button"
          className="btn btn-primary !py-0.5 text-xs"
          onClick={run}
          disabled={busy}
          title={`${t("workspace.run")} (Ctrl+Enter)`}
          data-testid="ws-run"
        >
          <Play size={13} aria-hidden /> {busy ? t("workspace.running") : t("workspace.run")}
        </button>
        <LoadTable ws={ws} language={language} onLoaded={(v, msg) => (setVars(v), setNote(msg))} />
        <button type="button" className="btn !py-0.5 text-xs" onClick={reset} data-testid="ws-reset">
          <Eraser size={13} aria-hidden /> {t("workspace.reset")}
        </button>
        {language === "python" && (
          <button
            type="button"
            className="btn !py-0.5 text-xs"
            onClick={() => setSaveNode((v) => !v)}
            aria-expanded={saveNode}
            data-testid="ws-save-node"
          >
            <PackagePlus size={13} aria-hidden /> {t("workspace.saveNode")}
          </button>
        )}
        {note && (
          <span className="text-muted" role="status" data-testid="ws-note">
            {note}
          </span>
        )}
      </div>
      {saveNode && <SaveAsNode code={code} onClose={() => setSaveNode(false)} />}
      <div className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-2">
        <div
          className="min-h-[8rem] border-e border-base"
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
              e.preventDefault();
              void run();
            }
          }}
        >
          <Suspense fallback={<p className="p-2 text-xs text-muted">{t("workspace.loadingEditor")}</p>}>
            <CodeEditor
              code={code}
              language={language}
              highlight={[]}
              dark={dark}
              label={t("workspace.editor")}
              readOnly={false}
              onChange={setCode}
            />
          </Suspense>
        </div>
        <div className="flex min-h-0 flex-col">
          <div
            role="tablist"
            aria-label={t("workspace.panels")}
            className="flex gap-0.5 border-b border-base px-1"
          >
            {(["console", "variables", "plots", "agent"] as const).map((s) => (
              <button
                key={s}
                type="button"
                role="tab"
                aria-selected={side === s}
                className={`rounded px-2 py-1 text-xs ${side === s ? "font-semibold text-[var(--color-accent-text)]" : ""}`}
                onClick={() => setSide(s)}
                data-testid={`ws-side-${s}`}
              >
                {t(`workspace.side.${s}`)}
                {s === "variables" && vars.length > 0 && ` (${vars.length})`}
                {s === "plots" && plots.length > 0 && ` (${plots.length})`}
              </button>
            ))}
          </div>
          <div className="min-h-0 flex-1 overflow-auto p-2 text-xs">
            {side === "console" && <Console entries={entries} />}
            {side === "variables" && <Variables vars={vars} />}
            {side === "plots" &&
              (plots.length ? (
                plots.map((p, i) => (
                  <img
                    key={i}
                    src={`data:image/png;base64,${p}`}
                    alt={t("workspace.plotAlt", { n: i + 1 })}
                    className="mb-2 max-w-full bg-white"
                    data-testid="ws-plot"
                  />
                ))
              ) : (
                <p className="text-muted">{t("workspace.noPlots")}</p>
              ))}
            {side === "agent" && (
              <AgentPanel
                ws={ws}
                status={status}
                onStatus={setStatus}
                onFilesChanged={async () => {
                  await refreshFiles();
                  if (files.some((f) => f.path === path) && code === saved) void open(path);
                }}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Console({ entries }: { entries: Entry[] }) {
  const { t } = useTranslation();
  if (!entries.length) return <p className="text-muted">{t("workspace.consoleEmpty")}</p>;
  return (
    <div className="space-y-2 font-mono" data-testid="ws-console">
      {entries.map((e, i) => (
        <div key={i}>
          {e.result.restarted && i > 0 && <p className="text-muted italic">{t("workspace.restarted")}</p>}
          <pre className="text-muted whitespace-pre-wrap">
            {e.code.trim().split("\n").slice(0, 3).join("\n")}
          </pre>
          {e.result.stdout && <pre className="whitespace-pre-wrap">{e.result.stdout}</pre>}
          {e.result.stderr && (
            <pre className="whitespace-pre-wrap text-[var(--color-warn)]">{e.result.stderr}</pre>
          )}
          {e.result.error && (
            <pre className="whitespace-pre-wrap text-[var(--color-err)]" data-testid="ws-error">
              {e.result.code === "no_r" ? t("workspace.rMissingLong") : e.result.error}
            </pre>
          )}
        </div>
      ))}
    </div>
  );
}

function Variables({ vars }: { vars: WsVariable[] }) {
  const { t } = useTranslation();
  if (!vars.length) return <p className="text-muted">{t("workspace.noVariables")}</p>;
  return (
    <table className="w-full text-start" data-testid="ws-vars">
      <thead>
        <tr className="text-muted">
          <th className="pe-3 text-start">{t("workspace.var.name")}</th>
          <th className="pe-3 text-start">{t("workspace.var.type")}</th>
          <th className="pe-3 text-start">{t("workspace.var.size")}</th>
          <th className="pe-3 text-start">{t("workspace.var.value")}</th>
        </tr>
      </thead>
      <tbody>
        {vars.map((v) => (
          <tr key={v.name} className="border-t border-base">
            <td className="pe-3 font-mono whitespace-nowrap">{v.name}</td>
            <td className="pe-3 whitespace-nowrap">{v.type}</td>
            <td className="pe-3 whitespace-nowrap">{v.shape}</td>
            <td className="max-w-[16rem] truncate font-mono" title={v.preview}>
              {v.preview}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Put the table of an executed node into the console as a variable (cached results are reused). */
function LoadTable({
  ws,
  language,
  onLoaded,
}: {
  ws: string;
  language: WsLanguage;
  onLoaded: (vars: WsVariable[], note: string) => void;
}) {
  const { t } = useTranslation();
  const nodes = useWorkflow((s) => s.nodes);
  const results = useWorkflow((s) => s.results);
  const manifests = useWorkflow((s) => s.manifests);
  const withTables = useMemo(
    () =>
      nodes.filter(
        (n) =>
          ["done", "cached"].includes(results[n.id]?.status ?? "") &&
          (manifests[n.data.type]?.outputs ?? []).some((o) => o.type === "table"),
      ),
    [nodes, results, manifests],
  );
  const load = async (id: string) => {
    try {
      const out = await api.wsLoad(ws, language, useWorkflow.getState().toWorkflow(), id, "df");
      onLoaded(out.vars, t("workspace.loaded", { name: out.name, rows: out.rows, columns: out.columns }));
    } catch (e) {
      onLoaded([], errorText(e));
    }
  };
  return (
    <label className="flex items-center gap-1">
      <Table2 size={13} aria-hidden />
      <span className="sr-only">{t("workspace.loadTable")}</span>
      <select
        className="input !w-auto !py-0.5 text-xs"
        value=""
        onChange={(e) => e.target.value && void load(e.target.value)}
        disabled={!withTables.length}
        title={withTables.length ? t("workspace.loadTableHint") : t("workspace.loadTableNone")}
        data-testid="ws-load"
      >
        <option value="">{t("workspace.loadTable")}</option>
        {withTables.map((n) => (
          <option key={n.id} value={n.id}>
            {nodeLabel(t, n, manifests)}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Save the script as a custom node: the input table is ``df``, the output is ``result`` (or ``df``). */
function SaveAsNode({ code, onClose }: { code: string; onClose: () => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [constants, setConstants] = useState<WsConstant[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [seed, setSeed] = useState(2027);
  const [done, setDone] = useState<{ type: string; name: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.wsConstants(code).then(
      (r) => setConstants(r.constants),
      () => setConstants([]),
    );
  }, [code]);

  const submit = async () => {
    setError(null);
    try {
      const out = await api.wsSaveNode({ name: name.trim(), code, params: chosen, seed });
      useWorkflow.getState().setManifests(await api.nodes());
      setDone(out);
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <div className="space-y-2 border-b border-base p-2 text-xs" data-testid="ws-save-node-form">
      <p className="text-muted">{t("workspace.node.hint")}</p>
      {done ? (
        <div className="flex flex-wrap items-center gap-2" role="status">
          <span data-testid="ws-node-saved">{t("workspace.node.saved", { name: done.name })}</span>
          <button
            type="button"
            className="btn btn-primary !py-0.5 text-xs"
            onClick={() => {
              const st = useWorkflow.getState();
              const from = st.nodes.find((n) => n.selected)?.id;
              st.addNode(done.type, from ? { connectFrom: from } : {});
              onClose();
            }}
            data-testid="ws-node-add"
          >
            {t("workspace.node.add")}
          </button>
          <button type="button" className="btn !py-0.5 text-xs" onClick={onClose}>
            {t("workspace.node.close")}
          </button>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1">
              {t("workspace.node.name")}
              <input
                className="input !w-48 !py-0.5 text-xs"
                value={name}
                onChange={(e) => setName(e.target.value)}
                data-testid="ws-node-name"
              />
            </label>
            <label className="flex items-center gap-1">
              {t("workspace.node.seed")}
              <input
                type="number"
                className="input !w-24 !py-0.5 text-xs"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value) || 0)}
                data-testid="ws-node-seed"
              />
            </label>
          </div>
          <fieldset>
            <legend className="font-semibold">{t("workspace.node.params")}</legend>
            {constants.length === 0 && <p className="text-muted">{t("workspace.node.noConstants")}</p>}
            {constants.map((c) => (
              <label key={c.name} className="me-3 inline-flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={chosen.includes(c.name)}
                  onChange={(e) =>
                    setChosen((list) =>
                      e.target.checked ? [...list, c.name] : list.filter((x) => x !== c.name),
                    )
                  }
                  data-testid={`ws-param-${c.name}`}
                />
                <span className="font-mono">
                  {c.name} = {JSON.stringify(c.value)}
                </span>
              </label>
            ))}
          </fieldset>
          <div className="flex gap-2">
            <button
              type="button"
              className="btn btn-primary !py-0.5 text-xs"
              onClick={submit}
              disabled={!name.trim()}
              data-testid="ws-node-submit"
            >
              {t("workspace.node.submit")}
            </button>
            <button type="button" className="btn !py-0.5 text-xs" onClick={onClose}>
              {t("workspace.node.close")}
            </button>
            {error && <span className="text-[var(--color-err)]">{error}</span>}
          </div>
        </>
      )}
    </div>
  );
}
