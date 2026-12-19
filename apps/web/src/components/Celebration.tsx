import { PartyPopper, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { celebrationsOn, firstResultShown, markFirstResultShown, setCelebrations } from "../lib/session";
import { firstAnswer, type Finding } from "../lib/summary";
import { useWorkflow } from "../store/workflow";

/** First-result celebration (§6.2): once per installation, can be turned off, honours reduced motion. */
export function Celebration() {
  const { t } = useTranslation();
  const results = useWorkflow((s) => s.results);
  const [shown, setShown] = useState<Finding | null>(null);
  useEffect(() => {
    if (shown || firstResultShown() || !celebrationsOn()) return;
    const f = firstAnswer(results);
    if (f) {
      markFirstResultShown();
      setShown(f);
    }
  }, [results, shown]);
  if (!shown) return null;
  return (
    <div
      role="status"
      className="celebrate surface fixed bottom-14 start-1/2 z-40 w-[26rem] -translate-x-1/2 rounded-2xl border-2 border-[var(--color-accent)] p-4 shadow-xl rtl:translate-x-1/2"
      data-testid="celebration"
    >
      <div className="flex items-start gap-3">
        <PartyPopper size={22} className="shrink-0 text-[var(--color-accent-text)]" aria-hidden />
        <div className="flex-1">
          <p className="font-semibold">{t("celebrate.title")}</p>
          <p className="mt-1 text-sm" dir="auto">
            {shown.answer}
          </p>
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              className="btn btn-primary text-xs"
              onClick={() => {
                useWorkflow.getState().select(shown.nodeId);
                setShown(null);
              }}
            >
              {t("celebrate.show")}
            </button>
            <button
              type="button"
              className="btn text-xs"
              onClick={() => {
                setCelebrations(false);
                setShown(null);
              }}
            >
              {t("celebrate.off")}
            </button>
          </div>
        </div>
        <button type="button" onClick={() => setShown(null)} aria-label={t("shortcuts.close")}>
          <X size={14} aria-hidden />
        </button>
      </div>
    </div>
  );
}
