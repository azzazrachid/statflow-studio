import { AlertTriangle, BookOpenText, Download, LayoutDashboard, Link2, X, ZoomIn } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { Audience, ChartWarning, DashboardData, Story, StoryInput } from "../api/types";
import { chartImages, specToPng } from "../lib/charts";
import { downloadText, isTauri, pickSaveAs } from "../lib/platform";
import { useWorkflow } from "../store/workflow";
import { ChartView } from "./ResultView";

const AUDIENCES: Audience[] = ["teacher", "manager", "executive", "public"];
const DEFAULT_STORY: StoryInput = {
  audience: "manager",
  title: "",
  context: "",
  question: "",
  action: "",
  main: null,
  footer: true,
};

interface DashboardUi {
  kpis: string[] | null;
  charts: string[] | null;
  zoom: string[];
  footer: boolean;
}

/** Story Mode and Dashboard Builder (§7.1.8–10, ADR 0020). Every sentence and tile links to its step. */
export function StoryStudio({
  initialTab,
  onClose,
}: {
  initialTab: "story" | "dashboard";
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const [tab, setTab] = useState(initialTab);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("story.studio")}
        className="surface flex h-[90vh] w-[76rem] max-w-[96vw] flex-col overflow-hidden rounded-2xl shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="story-studio"
      >
        <header className="flex items-center gap-2 border-b border-base px-5 py-3">
          <div className="flex gap-1" role="tablist">
            <TabButton active={tab === "story"} onClick={() => setTab("story")} testid="tab-story">
              <BookOpenText size={15} aria-hidden /> {t("story.tab")}
            </TabButton>
            <TabButton
              active={tab === "dashboard"}
              onClick={() => setTab("dashboard")}
              testid="tab-dashboard"
            >
              <LayoutDashboard size={15} aria-hidden /> {t("dashboard.tab")}
            </TabButton>
          </div>
          <span className="ms-2 rounded-full bg-[var(--surface-3)] px-2 py-0.5 text-[11px] text-muted">
            {t("story.preview")}
          </span>
          <button
            type="button"
            className="btn ms-auto !px-2"
            onClick={onClose}
            aria-label={t("shortcuts.close")}
          >
            <X size={14} aria-hidden />
          </button>
        </header>
        {tab === "story" ? <StoryTab onClose={onClose} /> : <DashboardTab />}
      </div>
    </div>
  );
}

