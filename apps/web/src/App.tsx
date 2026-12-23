import { ReactFlowProvider } from "@xyflow/react";
import {
  BookOpenText,
  FilePlus2,
  GraduationCap,
  FolderOpen,
  History,
  Lightbulb,
  Keyboard,
  Loader2,
  Moon,
  Play,
  Redo2,
  Save,
  Share2,
  Sparkles,
  Sun,
  Undo2,
  Upload,
  X,
  Menu,
  RefreshCw,
  Settings2,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, waitForEngine } from "./api/client";
import type { ProjectFile } from "./api/types";
import { Academy } from "./components/Academy";
import { AISettings } from "./components/AISettings";
import { Canvas } from "./components/Canvas";
import { ClassicMenu } from "./components/ClassicMenu";
import { UpdatesDialog } from "./components/UpdatesDialog";
import { autoCheckEnabled, checkForUpdate, type UpdateState } from "./lib/updates";
import { CommandPalette, type Command } from "./components/CommandPalette";
import { Celebration } from "./components/Celebration";
import { DiscoveriesPanel } from "./components/DiscoveriesPanel";
import { SaveTemplateDialog } from "./components/SaveTemplateDialog";
import { SessionSummary } from "./components/SessionSummary";
import { ExportDialog } from "./components/ExportDialog";
import { Assistant } from "./components/Assistant";
import { Dock } from "./components/Dock";
import { Home } from "./components/Home";
import { JourneyBar, type Step } from "./components/JourneyBar";
import { MissionBar } from "./components/MissionBar";
import { MoreMenu } from "./components/MoreMenu";
import { StoryStudio } from "./components/StoryStudio";
import { StudyMode } from "./components/StudyMode";
import { ResearchPanel } from "./components/ResearchPanel";
import { Wizard } from "./components/Wizard";
import { addRecent, saveSession, sessionAsProject } from "./lib/session";
import { studyModeEnabled, setStudyMode } from "./lib/study";
import { watchTelemetry } from "./lib/telemetry";
import { CodeInspector } from "./components/CodeInspector";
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
import { useDock } from "./store/dock";
import { useWorkflow, type RunPolicy } from "./store/workflow";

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
  const [aiSettings, setAiSettings] = useState(false);
  const dock = useDock();
  const guideOpen = dock.open && dock.tab === "assistant";
  const historyOpen = dock.open && dock.tab === "history";
  const openGuide = () => useDock.getState().focusAssistant();
  const [discoveriesOpen, setDiscoveriesOpen] = useState(false);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [saveTemplate, setSaveTemplate] = useState(false);
  const [academyOpen, setAcademyOpen] = useState(false);
  const [studyOpen, setStudyOpen] = useState(false);
  const [researchOpen, setResearchOpen] = useState(false);
  const [studio, setStudio] = useState<"story" | "dashboard" | null>(null);
  const [exportTab, setExportTab] = useState<"report" | "code" | null>(null);
  const [palette, setPalette] = useState<{ mode: "all" | "add"; query?: string } | null>(null);
  const [wizard, setWizard] = useState(() => !localStorage.getItem("statflow.wizardDone"));
  const [updates, setUpdates] = useState<{ initial?: UpdateState } | null>(null);
  const [updateNotice, setUpdateNotice] = useState<Extract<UpdateState, { kind: "available" }> | null>(null);
  // opt-in only (off by default): one quiet check at start, shown as a dismissible notice
  useEffect(() => {
    if (!autoCheckEnabled()) return;
    void checkForUpdate().then((u) => u.kind === "available" && setUpdateNotice(u));
  }, []);
  const [classic, setClassic] = useState(() => localStorage.getItem("statflow.classicMenus") === "1");
  const toggleClassic = () =>
    setClassic((c) => {
      localStorage.setItem("statflow.classicMenus", c ? "0" : "1");
      return !c;
    });
  const s = useWorkflow();

  // "Continue where you left off": keep the current canvas in local storage (never sent anywhere)
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const unsub = useWorkflow.subscribe((st, prev) => {
      if (st.nodes === prev.nodes && st.edges === prev.edges && st.title === prev.title) return;
      clearTimeout(timer);
      timer = setTimeout(() => saveSession(st.title, st.toWorkflow()), 800);
    });
    return () => {
      clearTimeout(timer);
      unsub();
    };
  }, []);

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

  // labels, help and result sentences follow the interface language (numbers come from the cache)
  useEffect(() => {
    if (engine.kind !== "ready") return;
    void api.nodes(i18n.language).then((list) => {
      useWorkflow.getState().setManifests(list);
      if (useWorkflow.getState().nodes.length) void useWorkflow.getState().run();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [i18n.language]);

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
        const p = await api.loadProject(path);
        useWorkflow.getState().loadProject(p, path);
        addRecent(p.title, path);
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
      addRecent(project.title, res.path);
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

  const openTemplate = useCallback(
    async (id: string) => {
      try {
        const p = await api.template(id);
        useWorkflow
          .getState()
          .loadProject({ ...p, title: t(`templates.${id}.title`, { defaultValue: p.title }) }, null);
      } catch (e) {
        useWorkflow.getState().toast({ kind: "error", message: String((e as Error).message ?? e) });
      }
    },
    [t],
  );

  const onStep = (step: Step) => {
    const st = useWorkflow.getState();
    if (step === "ask") openGuide();
    else if (step === "connect") void openData();
    else if (step === "prepare") setPalette({ mode: "add", query: t("categories.prep") });
    else if (step === "explore") setPalette({ mode: "add", query: t("categories.explore") });
    else if (step === "analyse") openGuide();
    else if (step === "interpret") {
      const n = st.nodes.find((x) => ["stats", "survey"].includes(st.manifests[x.data.type]?.category ?? ""));
      if (n) st.select(n.id);
      else openGuide();
    } else if (step === "share") setExportTab("report");
  };

  const commands: Command[] = [
    { id: "open", label: t("toolbar.openData"), hint: "Ctrl+O", group: "file", run: () => void openData() },
    { id: "sample", label: t("home.sample"), group: "file", run: trySample },
    { id: "project", label: t("toolbar.openProject"), group: "file", run: () => void openProject() },
    { id: "save", label: t("toolbar.save"), hint: "Ctrl+S", group: "file", run: () => void saveProject() },
    { id: "new", label: t("toolbar.new"), group: "file", run: () => s.newProject() },
    { id: "saveTemplate", label: t("templates.save"), group: "file", run: () => setSaveTemplate(true) },
    {
      id: "run",
      label: t("toolbar.run"),
      hint: "Space",
      group: "run",
      run: () => void s.run(s.nodes.map((n) => n.id)),
    },
    { id: "guide", label: t("guide.title"), hint: "Ctrl+L", group: "guide", run: openGuide },
    {
      id: "dock",
      label: t("dock.toggle"),
      hint: "Ctrl+J",
      group: "view",
      run: () => useDock.getState().toggle(),
    },
    {
      id: "issues",
      label: t("dock.tabs.issues"),
      group: "view",
      run: () => useDock.getState().show("issues"),
    },
    { id: "ai", label: t("ai.title"), group: "guide", run: () => setAiSettings(true) },
    { id: "report", label: t("export.createReport"), group: "share", run: () => setExportTab("report") },
    { id: "code", label: t("export.createCode"), group: "share", run: () => setExportTab("code") },
    { id: "story", label: t("story.tab"), group: "share", run: () => setStudio("story") },
    { id: "dashboard", label: t("dashboard.tab"), group: "share", run: () => setStudio("dashboard") },
    {
      id: "history",
      label: t("history.title"),
      group: "view",
      run: () => useDock.getState().show("history"),
    },
    { id: "discoveries", label: t("discoveries.title"), group: "view", run: () => setDiscoveriesOpen(true) },
    { id: "summary", label: t("summary.title"), group: "view", run: () => setSummaryOpen(true) },
    { id: "academy", label: t("academy.title"), group: "view", run: () => setAcademyOpen(true) },
    { id: "research", label: t("research.title"), group: "view", run: () => setResearchOpen(true) },
    ...(studyModeEnabled()
      ? [{ id: "study", label: t("study.title"), group: "view", run: () => setStudyOpen(true) }]
      : []),
    { id: "theme", label: t("toolbar.theme"), group: "view", run: toggleTheme },
    { id: "classic", label: t("classic.toggle"), group: "view", run: toggleClassic },
    {
      id: "shortcuts",
      label: t("toolbar.shortcuts"),
      hint: "?",
      group: "view",
      run: () => setShowShortcuts(true),
    },
    { id: "updates", label: t("updates.check"), group: "view", run: () => setUpdates({}) },
    ...LANGUAGES.map((l) => ({
      id: `lang:${l.code}`,
      label: `${t("toolbar.language")}: ${l.label}`,
      group: "view",
      run: () => void i18n.changeLanguage(l.code),
    })),
  ];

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

  // local usage log (off by default): counts runs, errors and the time to the first result
  useEffect(() => watchTelemetry(), []);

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
        void st.run(st.nodes.map((n) => n.id));
      } else if (mod && e.key.toLowerCase() === "j") {
        e.preventDefault();
        useDock.getState().toggle();
      } else if (mod && e.key.toLowerCase() === "l") {
        e.preventDefault();
        useDock.getState().focusAssistant();
      } else if (mod && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette({ mode: "all" });
      } else if (e.key === "/" && !typing) {
        e.preventDefault();
        setPalette({ mode: "add" });
      } else if (e.key === "?" && !typing) {
        setShowShortcuts((v) => !v);
      } else if (e.key === "Escape") {
        setShowShortcuts(false);
        setPalette(null);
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
      <header className="surface flex h-12 shrink-0 items-center gap-2 overflow-x-auto overflow-y-hidden border-b border-base px-3 [&>*]:shrink-0">
        <img src="/logo.svg" alt="" className="h-6 w-6" />
        <h1 className="me-2 hidden whitespace-nowrap font-semibold sm:block">{t("app.name")}</h1>
        <div className="h-6 w-px bg-[var(--border)]" />
        <button
          type="button"
          className="btn !px-2"
          onClick={() => s.newProject()}
          title={t("toolbar.new")}
          aria-label={t("toolbar.new")}
        >
          <FilePlus2 size={15} aria-hidden />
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
          className="btn !px-2"
          onClick={() => void openProject()}
          title={t("toolbar.openProject")}
          aria-label={t("toolbar.openProject")}
        >
          <FolderOpen size={15} aria-hidden />
        </button>
        <button
          type="button"
          className="btn !px-2"
          onClick={() => void saveProject()}
          title={`${t("toolbar.save")} (Ctrl+S)`}
          aria-label={t("toolbar.save")}
        >
          <Save size={15} aria-hidden />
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
          onClick={() => void s.run(s.nodes.map((n) => n.id))}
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
        <button
          type="button"
          className={`btn ${guideOpen ? "btn-primary" : ""}`}
          onClick={() => (guideOpen ? dock.setOpen(false) : openGuide())}
          aria-pressed={guideOpen}
          title={`${t("guide.title")} (Ctrl+L)`}
          data-testid="guide-toggle"
        >
          <Sparkles size={15} aria-hidden />
          <span className="hidden md:inline">{t("guide.title")}</span>
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => setExportTab("report")}
          disabled={!s.nodes.length}
          data-testid="share"
        >
          <Share2 size={15} aria-hidden />
          <span className="hidden md:inline">{t("export.share")}</span>
        </button>
        <MoreMenu
          items={[
            { kind: "heading", id: "h-tools", label: t("toolbar.groups.tools") },
            {
              kind: "action",
              id: "story",
              label: t("story.studio"),
              icon: <BookOpenText size={15} />,
              run: () => setStudio("story"),
              disabled: !s.nodes.length,
              testid: "story-open",
            },
            {
              kind: "action",
              id: "discoveries",
              label: t("discoveries.title"),
              icon: <Lightbulb size={15} />,
              run: () => setDiscoveriesOpen((v) => !v),
              pressed: discoveriesOpen,
              testid: "discoveries-toggle",
            },
            {
              kind: "action",
              id: "history",
              label: t("history.title"),
              icon: <History size={15} />,
              run: () => (historyOpen ? dock.setOpen(false) : dock.show("history")),
              pressed: historyOpen,
            },
            {
              kind: "action",
              id: "academy",
              label: t("academy.title"),
              icon: <GraduationCap size={15} />,
              run: () => setAcademyOpen(true),
              testid: "academy-open",
            },
            {
              kind: "action",
              id: "ai",
              label: t("ai.title"),
              icon: <Settings2 size={15} />,
              run: () => setAiSettings(true),
            },
            { kind: "heading", id: "h-view", label: t("toolbar.groups.view") },
            {
              kind: "custom",
              id: "run-policy",
              node: (
                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted">{t("runPolicy.label")}</span>
                  <RunPolicySwitch />
                </div>
              ),
            },
            {
              kind: "custom",
              id: "density",
              node: (
                <label className="flex items-center justify-between gap-2">
                  <span className="text-muted">{t("node.density")}</span>
                  <select
                    className="input !w-auto text-xs"
                    value={(s.ui.nodeDensity as string) ?? "standard"}
                    onChange={(e) => s.setUi({ nodeDensity: e.target.value })}
                    data-testid="node-density"
                  >
                    {(["compact", "standard", "expanded"] as const).map((d) => (
                      <option key={d} value={d}>
                        {t(`node.densities.${d}`)}
                      </option>
                    ))}
                  </select>
                </label>
              ),
            },
            {
              kind: "custom",
              id: "language",
              node: (
                <label className="flex items-center justify-between gap-2">
                  <span className="text-muted">{t("toolbar.language")}</span>
                  <select
                    className="input !w-auto text-xs"
                    value={i18n.language}
                    onChange={(e) => void i18n.changeLanguage(e.target.value)}
                    data-testid="language"
                  >
                    {LANGUAGES.map((l) => (
                      <option key={l.code} value={l.code}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                </label>
              ),
            },
            {
              kind: "action",
              id: "theme",
              label: t("toolbar.theme"),
              icon: dark ? <Sun size={15} /> : <Moon size={15} />,
              run: toggleTheme,
            },
            {
              kind: "action",
              id: "classic",
              label: t("classic.toggle"),
              icon: <Menu size={15} />,
              run: toggleClassic,
              pressed: classic,
              testid: "classic-toggle",
            },
            { kind: "heading", id: "h-help", label: t("toolbar.groups.help") },
            {
              kind: "action",
              id: "shortcuts",
              label: t("toolbar.shortcuts"),
              icon: <Keyboard size={15} />,
              run: () => setShowShortcuts(true),
              hint: "?",
            },
            {
              kind: "action",
              id: "updates",
              label: t("updates.check"),
              icon: <RefreshCw size={15} />,
              run: () => setUpdates({}),
            },
          ]}
        />
      </header>
      {updateNotice && (
        <div
          className="surface flex items-center gap-3 border-b border-base px-3 py-1.5 text-sm"
          role="status"
          data-testid="update-notice"
        >
          <span className="flex-1">{t("updates.notice", { version: updateNotice.version })}</span>
          <button
            type="button"
            className="btn !py-1 text-xs"
            onClick={() => {
              setUpdates({ initial: updateNotice });
              setUpdateNotice(null);
            }}
          >
            {t("updates.see")}
          </button>
          <button
            type="button"
            className="btn !px-2 !py-1"
            onClick={() => setUpdateNotice(null)}
            aria-label={t("shortcuts.close")}
          >
            <X size={13} aria-hidden />
          </button>
        </div>
      )}
      {classic && <ClassicMenu />}

      <JourneyBar onStep={onStep} onSummary={() => setSummaryOpen(true)} />

      <main className="flex min-h-0 flex-1">
        <Palette />
        <div className="flex min-w-0 flex-1 flex-col">
          <section className="relative min-h-0 min-w-0 flex-1">
            <ReactFlowProvider>
              <Canvas dark={dark} />
            </ReactFlowProvider>
            <MissionBar />
            {showHome && (
              <Home
                onOpen={() => void openData()}
                onSample={trySample}
                onTemplate={(id) => void openTemplate(id)}
                onContinue={(saved) => useWorkflow.getState().loadProject(sessionAsProject(saved), null)}
                onRecent={(r) => void openProjectFile(r.path)}
                onAcademy={() => setAcademyOpen(true)}
              />
            )}
            {dragging && (
              <div className="pointer-events-none absolute inset-3 z-20 flex items-center justify-center rounded-2xl border-4 border-dashed border-[var(--color-accent)] bg-[var(--color-accent-soft)]/70">
                <Upload size={40} className="text-[var(--color-accent-text)]" aria-hidden />
              </div>
            )}
          </section>
          <Dock
            dark={dark}
            assistant={
              <Assistant onSettings={() => setAiSettings(true)} onReport={() => setExportTab("report")} />
            }
            onExport={() => setExportTab("report")}
          />
        </div>
        <Inspector dark={dark} />
        <CodeInspector dark={dark} />
        {discoveriesOpen && <DiscoveriesPanel onClose={() => setDiscoveriesOpen(false)} />}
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
        {s.runError && <span className="text-[var(--color-err-text)]">· {s.runError}</span>}
      </footer>

      <div
        className="pointer-events-none fixed start-1/2 top-[6.25rem] z-50 flex -translate-x-1/2 flex-col items-center gap-2 rtl:translate-x-1/2"
        aria-live="polite"
      >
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
                className="font-semibold text-[var(--color-accent-text)]"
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

      {palette && (
        <CommandPalette
          mode={palette.mode}
          initialQuery={palette.query}
          commands={commands}
          onClose={() => setPalette(null)}
        />
      )}
      {aiSettings && (
        <AISettings
          onClose={() => setAiSettings(false)}
          onStudy={() => {
            setStudyMode(true);
            setAiSettings(false);
            setStudyOpen(true);
          }}
        />
      )}
      {updates && <UpdatesDialog initial={updates.initial} onClose={() => setUpdates(null)} />}
      {exportTab && <ExportDialog initialTab={exportTab} onClose={() => setExportTab(null)} />}
      {wizard && <Wizard onDone={() => setWizard(false)} />}
      <Celebration />
      {saveTemplate && <SaveTemplateDialog onClose={() => setSaveTemplate(false)} />}
      {academyOpen && <Academy onClose={() => setAcademyOpen(false)} />}
      {studyOpen && <StudyMode onClose={() => setStudyOpen(false)} />}
      {researchOpen && <ResearchPanel onClose={() => setResearchOpen(false)} />}
      {studio && <StoryStudio initialTab={studio} onClose={() => setStudio(null)} />}
      {summaryOpen && (
        <SessionSummary
          onClose={() => setSummaryOpen(false)}
          onReport={() => {
            setSummaryOpen(false);
            setExportTab("report");
          }}
          onDiscoveries={() => {
            setSummaryOpen(false);
            setDiscoveriesOpen(true);
          }}
        />
      )}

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
                ["Ctrl+K", "shortcuts.palette"],
                ["/", "shortcuts.addNode"],
                ["Space", "shortcuts.run"],
                ["Ctrl+Z", "shortcuts.undo"],
                ["Ctrl+Y", "shortcuts.redo"],
                ["Ctrl+S", "shortcuts.save"],
                ["Ctrl+O", "shortcuts.open"],
                ["Ctrl+L", "shortcuts.assistant"],
                ["Ctrl+J", "shortcuts.dock"],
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

/** Run policy per project (brief §5.3): automatic re-runs, or heavy nodes wait for ▶. */
function RunPolicySwitch() {
  const { t } = useTranslation();
  const policy = useWorkflow((st) => (st.ui.runPolicy as RunPolicy | undefined) ?? "auto");
  const setUi = useWorkflow((st) => st.setUi);
  return (
    <div
      className="flex overflow-hidden rounded-lg border border-base text-xs"
      role="radiogroup"
      aria-label={t("runPolicy.label")}
    >
      {(["auto", "manual"] as const).map((p) => (
        <button
          key={p}
          type="button"
          role="radio"
          aria-checked={policy === p}
          className={`px-2 py-1 ${policy === p ? "bg-[var(--color-accent-soft)] font-semibold text-[var(--color-accent-text)]" : ""}`}
          title={t(`runPolicy.${p}Hint`)}
          onClick={() => {
            setUi({ runPolicy: p });
            if (p === "auto") useWorkflow.getState().scheduleRun();
          }}
          data-testid={`run-policy-${p}`}
        >
          {t(`runPolicy.${p}`)}
        </button>
      ))}
    </div>
  );
}
