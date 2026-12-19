import { Award, CheckCircle2, Circle, GraduationCap, X } from "lucide-react";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { useAcademy } from "../store/academy";
import { useWorkflow } from "../store/workflow";

/** The active mission's steps, re-checked on the real workflow after every run. */
export function MissionBar() {
  const { t } = useTranslation();
  const { active, status, setStatus, stop, completed } = useAcademy();
  const results = useWorkflow((s) => s.results);
  useEffect(() => {
    if (!active) return;
    const timer = setTimeout(() => {
      void api
        .checkMission(active.id, useWorkflow.getState().toWorkflow())
        .then((r) => setStatus(r.steps))
        .catch(() => undefined);
    }, 300);
    return () => clearTimeout(timer);
  }, [active, results, setStatus]);
  if (!active) return null;
  const done = status.length > 0 && status.every((x) => x === true);
  return (
    <div
      className="surface absolute start-3 top-3 z-10 w-80 rounded-xl border-2 border-[var(--color-accent)] p-3 shadow-lg"
      data-testid="mission-bar"
      role="region"
      aria-label={t("academy.title")}
    >
      <div className="flex items-start gap-2">
        <GraduationCap size={16} className="mt-0.5 shrink-0 text-[var(--color-accent-text)]" aria-hidden />
        <p className="flex-1 text-sm font-semibold" dir="auto">
          {active.title}
        </p>
        <button type="button" onClick={stop} aria-label={t("academy.leave")} title={t("academy.leave")}>
          <X size={14} aria-hidden />
        </button>
      </div>
      <ol className="mt-2 space-y-1 text-xs" aria-live="polite">
        {active.steps.map((s, i) => (
          <li key={i} className="flex items-start gap-1.5">
            {status[i] ? (
              <CheckCircle2
                size={14}
                className="shrink-0 text-[var(--color-ok-text)]"
                aria-label={t("academy.done")}
              />
            ) : (
              <Circle size={14} className="shrink-0 text-muted" aria-hidden />
            )}
            <span dir="auto">{s.text}</span>
          </li>
        ))}
      </ol>
      {done && completed[active.id] && (
        <div className="mt-3 rounded-lg bg-[var(--color-accent-soft)] p-2 text-xs" data-testid="mission-done">
          <p className="flex items-center gap-1 font-semibold">
            <Award size={14} className="text-[var(--color-warn-text)]" aria-hidden /> {t("academy.complete")}
          </p>
          <p className="mt-1" dir="auto">
            {active.takeaway}
          </p>
        </div>
      )}
    </div>
  );
}