function TabButton(props: {
  active: boolean;
  onClick: () => void;
  testid: string;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={props.active}
      data-testid={props.testid}
      onClick={props.onClick}
      className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-sm ${props.active ? "bg-[var(--color-accent-soft)] font-semibold text-[var(--color-accent-text)]" : "text-muted"}`}
    >
      {props.children}
    </button>
  );
}

async function saveHtml(
  filename: string,
  label: string,
  send: (path?: string) => Promise<{ filename: string; content?: string; path?: string }>,
): Promise<string | null> {
  const path = isTauri() ? await pickSaveAs(filename, label, ["html"]) : null;
  if (isTauri() && !path) return null;
  const res = await send(path ?? undefined);
  if (res.content !== undefined) downloadText(res.filename, res.content, "text/html");
  return res.path ?? res.filename;
}

function StoryTab({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const saved = useWorkflow((s) => s.ui.story) as Partial<StoryInput> | undefined;
  const results = useWorkflow((s) => s.results);
  const nodes = useWorkflow((s) => s.nodes);
  const [input, setInput] = useState<StoryInput>({ ...DEFAULT_STORY, ...saved });
  const [story, setStory] = useState<Story | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      useWorkflow.getState().setUi({ story: input });
      void api
        .story({ workflow: useWorkflow.getState().toWorkflow(), language: i18n.language, ...input })
        .then(setStory)
        .catch((e) => setMsg(e instanceof ApiError ? e.message : String(e)));
    }, 400);
    return () => clearTimeout(timer);
  }, [input, results, i18n.language]);

  const set = (patch: Partial<StoryInput>) => setInput((s) => ({ ...s, ...patch }));
  const labelOf = (id: string) => {
    const n = nodes.find((x) => x.id === id);
    return n ? (useWorkflow.getState().manifests[n.data.type]?.name ?? n.data.type) : id;
  };
  const exportHtml = async () => {
    if (!story) return;
    setBusy(true);
    setMsg(null);
    try {
      const all = await chartImages(
        Object.fromEntries(story.charts.map((id) => [id, results[id]]).filter(([, r]) => r)),
      );
      const titles = Object.fromEntries(story.charts.map((id) => [id, labelOf(id)]));
      const where = await saveHtml(`${story.title || "story"}.html`, "HTML", (path) =>
        api.storyHtml({
          workflow: useWorkflow.getState().toWorkflow(),
          language: i18n.language,
          ...input,
          charts: all,
          chart_titles: titles,
          ...(path ? { path } : {}),
        }),
      );
      if (where) {
        useWorkflow.getState().setJourney({ shared: true });
        setMsg(t("export.done", { name: where }));
      }
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-0 flex-1">
      <form
        className="w-80 shrink-0 space-y-3 overflow-auto border-e border-base p-4 text-sm"
        onSubmit={(e) => e.preventDefault()}
      >
        <fieldset>
          <legend className="mb-1 font-semibold">{t("story.audience")}</legend>
          <div className="grid grid-cols-2 gap-1" role="radiogroup">
            {AUDIENCES.map((a) => (
              <button
                key={a}
                type="button"
                role="radio"
                aria-checked={input.audience === a}
                data-testid={`audience-${a}`}
                onClick={() => set({ audience: a })}
                className={`rounded-lg border px-2 py-1.5 ${input.audience === a ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] font-semibold" : "border-base"}`}
              >
                {t(`story.audiences.${a}`)}
              </button>
            ))}
          </div>
          <p className="mt-1 text-xs text-muted">{t(`story.audienceHelp.${input.audience}`)}</p>
        </fieldset>
        <label className="block">
          <span className="font-semibold">{t("story.titleLabel")}</span>
          <input
            className="input mt-1 w-full"
            value={input.title}
            onChange={(e) => set({ title: e.target.value })}
            dir="auto"
          />
        </label>
        {story && story.candidates.length > 1 && (
          <label className="block">
            <span className="font-semibold">{t("story.main")}</span>
            <select
              className="input mt-1 w-full"
              value={story.main ?? ""}
              onChange={(e) => set({ main: e.target.value })}
              data-testid="story-main"
            >
              {story.candidates.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title}
                </option>
              ))}
            </select>
          </label>
        )}
        {(["context", "question", "action"] as const).map((k) => (
          <label key={k} className="block">
            <span className="font-semibold">{t(`story.inputs.${k}`)}</span>
            <textarea
              className="input mt-1 w-full"
              rows={k === "question" ? 2 : 3}
              value={input[k]}
              placeholder={t(`story.placeholders.${k}`)}
              onChange={(e) => set({ [k]: e.target.value })}
              data-testid={`story-${k}`}
              dir="auto"
            />
          </label>
        ))}
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={input.footer} onChange={(e) => set({ footer: e.target.checked })} />
          {t("story.footer")}
        </label>
        <button
          type="button"
          className="btn btn-primary w-full justify-center"
          disabled={!story?.main || busy}
          onClick={() => void exportHtml()}
          data-testid="story-export"
        >
          <Download size={15} aria-hidden /> {t("story.export")}
        </button>
        {msg && (
          <p className="text-xs" role="status">
            {msg}
          </p>
        )}
      </form>
      <article className="flex-1 overflow-auto p-8" data-testid="story-preview" dir="auto">
        {story && (
          <>
            <h2 className="text-2xl font-semibold">{story.title}</h2>
            {story.sections
              .filter((s) => s.sentences.length)
              .map((sec) => (
                <section key={sec.id} className="mt-5" data-testid={`story-section-${sec.id}`}>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-accent-text)]">
                    {sec.title}
                  </h3>
                  <p
                    className={`mt-1 leading-relaxed ${sec.id === "finding" ? "text-lg font-semibold" : ""}`}
                  >
                    {sec.sentences.map((s, i) => (
                      <span key={i}>
                        {s.node ? (
                          <button
                            type="button"
                            className={`rounded text-start decoration-dotted underline-offset-4 hover:underline ${s.suggested ? "italic text-muted" : ""}`}
                            title={t("story.from", { step: labelOf(s.node) })}
                            onClick={() => {
                              useWorkflow.getState().select(s.node);
                              onClose();
                            }}
                          >
                            {s.text}
                          </button>
                        ) : (
                          <span>{s.text}</span>
                        )}{" "}
                      </span>
                    ))}
                  </p>
                  {sec.id === "evidence" &&
                    story.charts.map((id) => {
                      const spec = Object.values(results[id]?.outputs ?? {}).find((p) => p.kind === "chart");
                      return spec && spec.kind === "chart" ? (
                        <div key={id} className="mt-3 max-w-xl">
                          <ChartView
                            spec={spec.spec}
                            dark={document.documentElement.classList.contains("dark")}
                          />
                        </div>
                      ) : null;
                    })}
                </section>
              ))}
            <p className="mt-8 flex items-center gap-1 text-xs text-muted">
              <Link2 size={12} aria-hidden /> {t("story.linked")}
            </p>
          </>
        )}
      </article>
    </div>
  );
}

