import { AlertTriangle, ChevronRight, Users } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { AgentMessage, Debate, DebateFact } from "../api/types";
import { LIGHT } from "./ReportView";

const AGREEMENT_STYLE: Record<string, string> = {
  consensus: "border border-[var(--color-ok)] text-[var(--color-ok-text)]",
  disputed: "border border-[var(--color-warn)] text-[var(--color-warn-text)]",
  none: "surface-2 text-muted",
};

function factText(f: DebateFact | undefined): string {
  if (!f) return "";
  const v = f.value;
  if (v === null || v === undefined) return f.label;
  if (typeof v === "object") return `${f.label}: ${JSON.stringify(v)}`;
  return `${f.label}: ${String(v)}`;
}

/** One agent message in the transcript: who, round, rules or AI, stance, claim, cited evidence. */
function MessageRow({ m, facts }: { m: AgentMessage; facts: Map<string, DebateFact> }) {
  const { t } = useTranslation();
  return (
    <li className="space-y-0.5" data-testid="debate-message" data-source={m.source} data-round={m.round}>
      <p className="flex flex-wrap items-center gap-1">
        <span className="font-semibold">{m.name}</span>
        <span
          className={`rounded px-1 text-[10px] ${m.source === "model" ? "bg-[var(--color-accent-soft)]" : "surface-2"}`}
        >
          {t(`agents.source.${m.source}`)}
        </span>
        <span className="text-muted">
          {t(`agents.stance.${m.stance}`)}
          {m.method ? ` · ${m.method}` : ""}
        </span>
      </p>
      <p dir="auto">{m.claim}</p>
      {m.objections.map((o, i) => (
        <p key={i} className="text-[11px] text-[var(--color-warn-text)]" dir="auto">
          {t(`agents.severity.${o.severity}`)}: {o.text}
        </p>
      ))}
      {m.evidence.length > 0 && (
        <p className="flex flex-wrap gap-1 text-[10px]" aria-label={t("agents.evidence")}>
          {m.evidence.map((ref) => (
            <code key={ref} className="surface-2 rounded px-1" title={factText(facts.get(ref))}>
              {ref}
            </code>
          ))}
        </p>
      )}
      {m.adjusted.map((a, i) => (
        <p key={i} className="text-[10px] text-muted">
          {t("agents.adjusted", { text: a })}
        </p>
      ))}
    </li>
  );
}

/**
 * The multi-agent recommendation (Preview, ADR 0028). The Method Advisor gates the decision; this card
 * shows it with the assumption checks, the arguments and what stays unresolved. "Apply" is the change
 * set card below it (nothing changes without the user). The full debate is collapsed by default.
 */
