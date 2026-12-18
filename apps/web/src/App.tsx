import { ReactFlowProvider } from "@xyflow/react";
import {
  Database,
  FilePlus2,
  FolderOpen,
  Keyboard,
  LayoutTemplate,
  Loader2,
  Moon,
  Play,
  Redo2,
  Save,
  Sparkles,
  Sun,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, waitForEngine } from "./api/client";
import type { ProjectFile } from "./api/types";
import { Canvas } from "./components/Canvas";
import { Inspector } from "./components/Inspector";
import { Palette } from "./components/Palette";
import { LANGUAGES } from "./i18n";
import {
  chooseBrowserFile,
  downloadText,
  isTauri,
  launchFile,
  onDesktopFileDrop,
  DATA_EXTENSIONS,
  pickFilePath,
  pickSavePath,
} from "./lib/platform";
import { readerFor } from "./components/nodeMeta";
import { useWorkflow } from "./store/workflow";

type EngineState =
  { kind: "starting" } | { kind: "ready"; version: string } | { kind: "down"; error: string };

const isData = (name: string) => readerFor(name) !== null;
const isProject = (name: string) => /\.sflow$/i.test(name);

function useTheme(): [boolean, () => void] {
  const [dark, setDark] = useState(() => {
    const s = localStorage.getItem("statflow.theme");
    return s ? s === "dark" : window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("statflow.theme", dark ? "dark" : "light");
  }, [dark]);
  return [dark, () => setDark((d) => !d)];
}