function zoomed(spec: Record<string, unknown>): Record<string, unknown> {
  const copy = JSON.parse(JSON.stringify(spec)) as Record<string, unknown>;
  const visit = (layer: Record<string, unknown>) => {
    const y = (layer.encoding as Record<string, Record<string, unknown>> | undefined)?.y;
    if (y && y.type === "quantitative") y.scale = { ...((y.scale as object) ?? {}), zero: false };
    for (const sub of (layer.layer as Record<string, unknown>[] | undefined) ?? []) visit(sub);
  };
  visit(copy);
  return copy;
}

function DashboardTab() {
  const { t, i18n } = useTranslation();
  const results = useWorkflow((s) => s.results);
  const title = useWorkflow((s) => s.title);
  const saved = useWorkflow((s) => s.ui.dashboard) as Partial<DashboardUi> | undefined;
  const [ui, setUi] = useState<DashboardUi>({ kpis: null, charts: null, zoom: [], footer: true, ...saved });
  const [data, setData] = useState<DashboardData | null>(null);
  const [extra, setExtra] = useState<Record<string, ChartWarning[]>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void api
      .dashboard(useWorkflow.getState().toWorkflow(), i18n.language)
      .then(setData)
      .catch((e) => setMsg(e instanceof ApiError ? e.message : String(e)));
  }, [results, i18n.language]);
  useEffect(() => useWorkflow.getState().setUi({ dashboard: ui }), [ui]);

  const kpiOn = useMemo(
    () => new Set(ui.kpis ?? data?.kpis.slice(0, 4).map((k) => k.id) ?? []),
    [ui.kpis, data],
  );
  const chartOn = useMemo(() => new Set(ui.charts ?? data?.charts.map((c) => c.id) ?? []), [ui.charts, data]);
  const specOf = (c: DashboardData["charts"][number]) => (ui.zoom.includes(c.id) ? zoomed(c.spec) : c.spec);

  useEffect(() => {
    if (!data) return;
    for (const c of data.charts.filter((x) => ui.zoom.includes(x.id))) {
      void api
        .chartWarnings(zoomed(c.spec), i18n.language)
        .then((w) => setExtra((e) => ({ ...e, [c.id]: w })));
    }
  }, [data, ui.zoom, i18n.language]);

  const toggle = (key: "kpis" | "charts", id: string, on: Set<string>) => {
    const next = new Set(on);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setUi((u) => ({ ...u, [key]: [...next] }));
  };
  const exportHtml = async () => {
    if (!data) return;
    setBusy(true);
    setMsg(null);
    try {
      const images: Record<string, string> = {};
      for (const c of data.charts.filter((x) => chartOn.has(x.id))) images[c.id] = await specToPng(specOf(c));
      const where = await saveHtml(`${title} dashboard.html`, "HTML", (path) =>
        api.dashboardHtml({
          workflow: useWorkflow.getState().toWorkflow(),
          language: i18n.language,
          title,
          kpis: [...kpiOn],
          charts: [...chartOn],
          images,
          footer: ui.footer,
          ...(path ? { path } : {}),
        }),
      );
      if (where) {
        useWorkflow.getState().setJourney({ shared: true });
        setMsg(t("export.done", { name: where }));
      }
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  if (!data) return <p className="p-6 text-sm text-muted">{t("guide.thinking")}</p>;
  return (
    <div className="flex-1 overflow-auto p-5" data-testid="dashboard">
      <div className="mb-3 flex items-center gap-3">
        <p className="text-sm text-muted">{t("dashboard.help")}</p>
        <label className="ms-auto flex items-center gap-2 text-xs">
          <input
            type="checkbox"
            checked={ui.footer}
            onChange={(e) => setUi((u) => ({ ...u, footer: e.target.checked }))}
          />
          {t("story.footer")}
        </label>
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy}
          onClick={() => void exportHtml()}
          data-testid="dashboard-export"
        >
          <Download size={15} aria-hidden /> {t("dashboard.export")}
        </button>
      </div>
      {msg && (
        <p className="mb-2 text-xs" role="status">
          {msg}
        </p>
      )}
      {data.kpis.length === 0 && data.charts.length === 0 && (
        <p className="text-sm text-muted">{t("dashboard.empty")}</p>
      )}
      <h3 className="text-xs font-semibold uppercase tracking-wider text-muted">{t("dashboard.kpis")}</h3>
      <div className="mt-2 grid grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] gap-2">
        {data.kpis.map((k) => (
          <label
            key={k.id}
            className={`cursor-pointer rounded-xl border p-3 ${kpiOn.has(k.id) ? "border-[var(--color-accent)]" : "border-base opacity-60"}`}
            data-testid={`kpi-${k.id}`}
          >
            <input
              type="checkbox"
              className="float-end"
              checked={kpiOn.has(k.id)}
              onChange={() => toggle("kpis", k.id, kpiOn)}
            />
            <div className="text-2xl font-semibold tabular-nums">{k.value}</div>
            <div className="text-sm" dir="auto">
              {k.label}
            </div>
            <div className="text-xs text-muted">{k.note}</div>
          </label>
        ))}
      </div>
      <h3 className="mt-5 text-xs font-semibold uppercase tracking-wider text-muted">
        {t("dashboard.charts")}
      </h3>
      <div className="mt-2 grid grid-cols-[repeat(auto-fill,minmax(24rem,1fr))] gap-3">
        {data.charts.map((c) => {
          const warnings = ui.zoom.includes(c.id) ? (extra[c.id] ?? c.warnings) : c.warnings;
          return (
            <figure
              key={c.id}
              className={`rounded-xl border p-3 ${chartOn.has(c.id) ? "border-base" : "border-base opacity-50"}`}
              data-testid={`dash-chart-${c.id}`}
            >
              <div className="mb-1 flex items-center gap-2 text-xs">
                <label className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={chartOn.has(c.id)}
                    onChange={() => toggle("charts", c.id, chartOn)}
                  />
                  {t("dashboard.include")}
                </label>
                <button
                  type="button"
                  className={`ms-auto flex items-center gap-1 rounded px-1.5 py-0.5 ${ui.zoom.includes(c.id) ? "bg-[var(--surface-3)]" : ""}`}
                  aria-pressed={ui.zoom.includes(c.id)}
                  onClick={() =>
                    setUi((u) => ({
                      ...u,
                      zoom: u.zoom.includes(c.id) ? u.zoom.filter((z) => z !== c.id) : [...u.zoom, c.id],
                    }))
                  }
                  data-testid={`zoom-${c.id}`}
                >
                  <ZoomIn size={12} aria-hidden /> {t("dashboard.zoom")}
                </button>
              </div>
              <ChartView
                spec={specOf(c)}
                dark={document.documentElement.classList.contains("dark")}
                tools={false}
              />
              <figcaption className="mt-1 text-xs text-muted">
                {c.title}
                {c.n !== null && ` · n = ${c.n}`}
              </figcaption>
              {warnings.map((w) => (
                <p
                  key={w.id}
                  className="mt-2 flex items-start gap-1.5 rounded-lg bg-[color-mix(in_srgb,var(--color-warn)_15%,transparent)] p-2 text-xs"
                  role="note"
                  data-testid={`warn-${w.id}`}
                >
                  <AlertTriangle
                    size={13}
                    className="mt-0.5 shrink-0 text-[var(--color-warn-text)]"
                    aria-hidden
                  />{" "}
                  {w.message}
                </p>
              ))}
            </figure>
          );
        })}
      </div>
    </div>
  );
}
