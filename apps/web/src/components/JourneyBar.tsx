import { ArrowRight, Check, PartyPopper } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useShallow } from "zustand/react/shallow";
import type { NodeManifest, NodeResult } from "../api/types";
import { useWorkflow, type FlowNode } from "../store/workflow";
import { missingRequired } from "./Inspector";

export const STEPS = ["ask", "connect", "prepare", "explore", "analyse", "interpret", "share"] as const;
export type Step = (typeof STEPS)[number];

interface JourneyState {
  nodes: FlowNode[];
  manifests: Record<string, NodeManifest>;
  results: Record<string, NodeResult>;
  question: string;
  shared: boolean;
}

/** Which journey steps are done, from what is on the canvas. An analysis counts once its required settings
 * are chosen: a node still waiting for them is not progress yet. */
export function journeyDone(s: JourneyState): Record<Step, boolean> {
  const cats = s.nodes.map((n) => [n, s.manifests[n.data.type]] as const);
  const has = (...c: string[]) => cats.some(([, m]) => c.includes(m?.category ?? ""));
  const analyses = cats.filter(([, m]) => m?.category === "stats" || m?.category === "survey");
  const analysed = analyses.some(([n, m]) => m && missingRequired(m, n.data.params).length === 0);
  const interpreted = analyses.some(([n]) =>
    Object.values(s.results[n.id]?.outputs ?? {}).some((p) => p.kind === "report"),
  );
  return {
    ask: s.question !== "",
    connect: has("io"),
    prepare: has("prep") || s.nodes.some((n) => /survey\.(reverse_items|scale_score)/.test(n.data.type)),
    explore: has("explore", "viz"),
    analyse: analysed,
    interpret: interpreted,
    share: s.shared,
  };
}

/** The journey of the workflow on the canvas (goal-gradient: progress is always visible). */
export function useJourney(): Record<Step, boolean> {
  return useWorkflow(useShallow((s) => journeyDone(s)));
}

/** The step to suggest next: the first one not done after the furthest step done. Preparing is optional and
 * asking is skipped once data is in, so the button always points at progress (goal gradient). */
export function nextStep(done: Record<Step, boolean>): Step | undefined {
  const last = Math.max(-1, ...STEPS.map((k, i) => (done[k] ? i : -1)));
  const optional = (k: Step) => k === "prepare" || (k === "ask" && done.connect);
  return (
    STEPS.find((k, i) => i > last && !done[k] && !optional(k)) ?? STEPS.find((k) => !done[k] && !optional(k))
  );
}

export function JourneyBar({ onStep, onSummary }: { onStep: (s: Step) => void; onSummary?: () => void }) {
  const { t } = useTranslation();
  const done = useJourney();
  const count = STEPS.filter((k) => done[k]).length;
  const next = nextStep(done);
  const current = next; // one highlighted step, the same one the Next button opens
  // a step that has just been completed pops once (reduced motion turns the animation off)
  const before = useRef(done);
  const [popped, setPopped] = useState<Step | null>(null);
  useEffect(() => {
    const fresh = STEPS.find((k) => done[k] && !before.current[k]);
    before.current = done;
    if (!fresh) return;
    setPopped(fresh);
    const timer = setTimeout(() => setPopped(null), 900);
    return () => clearTimeout(timer);
  }, [done]);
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
                popped === k ? "step-pop" : ""
              } ${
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
      <div className="ms-auto" />
      {next ? (
        <button
          type="button"
          className="btn btn-primary shrink-0 !py-0.5 text-xs"
          onClick={() => onStep(next)}
          title={t(`journey.hint.${next}`)}
          data-testid="journey-next"
        >
          {t("journey.next", { step: t(`journey.steps.${next}`) })}
          <ArrowRight size={13} className="rtl:rotate-180" aria-hidden />
        </button>
      ) : (
        <span
          className="flex shrink-0 items-center gap-1 text-xs font-semibold text-[var(--color-ok-text)]"
          data-testid="journey-complete"
        >
          <PartyPopper size={13} aria-hidden /> {t("journey.allDone")}
        </span>
      )}
      {onSummary && (
        <button
          type="button"
          className="shrink-0 rounded-full px-2.5 py-0.5 text-xs text-[var(--color-accent-text)] hover:underline"
          onClick={onSummary}
          data-testid="summary-open"
        >
          {t("summary.title")}
        </button>
      )}
    </nav>
  );
}