export default function App() {
  const { t, i18n } = useTranslation();
  const [dark, toggleTheme] = useTheme();
  const [engine, setEngine] = useState<EngineState>({ kind: "starting" });
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [dragging, setDragging] = useState(false);
  const s = useWorkflow();

  const connect = useCallback(async () => {
    setEngine({ kind: "starting" });
    try {
      const h = await waitForEngine();
      useWorkflow.getState().setManifests(await api.nodes());
      setEngine({ kind: "ready", version: h.version });
    } catch (e) {
      setEngine({ kind: "down", error: String(e) });
    }
  }, []);

  useEffect(() => {
    void connect();
  }, [connect]);

  // ---- actions -----------------------------------------------------------------------------------
  const addData = useCallback(
    (path: string, name: string) => {
      const st = useWorkflow.getState();
      const id = st.addNode(readerFor(name) ?? readerFor(path) ?? "io.read_csv", { params: { path } });
      if (id) st.toast({ kind: "success", message: t("toast.dataLoaded", { name }) });
      return id;
    },
    [t],
  );

  const openProjectFile = useCallback(
    async (path: string) => {
      try {
        useWorkflow.getState().loadProject(await api.loadProject(path), path);
        useWorkflow.getState().toast({ kind: "success", message: t("toast.loaded") });
      } catch (e) {
        useWorkflow.getState().toast({ kind: "error", message: String((e as Error).message ?? e) });
      }
    },
    [t],
  );

  const openData = useCallback(async () => {
    if (isTauri()) {
      const path = await pickFilePath("data");
      if (path) addData(path, path.split(/[\\/]/).pop() ?? path);
      return;
    }
    const f = await chooseBrowserFile(DATA_EXTENSIONS.map((e) => `.${e}`).join(","));
    if (f) addData((await api.upload(f)).path, f.name);
  }, [addData]);

  const trySample = useCallback(() => {
    const st = useWorkflow.getState();
    const read = addData("sample://students.csv", "students.csv");
    if (read) st.addNode("explore.describe", { connectFrom: read });
  }, [addData]);

  const saveProject = useCallback(async () => {
    const st = useWorkflow.getState();
    const project = st.toProject();
    if (isTauri()) {
      const path = st.projectPath ?? (await pickSavePath(`${st.title}.sflow`));
      if (!path) return;
      const res = await api.saveProject(path, project);
      st.markSaved(res.path);
    } else {
      downloadText(`${st.title}.sflow`, JSON.stringify(project, null, 2));
      st.markSaved(null);
    }
    st.toast({ kind: "success", message: t("toast.saved") });
  }, [t]);

  const openProject = useCallback(async () => {
    if (isTauri()) {
      const path = await pickFilePath("project");
      if (path) await openProjectFile(path);
      return;
    }
    const f = await chooseBrowserFile(".sflow");
    if (!f) return;
    try {
      const p = JSON.parse(await f.text()) as ProjectFile;
      if (p.format !== "statflow-project") throw new Error();
      useWorkflow.getState().loadProject(p, null);
    } catch {
      useWorkflow.getState().toast({ kind: "error", message: t("toast.invalidProject") });
    }
  }, [openProjectFile, t]);

  // ---- desktop integration: file association and drag & drop with real paths ---------------------
  useEffect(() => {
    if (engine.kind !== "ready") return;
    void launchFile().then((p) => {
      if (p && isProject(p)) void openProjectFile(p);
      else if (p && isData(p)) addData(p, p.split(/[\\/]/).pop() ?? p);
    });
    let unlisten: (() => void) | undefined;
    void onDesktopFileDrop((paths) => {
      for (const p of paths) {
        if (isProject(p)) void openProjectFile(p);
        else if (isData(p)) addData(p, p.split(/[\\/]/).pop() ?? p);
        else useWorkflow.getState().toast({ kind: "error", message: t("toast.notCsv") });
      }
    }).then((u) => (unlisten = u));
    return () => unlisten?.();
  }, [engine.kind, openProjectFile, addData, t]);

  // browser drag & drop of files
  const onWindowDrop = async (e: React.DragEvent) => {
    setDragging(false);
    const files = Array.from(e.dataTransfer.files ?? []);
    if (!files.length || isTauri()) return;
    e.preventDefault();
    for (const f of files) {
      if (isData(f.name)) addData((await api.upload(f)).path, f.name);
      else useWorkflow.getState().toast({ kind: "error", message: t("toast.notCsv") });
    }
  };

  // ---- keyboard shortcuts ------------------------------------------------------------------------
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      const typing = el.closest("input, textarea, select, [contenteditable=true]");
      const mod = e.ctrlKey || e.metaKey;
      const st = useWorkflow.getState();
      if (mod && e.key.toLowerCase() === "z" && !e.shiftKey && !typing) {
        e.preventDefault();
        st.undo();
      } else if (
        mod &&
        (e.key.toLowerCase() === "y" || (e.shiftKey && e.key.toLowerCase() === "z")) &&
        !typing
      ) {
        e.preventDefault();
        st.redo();
      } else if (mod && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void saveProject();
      } else if (mod && e.key.toLowerCase() === "o") {
        e.preventDefault();
        void openData();
      } else if (e.key === " " && !typing && !el.closest("button")) {
        e.preventDefault();
        void st.run();
      } else if (e.key === "?" && !typing) {
        setShowShortcuts((v) => !v);
      } else if (e.key === "Escape") {
        setShowShortcuts(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [saveProject, openData]);

  // ---- render ------------------------------------------------------------------------------------
  if (engine.kind !== "ready") {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
        <img src="/logo.svg" alt="" className="h-14 w-14" />
        {engine.kind === "starting" ? (
          <p className="flex items-center gap-2 text-muted">
            <Loader2 className="animate-spin" size={16} aria-hidden /> {t("app.starting")}
          </p>
        ) : (
          <div role="alert" className="max-w-md space-y-2">
            <p className="font-semibold">{t("app.engineDown")}</p>
            <p className="text-sm text-muted">{t("app.engineDownWhy")}</p>
            <button type="button" className="btn btn-primary" onClick={() => void connect()}>
              {t("app.retry")}
            </button>
          </div>
        )}
      </div>
    );
  }

  const showHome = s.nodes.length === 0;

  return (
    <div
      className="flex h-full flex-col"
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          setDragging(true);
        }
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragging(false);
      }}
      onDrop={onWindowDrop}
    >
      <header className="surface flex h-12 shrink-0 items-center gap-2 border-b border-base px-3">
        <img src="/logo.svg" alt="" className="h-6 w-6" />
        <h1 className="me-2 font-semibold">
          {t("app.name")}
          <span className="ms-2 rounded bg-[var(--color-accent-soft)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--color-accent)]">
            {t("app.preview")}
          </span>
        </h1>
        <div className="h-6 w-px bg-[var(--border)]" />
        <button type="button" className="btn" onClick={() => s.newProject()} title={t("toolbar.new")}>
          <FilePlus2 size={15} aria-hidden />
          <span className="hidden lg:inline">{t("toolbar.new")}</span>
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => void openData()}
          title={`${t("toolbar.openData")} (Ctrl+O)`}
        >
          <Upload size={15} aria-hidden />
          <span className="hidden lg:inline">{t("toolbar.openData")}</span>
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => void openProject()}
          title={t("toolbar.openProject")}
        >
          <FolderOpen size={15} aria-hidden />
          <span className="hidden lg:inline">{t("toolbar.openProject")}</span>
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => void saveProject()}
          title={`${t("toolbar.save")} (Ctrl+S)`}
        >
          <Save size={15} aria-hidden />
          <span className="hidden lg:inline">{t("toolbar.save")}</span>
          {s.dirty && <span className="h-1.5 w-1.5 rounded-full bg-[var(--color-accent)]" aria-hidden />}
        </button>
        <div className="h-6 w-px bg-[var(--border)]" />
        <button
          type="button"
          className="btn !px-2"
          onClick={s.undo}
          disabled={!s.past.length}
          title={`${t("toolbar.undo")} (Ctrl+Z)`}
          aria-label={t("toolbar.undo")}
        >
          <Undo2 size={15} aria-hidden />
        </button>
        <button
          type="button"
          className="btn !px-2"
          onClick={s.redo}
          disabled={!s.future.length}
          title={`${t("toolbar.redo")} (Ctrl+Y)`}
          aria-label={t("toolbar.redo")}
        >
          <Redo2 size={15} aria-hidden />
        </button>
        <button
          type="button"
          className="btn btn-primary min-w-24 justify-center"
          onClick={() => void s.run()}
          disabled={!s.nodes.length}
          title={`${t("toolbar.run")} (Space)`}
          data-testid="run"
        >
          {s.running ? (
            <Loader2 size={15} className="animate-spin" aria-hidden />
          ) : (
            <Play size={15} aria-hidden />
          )}
          {s.running ? t("toolbar.running") : t("toolbar.run")}
        </button>
        <div className="flex-1" />
        <select
          className="input !w-auto"
          value={i18n.language}
          onChange={(e) => void i18n.changeLanguage(e.target.value)}
          aria-label={t("toolbar.language")}
        >
          {LANGUAGES.map((l) => (
            <option key={l.code} value={l.code}>
              {l.label}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn !px-2"
          onClick={toggleTheme}
          title={t("toolbar.theme")}
          aria-label={t("toolbar.theme")}
        >
          {dark ? <Sun size={15} aria-hidden /> : <Moon size={15} aria-hidden />}
        </button>
        <button
          type="button"
          className="btn !px-2"
          onClick={() => setShowShortcuts(true)}
          title={`${t("toolbar.shortcuts")} (?)`}
          aria-label={t("toolbar.shortcuts")}
        >
          <Keyboard size={15} aria-hidden />
        </button>
      </header>

      <main className="flex min-h-0 flex-1">
        <Palette />
        <section className="relative min-w-0 flex-1">
          <ReactFlowProvider>
            <Canvas dark={dark} />
          </ReactFlowProvider>
          {showHome && (
            <div className="absolute inset-0 z-10 flex items-center justify-center bg-[var(--surface-2)]/95 p-6">
              <div className="w-full max-w-3xl text-center">
                <p className="mb-1 text-sm text-muted">{t("app.tagline")}</p>
                <h2 className="mb-6 text-2xl font-semibold">{t("home.title")}</h2>
                <div className="grid gap-4 sm:grid-cols-3">
                  <HomeCard
                    icon={<Database size={28} />}
                    title={t("home.open")}
                    hint={t("home.openHint")}
                    onClick={() => void openData()}
                    testid="home-open"
                  />
                  <HomeCard
                    icon={<Sparkles size={28} />}
                    title={t("home.sample")}
                    hint={t("home.sampleHint")}
                    onClick={trySample}
                    primary
                    testid="home-sample"
                  />
                  <HomeCard
                    icon={<LayoutTemplate size={28} />}
                    title={t("home.template")}
                    hint={t("home.templateHint")}
                    disabled
                    testid="home-template"
                  />
                </div>
                <p className="mt-6 text-xs text-muted">{t("home.drop")}</p>
              </div>
            </div>
          )}
          {dragging && (
            <div className="pointer-events-none absolute inset-3 z-20 flex items-center justify-center rounded-2xl border-4 border-dashed border-[var(--color-accent)] bg-[var(--color-accent-soft)]/70">
              <Upload size={40} className="text-[var(--color-accent)]" aria-hidden />
            </div>
          )}
        </section>
        <Inspector dark={dark} />
      </main>

      <footer className="surface flex h-7 shrink-0 items-center gap-3 border-t border-base px-3 text-[11px] text-muted">
        <span>StatFlow Core v{engine.version}</span>
        <span>·</span>
        <span>{Object.keys(s.manifests).length} nodes</span>
        {s.lastRunMs !== null && (
          <>
            <span>·</span>
            <span>{Math.round(s.lastRunMs)} ms</span>
          </>
        )}
        {s.runError && <span className="text-[var(--color-err)]">· {s.runError}</span>}
      </footer>

      <div className="pointer-events-none fixed bottom-10 end-4 z-50 flex flex-col gap-2" aria-live="polite">
        {s.toasts.map((toast) => (
          <div
            key={toast.id}
            className={`surface pointer-events-auto flex items-center gap-3 rounded-lg border px-3 py-2 text-sm shadow-lg ${
              toast.kind === "error" ? "border-[var(--color-err)]" : "border-base"
            }`}
          >
            <span>{t(toast.message, { defaultValue: toast.message })}</span>
            {toast.undo && (
              <button
                type="button"
                className="font-semibold text-[var(--color-accent)]"
                onClick={() => {
                  s.undo();
                  s.dismissToast(toast.id);
                }}
              >
                {t("toast.undo")}
              </button>
            )}
            <button type="button" onClick={() => s.dismissToast(toast.id)} aria-label={t("shortcuts.close")}>
              <X size={14} aria-hidden />
            </button>
          </div>
        ))}
      </div>

      {showShortcuts && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
          onClick={() => setShowShortcuts(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={t("shortcuts.title")}
            className="surface w-80 rounded-xl p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <h2 className="mb-3 font-semibold">{t("shortcuts.title")}</h2>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              {[
                ["Space", "shortcuts.run"],
                ["Ctrl+Z", "shortcuts.undo"],
                ["Ctrl+Y", "shortcuts.redo"],
                ["Ctrl+S", "shortcuts.save"],
                ["Ctrl+O", "shortcuts.open"],
                ["Delete", "shortcuts.delete"],
                ["?", "shortcuts.help"],
              ].map(([k, label]) => (
                <div key={k} className="contents">
                  <dt>
                    <kbd className="surface-3 rounded px-1.5 py-0.5 font-mono text-xs">{k}</kbd>
                  </dt>
                  <dd>{t(label)}</dd>
                </div>
              ))}
            </dl>
            <button
              type="button"
              className="btn mt-4 w-full justify-center"
              onClick={() => setShowShortcuts(false)}
            >
              {t("shortcuts.close")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function HomeCard(props: {
  icon: React.ReactNode;
  title: string;
  hint: string;
  onClick?: () => void;
  primary?: boolean;
  disabled?: boolean;
  testid: string;
}) {
  return (
    <button
      type="button"
      onClick={props.onClick}
      disabled={props.disabled}
      data-testid={props.testid}
      className={`surface flex min-h-40 flex-col items-center justify-center gap-2 rounded-2xl border-2 p-5 text-center shadow-sm transition hover:-translate-y-0.5 hover:shadow-md disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 ${
        props.primary ? "border-[var(--color-accent)]" : "border-base"
      }`}
    >
      <span className="text-[var(--color-accent)]">{props.icon}</span>
      <span className="text-base font-semibold">{props.title}</span>
      <span className="text-xs text-muted">{props.hint}</span>
    </button>
  );
}
