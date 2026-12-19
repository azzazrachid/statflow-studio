import { Clock, Database, FolderOpen, LayoutTemplate, Loader2, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { TemplateInfo } from "../api/types";
import { lastSession, recents, type RecentProject, type SavedSession } from "../lib/session";

/** Home (simplicity contract §5.1): three big choices and "Continue where you left off". */
export function Home(props: {
  onOpen: () => void;
  onSample: () => void;
  onTemplate: (id: string) => void;
  onContinue: (s: SavedSession) => void;
  onRecent: (r: RecentProject) => void;
}) {
  const { t, i18n } = useTranslation();
  const [templates, setTemplates] = useState<TemplateInfo[] | null>(null);
  const [showTemplates, setShowTemplates] = useState(false);
  const session = lastSession();
  const recent = recents();
  useEffect(() => {
    if (showTemplates && !templates)
      void api
        .templates()
        .then(setTemplates)
        .catch(() => setTemplates([]));
  }, [showTemplates, templates]);
  const when = (at: number) =>
    new Date(at).toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" });

  return (
    <div className="absolute inset-0 z-10 flex items-center justify-center overflow-auto bg-[var(--surface-2)]/95 p-6">
      <div className="w-full max-w-3xl text-center">
        <p className="mb-1 text-sm text-muted">{t("app.tagline")}</p>
        <h2 className="mb-6 text-2xl font-semibold">{t("home.title")}</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <HomeCard
            icon={<Database size={28} />}
            title={t("home.open")}
            hint={t("home.openHint")}
            onClick={props.onOpen}
            testid="home-open"
          />
          <HomeCard
            icon={<Sparkles size={28} />}
            title={t("home.sample")}
            hint={t("home.sampleHint")}
            onClick={props.onSample}
            primary
            testid="home-sample"
          />
          <HomeCard
            icon={<LayoutTemplate size={28} />}
            title={t("home.template")}
            hint={t("home.templateHint")}
            onClick={() => setShowTemplates((v) => !v)}
            testid="home-template"
          />
        </div>

        {showTemplates && (
          <div className="mt-4 grid gap-2 text-start sm:grid-cols-3" data-testid="template-list">
            {!templates && <Loader2 className="animate-spin" aria-hidden />}
            {templates?.map((tp) => (
              <button
                key={tp.id}
                type="button"
                className="surface rounded-xl border border-base p-3 text-start transition hover:border-[var(--color-accent)]"
                onClick={() => props.onTemplate(tp.id)}
                data-testid={`template-${tp.id}`}
              >
                <span className="block text-sm font-semibold">
                  {t(`templates.${tp.id}.title`, { defaultValue: tp.title })}
                </span>
                <span className="mt-1 block text-xs text-muted">
                  {t(`templates.${tp.id}.description`, { defaultValue: tp.description })}
                </span>
              </button>
            ))}
          </div>
        )}

        {(session || recent.length > 0) && (
          <section className="mt-6 text-start" aria-label={t("home.continue")}>
            <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
              <Clock size={13} aria-hidden /> {t("home.continue")}
            </h3>
            <ul className="space-y-1">
              {session && (
                <li>
                  <button
                    type="button"
                    className="surface flex w-full items-center gap-3 rounded-lg border border-base px-3 py-2 text-sm hover:border-[var(--color-accent)]"
                    onClick={() => props.onContinue(session)}
                    data-testid="home-continue"
                  >
                    <span className="flex-1 truncate" dir="auto">
                      {t("home.lastSession", { title: session.title, count: session.workflow.nodes.length })}
                    </span>
                    <span className="text-xs text-muted">{when(session.at)}</span>
                  </button>
                </li>
              )}
              {recent.map((r) => (
                <li key={r.path}>
                  <button
                    type="button"
                    className="surface flex w-full items-center gap-3 rounded-lg border border-base px-3 py-2 text-sm hover:border-[var(--color-accent)]"
                    onClick={() => props.onRecent(r)}
                  >
                    <FolderOpen size={14} className="text-muted" aria-hidden />
                    <span className="flex-1 truncate" dir="auto" title={r.path}>
                      {r.title}
                    </span>
                    <span className="text-xs text-muted">{when(r.at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        <p className="mt-6 text-xs text-muted">{t("home.drop")}</p>
      </div>
    </div>
  );
}

function HomeCard(props: {
  icon: React.ReactNode;
  title: string;
  hint: string;
  onClick?: () => void;
  primary?: boolean;
  testid: string;
}) {
  return (
    <button
      type="button"
      onClick={props.onClick}
      data-testid={props.testid}
      className={`surface flex min-h-40 flex-col items-center justify-center gap-2 rounded-2xl border-2 p-5 text-center shadow-sm transition hover:-translate-y-0.5 hover:shadow-md ${
        props.primary ? "border-[var(--color-accent)]" : "border-base"
      }`}
    >
      <span className="text-[var(--color-accent)]">{props.icon}</span>
      <span className="text-base font-semibold">{props.title}</span>
      <span className="text-xs text-muted">{props.hint}</span>
    </button>
  );
}
