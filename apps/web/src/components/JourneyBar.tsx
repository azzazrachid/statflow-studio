import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useShallow } from "zustand/react/shallow";
import { useWorkflow } from "../store/workflow";

export const STEPS = ["ask", "connect", "prepare", "explore", "analyse", "interpret", "share"] as const;
export type Step = (typeof STEPS)[number];

/** Which journey steps are done, from what is on the canvas (goal-gradient: progress is always visible). */
export function useJourney(): Record<Step, boolean> {
  return useWorkflow(
    useShallow((s) => {
      const cats = s.nodes.map((n) => [n.id, s.manifests[n.data.type]?.category ?? ""] as const);
      const has = (...c: string[]) => cats.some(([, x]) => c.includes(x));
      const analysed = cats.filter(([, x]) => x === "stats" || x === "survey");
      const interpreted = analysed.some(([id]) =>
        Object.values(s.results[id]?.outputs ?? {}).some((p) => p.kind === "report"),
      );
      return {
        ask: s.question !== "",
        connect: has("io"),
        prepare: has("prep") || s.nodes.some((n) => /survey\.(reverse_items|scale_score)/.test(n.data.type)),
        explore: has("explore", "viz"),
        analyse: analysed.length > 0,
        interpret: interpreted,
        share: s.shared,
      } as Record<Step, boolean>;
    }),
  );
}

export function JourneyBar({ onStep, onSummary }: { onStep: (s: Step) => void; onSummary?: () => void }) {
  const { t } = useTranslation();
  const done = useJourney();
  const current = STEPS.find((k) => !done[k]);
  const count = STEPS.filter((k) => done[k]).length;
  return (
    <nav
      aria-label={t("journey.label")}
      className="surface flex h-10 shrink-0 items-center gap-1 overflow-x-auto border-b border-base px-3"
      data-testid="journey"
    >
      <span className="me-2 text-[11px] font-semibold text-muted" aria-live="polite">
        {t("journey.progress", { count, total: STEPS.length })}
      </span>
      <ol className="flex items-center gap-1">
        {STEPS.map((k, i) => (
          <li key={k} className="flex items-center gap-1">
            {i > 0 && <span className="h-px w-3 bg-[var(--border)] sm:w-5" aria-hidden />}
            <button
              type="button"
              onClick={() => onStep(k)}
              aria-current={k === current ? "step" : undefined}
              title={t(`journey.hint.${k}`)}
              data-testid={`journey-${k}`}
              className={`flex min-h-6 items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs transition ${
                done[k]
                  ? "border-[var(--color-ok)] text-[var(--color-ok-text)]"
                  : k === current
                    ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] font-semibold text-[var(--color-accent-text)]"
                    : "border-base text-muted"
              }`}
            >
              {done[k] ? <Check size={12} aria-hidden /> : <span aria-hidden>{i + 1}</span>}
              {t(`journey.steps.${k}`)}
            </button>
          </li>
        ))}
      </ol>
      {onSummary && (
        <button
          type="button"
          className="ms-auto shrink-0 rounded-full px-2.5 py-0.5 text-xs text-[var(--color-accent-text)] hover:underline"
          onClick={onSummary}
          data-testid="summary-open"
        >
          {t("summary.title")}
        </button>
      )}
    </nav>
  );
}
