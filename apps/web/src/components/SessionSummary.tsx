import { CheckCircle2, FileText, Lightbulb, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { SESSION_START } from "../lib/session";
import { sessionStats } from "../lib/summary";
import { useWorkflow } from "../store/workflow";
import { nodeName } from "./nodeMeta";

/** Session summary (peak-end, §6.2): what was done and found — counted, never estimated. */
export function SessionSummary(props: {
  onClose: () => void;
  onReport: () => void;
  onDiscoveries: () => void;
}) {
  const { t } = useTranslation();
  const s = useWorkflow();
  const types = Object.fromEntries(s.nodes.map((n) => [n.id, n.data.type]));
  const st = sessionStats(s.past, s.results, types, SESSION_START);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={props.onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("summary.title")}
        className="surface max-h-[85vh] w-[32rem] overflow-auto rounded-2xl p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="session-summary"
      >
        <div className="flex items-start gap-2">
          <h2 className="flex-1 text-lg font-semibold">{t("summary.title")}</h2>
          <button
            type="button"
            className="btn !px-2"
            onClick={props.onClose}
            aria-label={t("shortcuts.close")}
          >
            <X size={14} aria-hidden />
          </button>
        </div>
        <dl className="mt-4 grid grid-cols-4 gap-2 text-center">
          {(
            [
              ["minutes", st.minutes],
              ["yourSteps", st.yourSteps],
              ["guideSteps", st.guideSteps],
              ["charts", st.charts],
            ] as const
          ).map(([k, v]) => (
            <div key={k} className="rounded-xl bg-[var(--surface-3)] p-2">
              <dd className="text-xl font-semibold tabular-nums">{v}</dd>
              <dt className="text-[11px] text-muted">{t(`summary.${k}`)}</dt>
            </div>
          ))}
        </dl>
        <h3 className="mt-5 text-sm font-semibold">{t("summary.findings")}</h3>
        {st.findings.length === 0 ? (
          <p className="mt-1 text-sm text-muted">{t("summary.noFindings")}</p>
        ) : (
          <ul className="mt-2 space-y-2" data-testid="summary-findings">
            {st.findings.map((f) => (
              <li key={f.nodeId}>
                <button
                  type="button"
                  className="flex w-full items-start gap-2 rounded-lg p-2 text-start text-sm hover:bg-[var(--surface-3)]"
                  onClick={() => {
                    s.select(f.nodeId);
                    props.onClose();
                  }}
                >
                  <CheckCircle2
                    size={15}
                    className="mt-0.5 shrink-0 text-[var(--color-ok-text)]"
                    aria-hidden
                  />
                  <span>
                    <b className="block text-xs text-muted">{nodeName(t, s.manifests[f.type], f.type)}</b>
                    {f.answer}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <button type="button" className="btn" onClick={props.onDiscoveries}>
            <Lightbulb size={15} aria-hidden /> {t("discoveries.title")}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={props.onReport}
            disabled={!s.nodes.length}
          >
            <FileText size={15} aria-hidden /> {t("export.createReport")}
          </button>
        </div>
      </div>
    </div>
  );
}
