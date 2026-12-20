import { ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ChecksCardData } from "../api/types";
import { LIGHT } from "./ReportView";

/**
 * "Is this method appropriate?" (brief §4.5): the checks computed on the user's data with traffic lights,
 * the Advisor's view and alternatives labelled "in the knowledge base" or not. Nothing changes from here;
 * "Add these checks to the canvas" only opens a change set to review.
 */
export function ChecksCard({
  data,
  onAdd,
  added,
}: {
  data: ChecksCardData;
  onAdd?: () => void;
  added?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <section
      className="surface rounded-lg border border-base p-2 text-xs"
      aria-label={t("assistant.checks.title", { method: data.method })}
      data-testid="checks-card"
      data-red={data.counts.red}
      data-amber={data.counts.amber}
    >
      <h4 className="mb-1 flex items-center gap-1.5 font-semibold">
        <ShieldCheck size={13} className="text-[var(--color-accent-text)]" aria-hidden />
        {t("assistant.checks.title", { method: data.method })}
      </h4>
      {data.answer && <p className="mb-1.5">{data.answer}</p>}
      <ul className="space-y-1">
        {data.items.map((c) => (
          <li key={c.id} data-testid={`check-${c.id}`} data-status={c.status}>
            <div className="flex items-start gap-2">
              <span
                className={`mt-1 inline-block h-2.5 w-2.5 shrink-0 rounded-full ${LIGHT[c.status]}`}
                aria-hidden
              />
              <span className="sr-only">{t(`report.status.${c.status}`)}</span>
              <span>
                <span className="font-medium">{c.label}</span>
                <span className="text-muted" dir="auto">
                  {" "}
                  — {c.detail}
                </span>
                {c.fix && <span className="block">→ {c.fix}</span>}
              </span>
            </div>
          </li>
        ))}
      </ul>
      {data.advisor && <p className="mt-1.5">{data.advisor}</p>}
      {data.alternatives.length > 0 && (
        <div className="mt-1.5">
          <p className="font-medium">{t("assistant.checks.alternatives")}</p>
          <ul className="ms-3 list-disc">
            {data.alternatives.map((a) => (
              <li key={a.name} data-testid="check-alternative">
                {a.name}{" "}
                <span className="rounded bg-[var(--color-accent-soft)] px-1 text-[10px]">
                  {a.verified ? t("assistant.checks.verified") : t("assistant.checks.unverified")}
                </span>
                {a.available && (
                  <span className="ms-1 rounded border border-base px-1 text-[10px]">
                    {t("assistant.checks.available")}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-1.5 text-muted">{t("assistant.checks.nothingChanged")}</p>
      {data.add && onAdd && (
        <button
          type="button"
          className="btn mt-1.5 !py-0.5 text-xs"
          onClick={onAdd}
          disabled={added}
          data-testid="checks-add"
        >
          {t("assistant.checks.add")}
        </button>
      )}
    </section>
  );
}