export function RecommendationCard({
  debate,
  inReport,
  onReport,
}: {
  debate: Debate;
  inReport: boolean;
  onReport: (keep: boolean) => void;
}) {
  const { t } = useTranslation();
  const c = debate.card;
  const names = new Map(debate.roles.map((r) => [r.id, r.name]));
  const who = (role: string) => names.get(role) ?? role;
  const facts = new Map(debate.evidence.map((f) => [f.ref, f]));
  const rounds = Array.from(new Set(debate.messages.map((m) => m.round))).sort((a, b) => a - b);
  return (
    <section
      className="surface space-y-2 rounded-lg border border-base p-2 text-xs whitespace-normal"
      aria-label={t("agents.title")}
      data-testid="recommendation-card"
      data-agreement={c.agreement}
      data-method={c.method?.id ?? ""}
    >
      <header className="flex flex-wrap items-center gap-1.5">
        <Users size={13} className="text-[var(--color-accent-text)]" aria-hidden />
        <h4 className="font-semibold">{t("agents.title")}</h4>
        <span className="rounded border border-base px-1 text-[10px] text-muted">{t("agents.preview")}</span>
        <span
          className={`ms-auto rounded px-1.5 py-0.5 text-[10px] font-medium ${AGREEMENT_STYLE[c.agreement] ?? ""}`}
          data-testid="recommendation-agreement"
        >
          {t(`agents.agreement.${c.agreement}`)}
        </span>
      </header>

      {c.method && (
        <p className="flex items-center gap-2 text-sm font-semibold" data-testid="recommendation-method">
          <span
            className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${LIGHT[c.method.status]}`}
            aria-hidden
          />
          {c.method.name}
        </p>
      )}
      <p dir="auto">{c.summary}</p>
      {c.method && c.method.plan_changes.length > 0 && (
        <p className="text-muted">
          {t("agents.planChanged", {
            changes: c.method.plan_changes.map((p) => `${p.field} = ${String(p.value)}`).join(", "),
          })}
        </p>
      )}

      {c.checks.length > 0 && (
        <div>
          <h5 className="font-medium">{t("agents.checks")}</h5>
          <ul className="space-y-0.5">
            {c.checks.map((k) => (
              <li
                key={k.id}
                className="flex items-start gap-2"
                data-testid={`rec-check-${k.id}`}
                data-status={k.status}
              >
                <span
                  className={`mt-1 inline-block h-2.5 w-2.5 shrink-0 rounded-full ${LIGHT[k.status]}`}
                  aria-hidden
                />
                <span>
                  <span className="font-medium">{k.label}</span>
                  {k.detail ? ` — ${k.detail}` : ""}
                  <span className="sr-only"> ({t(`report.status.${k.status}`)})</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {c.warnings.length > 0 && (
        <ul className="space-y-0.5" data-testid="recommendation-warnings">
          {c.warnings.map((w) => (
            <li
              key={w.code}
              className="flex items-start gap-1 text-[var(--color-warn-text)]"
              data-code={w.code}
            >
              <AlertTriangle size={12} className="mt-0.5 shrink-0" aria-hidden />
              <span dir="auto">{w.text}</span>
            </li>
          ))}
        </ul>
      )}

      {c.unresolved.length > 0 && (
        <div data-testid="recommendation-unresolved">
          <h5 className="font-medium">{t("agents.unresolved")}</h5>
          <ul className="list-disc ps-4">
            {c.unresolved.map((u, i) => (
              <li key={i} dir="auto">
                {who(u.role)}: {u.text}
              </li>
            ))}
          </ul>
        </div>
      )}

      {(c.arguments_for.length > 0 || c.arguments_against.length > 0) && (
        <div className="grid gap-2 sm:grid-cols-2">
          <div>
            <h5 className="font-medium">{t("agents.for")}</h5>
            <ul className="list-disc ps-4">
              {c.arguments_for.map((a, i) => (
                <li key={i} dir="auto">
                  {who(a.role)}: {a.text}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h5 className="font-medium">{t("agents.against")}</h5>
            {c.arguments_against.length ? (
              <ul className="list-disc ps-4">
                {c.arguments_against.map((a, i) => (
                  <li key={i} dir="auto">
                    {who(a.role)}: {a.text}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">{t("agents.noneAgainst")}</p>
            )}
          </div>
        </div>
      )}

      {c.alternatives.length > 0 && (
        <div>
          <h5 className="font-medium">{t("agents.alternatives")}</h5>
          <ul className="space-y-0.5">
            {c.alternatives.map((a, i) => (
              <li
                key={`${a.plan}-${a.name}-${i}`}
                className="flex items-center gap-2"
                data-verified={a.verified}
              >
                <span
                  className={`inline-block h-2 w-2 shrink-0 rounded-full ${LIGHT[a.status]}`}
                  aria-hidden
                />
                <span>{a.name}</span>
                {a.plan !== "base" && <span className="text-muted">({a.plan.replace(/;/g, ", ")})</span>}
                {!a.verified && <span className="text-muted">— {t("agents.notInKb")}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {debate.mode_note && (
        <p className="text-xs text-muted" data-testid="debate-mode-note">
          {t(`agents.modeNote.${debate.mode_note}`)}
        </p>
      )}
      <footer className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-base pt-1.5 text-[11px] text-muted">
        <span data-testid="debate-stop" data-reason={debate.stop_reason}>
          {t("agents.footer", {
            count: debate.rounds,
            reason: t(`agents.stop.${debate.stop_reason}`),
            seconds: debate.seconds,
          })}
        </span>
        <span>{debate.model ? t("agents.model", { model: debate.model }) : t("agents.rulesOnly")}</span>
        <label className="ms-auto flex items-center gap-1">
          <input
            type="checkbox"
            checked={inReport}
            onChange={(e) => onReport(e.target.checked)}
            data-testid="debate-in-report"
          />
          {t("agents.inReport")}
        </label>
      </footer>

      <details className="group" data-testid="debate-transcript">
        <summary className="flex cursor-pointer list-none items-center gap-1 text-[11px] font-medium">
          <ChevronRight
            size={12}
            className="transition-transform group-open:rotate-90 rtl:-scale-x-100"
            aria-hidden
          />
          {t("agents.show", { count: debate.messages.length })}
        </summary>
        <div className="mt-1 space-y-2">
          {rounds.map((r) => (
            <div key={r}>
              <h6 className="text-[11px] font-semibold text-muted">{t("agents.round", { n: r })}</h6>
              <ul className="space-y-1.5">
                {debate.messages
                  .filter((m) => m.round === r)
                  .map((m, i) => (
                    <MessageRow key={i} m={m} facts={facts} />
                  ))}
              </ul>
            </div>
          ))}
          {debate.dropped.length > 0 && (
            <ul className="text-[11px] text-muted" data-testid="debate-dropped">
              {debate.dropped.map((d, i) => (
                <li key={i}>
                  {t("agents.dropped", { role: who(d.role), round: d.round, errors: d.errors.join("; ") })}
                </li>
              ))}
            </ul>
          )}
        </div>
      </details>
    </section>
  );
}
