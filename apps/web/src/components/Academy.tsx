import { Award, CheckCircle2, Circle, GraduationCap, Play, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { Concept, Mission } from "../api/types";
import { learningDays, mastery, useAcademy } from "../store/academy";
import { useWorkflow } from "../store/workflow";
import { useGlossary } from "./Glossary";
import { TeachMe } from "./TeachMe";

const CONCEPTS: Concept[] = [
  "descriptives",
  "visualization",
  "comparison",
  "association",
  "regression",
  "reliability",
  "reproducibility",
];
const READER: Record<string, string> = { "sample://survey.csv": "survey.read_survey" };

/** StatFlow Academy (§6.2): 20 five-minute missions; badges earned by doing. */
export function Academy({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const [missions, setMissions] = useState<Mission[]>([]);
  const [tab, setTab] = useState<"missions" | "glossary">("missions");
  const [selected, setSelected] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const { completed, streaks, setStreaks, start } = useAcademy();
  const glossary = useGlossary();
  useEffect(() => {
    void api.missions(i18n.language).then((ms) => {
      setMissions(ms);
      setSelected((sel) => sel ?? ms.find((m) => !completed[m.id])?.id ?? ms[0]?.id ?? null);
    });
  }, [i18n.language, completed]);
  const levels = useMemo(() => mastery(missions, completed), [missions, completed]);
  const m = missions.find((x) => x.id === selected);

  const begin = (mission: Mission) => {
    const st = useWorkflow.getState();
    st.loadProject(
      {
        format: "statflow-project",
        format_version: 1,
        title: `${t("academy.title")} — ${mission.title}`,
        workflow: {
          nodes: [
            {
              id: "read",
              type: READER[mission.dataset] ?? "io.read_csv",
              params: { path: mission.dataset },
              position: { x: 80, y: 120 },
            },
          ],
          edges: [],
        },
        result_hashes: {},
        ui: { academy: mission.id },
      },
      null,
    );
    start(mission);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("academy.title")}
        className="surface flex h-[85vh] w-[64rem] max-w-[95vw] flex-col overflow-hidden rounded-2xl shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="academy"
      >
        <header className="flex items-center gap-3 border-b border-base px-5 py-3">
          <GraduationCap size={20} className="text-[var(--color-accent-text)]" aria-hidden />
          <h2 className="text-lg font-semibold">{t("academy.title")}</h2>
          <div className="ms-4 flex gap-1" role="tablist">
            {(["missions", "glossary"] as const).map((k) => (
              <button
                key={k}
                role="tab"
                aria-selected={tab === k}
                className={`rounded-full px-3 py-1 text-sm ${tab === k ? "bg-[var(--color-accent-soft)] font-semibold text-[var(--color-accent-text)]" : "text-muted"}`}
                onClick={() => setTab(k)}
              >
                {t(`academy.tabs.${k}`)}
              </button>
            ))}
          </div>
          <label className="ms-auto flex items-center gap-2 text-xs text-muted">
            <input type="checkbox" checked={streaks} onChange={(e) => setStreaks(e.target.checked)} />
            {t("academy.streaks")}
          </label>
          {streaks && (
            <span
              className="rounded-full bg-[var(--surface-3)] px-2 py-0.5 text-xs"
              data-testid="learning-days"
            >
              {t("academy.days", { count: learningDays(completed) })}
            </span>
          )}
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </header>

        {tab === "glossary" ? (
          <div className="flex-1 overflow-auto p-5">
            <input
              className="input mb-3 max-w-sm"
              placeholder={t("academy.searchGlossary")}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
              {glossary
                .filter((g) => (g.term + g.definition).toLowerCase().includes(query.toLowerCase()))
                .map((g) => (
                  <div key={g.term}>
                    <dt className="text-sm font-semibold">{g.term}</dt>
                    <dd className="text-sm text-muted" dir="auto">
                      {g.definition}
                    </dd>
                  </div>
                ))}
            </dl>
          </div>
        ) : (
          <div className="flex min-h-0 flex-1">
            <nav
              className="w-72 shrink-0 overflow-auto border-e border-base p-3"
              aria-label={t("academy.tabs.missions")}
            >
              {CONCEPTS.map((c) => {
                const [done, total] = levels[c] ?? [0, 0];
                return (
                  <section key={c} className="mb-3">
                    <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                      {done === total && total > 0 && (
                        <Award
                          size={13}
                          className="text-[var(--color-warn-text)]"
                          aria-label={t("academy.badge")}
                        />
                      )}
                      {t(`academy.concepts.${c}`)}
                      <span className="ms-auto tabular-nums" data-testid={`mastery-${c}`}>
                        {done}/{total}
                      </span>
                    </h3>
                    <ul className="mt-1">
                      {missions
                        .filter((x) => x.concept === c)
                        .map((x) => (
                          <li key={x.id}>
                            <button
                              type="button"
                              className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-start text-sm ${x.id === selected ? "bg-[var(--color-accent-soft)]" : "hover:bg-[var(--surface-3)]"}`}
                              onClick={() => setSelected(x.id)}
                              data-testid={`mission-${x.id}`}
                            >
                              {completed[x.id] ? (
                                <CheckCircle2
                                  size={14}
                                  className="shrink-0 text-[var(--color-ok-text)]"
                                  aria-label={t("academy.done")}
                                />
                              ) : (
                                <Circle size={14} className="shrink-0 text-muted" aria-hidden />
                              )}
                              <span dir="auto">{x.title}</span>
                            </button>
                          </li>
                        ))}
                    </ul>
                  </section>
                );
              })}
            </nav>
            {m && (
              <article className="flex-1 overflow-auto p-6">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                  {t(`academy.concepts.${m.concept}`)} · {t("academy.minutes", { count: m.minutes })}
                </p>
                <h3 className="mt-1 text-xl font-semibold" dir="auto">
                  {m.title}
                </h3>
                <TeachMe concept={m.illustration} className="my-4 max-w-sm" />
                <p dir="auto">{m.story}</p>
                <h4 className="mt-4 text-sm font-semibold">{t("academy.steps")}</h4>
                <ol className="mt-1 list-decimal space-y-1 ps-5 text-sm" dir="auto">
                  {m.steps.map((s, i) => (
                    <li key={i}>{s.text}</li>
                  ))}
                </ol>
                <p className="mt-3 text-xs text-muted">{t("academy.byDoing")}</p>
                <button
                  type="button"
                  className="btn btn-primary mt-4"
                  onClick={() => begin(m)}
                  data-testid="mission-start"
                >
                  <Play size={15} aria-hidden /> {completed[m.id] ? t("academy.again") : t("academy.start")}
                </button>
              </article>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
