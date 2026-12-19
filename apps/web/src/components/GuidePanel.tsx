import { AlertTriangle, Bot, Check, Loader2, Send, Settings2, ShieldCheck, Sparkles, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { ColumnInfo, GuideResponse, MethodOptionView, Pitfall, Plan, StoryPart } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { GlossaryText } from "./Glossary";
import { nodeName } from "./nodeMeta";

const GOALS = [
  "questionnaire",
  "describe",
  "compare_groups",
  "compare_paired",
  "compare_to_value",
  "association",
  "correlation",
  "prediction",
  "reliability",
  "structure",
] as const;
const SURVEY_GOALS = new Set<string>(["reliability", "structure", "questionnaire"]);
const LIGHT: Record<string, string> = {
  green: "bg-[var(--color-ok)]",
  amber: "bg-[var(--color-warn)]",
  red: "bg-[var(--color-err)]",
};
const LEVELS = ["beginner", "standard", "expert"];

/** Columns of the data the Guide works on (the last reader or preparation step that has run). */
function useDataColumns(): ColumnInfo[] {
  return useWorkflow((s) => {
    for (let i = s.nodes.length - 1; i >= 0; i--) {
      const n = s.nodes[i];
      const cat = s.manifests[n.data.type]?.category;
      if (cat !== "io" && cat !== "prep") continue;
      const out = Object.values(s.results[n.id]?.outputs ?? {}).find((p) => p.kind === "table");
      if (out && out.kind === "table") return out.columns;
    }
    return NO_COLUMNS;
  });
}
const NO_COLUMNS: ColumnInfo[] = [];

function ColumnSelect(props: {
  label: string;
  value: string;
  columns: ColumnInfo[];
  onChange: (v: string) => void;
}) {
  return (
    <label className="block text-xs">
      <span className="text-muted">{props.label}</span>
      <select className="input mt-0.5" value={props.value} onChange={(e) => props.onChange(e.target.value)}>
        <option value="">—</option>
        {props.columns.map((c) => (
          <option key={c.name} value={c.name}>
            {c.label ? `${c.name} — ${c.label}` : c.name}
          </option>
        ))}
      </select>
    </label>
  );
}

function MultiColumns(props: {
  label: string;
  value: string[];
  columns: ColumnInfo[];
  onChange: (v: string[]) => void;
}) {
  return (
    <fieldset className="text-xs">
      <legend className="text-muted">{props.label}</legend>
      <div className="mt-0.5 flex max-h-28 flex-wrap gap-1 overflow-auto">
        {props.columns.map((c) => {
          const on = props.value.includes(c.name);
          return (
            <button
              type="button"
              key={c.name}
              aria-pressed={on}
              className={`rounded-full border px-2 py-0.5 ${on ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)]" : "border-base"}`}
              onClick={() =>
                props.onChange(on ? props.value.filter((x) => x !== c.name) : [...props.value, c.name])
              }
            >
              {c.name}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function PlanCard(props: { plan: Plan; columns: ColumnInfo[]; onChange: (p: Plan) => void }) {
  const { t } = useTranslation();
  const { plan, columns } = props;
  const set = (patch: Partial<Plan>) => props.onChange({ ...plan, ...patch });
  const g = plan.goal;
  return (
    <div className="space-y-2" data-testid="plan-card">
      <label className="block text-xs">
        <span className="text-muted">{t("guide.goal")}</span>
        <select
          className="input mt-0.5"
          value={g}
          onChange={(e) => set({ goal: e.target.value as Plan["goal"] })}
        >
          <option value="">—</option>
          {GOALS.map((x) => (
            <option key={x} value={x}>
              {t(`guide.goals.${x}`)}
            </option>
          ))}
        </select>
      </label>
      {(g === "describe" ||
        g === "compare_groups" ||
        g === "compare_to_value" ||
        g === "prediction" ||
        g === "association" ||
        g === "correlation") && (
        <ColumnSelect
          label={t("guide.outcome")}
          value={plan.outcome}
          columns={columns}
          onChange={(v) => set({ outcome: v })}
        />
      )}
      {(g === "compare_groups" || g === "association") && (
        <ColumnSelect
          label={t("guide.group")}
          value={plan.group}
          columns={columns}
          onChange={(v) => set({ group: v })}
        />
      )}
      {g === "compare_paired" && (
        <div className="grid grid-cols-2 gap-2">
          <ColumnSelect
            label={t("guide.first")}
            value={plan.first}
            columns={columns}
            onChange={(v) => set({ first: v })}
          />
          <ColumnSelect
            label={t("guide.second")}
            value={plan.second}
            columns={columns}
            onChange={(v) => set({ second: v })}
          />
        </div>
      )}
      {g === "compare_to_value" && (
        <label className="block text-xs">
          <span className="text-muted">{t("guide.mu")}</span>
          <input
            className="input mt-0.5"
            type="number"
            value={plan.mu ?? ""}
            onChange={(e) => set({ mu: e.target.value === "" ? null : Number(e.target.value) })}
          />
        </label>
      )}
      {(g === "prediction" || g === "correlation") && (
        <MultiColumns
          label={t("guide.predictors")}
          value={plan.predictors}
          columns={columns}
          onChange={(v) => set({ predictors: v })}
        />
      )}
      {(g === "reliability" || g === "structure") && (
        <MultiColumns
          label={t("guide.items")}
          value={plan.items}
          columns={columns}
          onChange={(v) => set({ items: v })}
        />
      )}
      {g === "questionnaire" &&
        Object.entries(plan.scales ?? {}).map(([name, items]) => (
          <MultiColumns
            key={name}
            label={t("guide.scale", { name })}
            value={items}
            columns={columns}
            onChange={(v) => set({ scales: { ...plan.scales, [name]: v } })}
          />
        ))}
      {!SURVEY_GOALS.has(g) && g !== "describe" && (
        <label className="flex items-center gap-2 text-xs">
          <input
            type="checkbox"
            checked={plan.observational}
            onChange={(e) => set({ observational: e.target.checked })}
          />
          {t("guide.observational")}
        </label>
      )}
      {plan.observational && g !== "describe" && !SURVEY_GOALS.has(g) && (
        <p className="rounded bg-[var(--color-accent-soft)] p-2 text-xs" data-testid="observational-note">
          {t("guide.observationalNote")}
        </p>
      )}
    </div>
  );
}

function Option({ o, chosen, onChoose }: { o: MethodOptionView; chosen: boolean; onChoose?: () => void }) {
  const { t } = useTranslation();
  return (
    <li
      className={`rounded-lg border p-2 text-xs ${chosen ? "border-[var(--color-accent)]" : "border-base"}`}
    >
      <div className="flex items-center gap-2">
        <span
          className={`h-2.5 w-2.5 shrink-0 rounded-full ${LIGHT[o.status]}`}
          aria-label={t(`guide.light.${o.status}`)}
        />
        <span className="flex-1 font-semibold">{o.name}</span>
        {!onChoose ? null : chosen ? (
          <span className="text-[var(--color-accent-text)]">{t("guide.chosen")}</span>
        ) : (
          <button type="button" className="text-[var(--color-accent-text)] underline" onClick={onChoose}>
            {t("guide.useThis")}
          </button>
        )}
      </div>
      {chosen && (
        <p className="mt-1 text-muted" dir="ltr">
          {o.reason}
        </p>
      )}
      {chosen && o.checks.length > 0 && (
        <ul className="mt-1 space-y-0.5" dir="ltr">
          {o.checks.map((c, i) => (
            <li key={i} className="flex items-start gap-1.5">
              <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${LIGHT[c.status]}`} aria-hidden />
              <span>
                <b>{c.label}:</b> {c.detail}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function PitfallList({ pitfalls }: { pitfalls: Pitfall[] }) {
  const { t } = useTranslation();
  const s = useWorkflow();
  if (!pitfalls.length) return null;
  const applyFix = (p: Pitfall) => {
    const fix = p.fix as
      | {
          node?: string;
          params?: Record<string, unknown>;
          connect?: { source: string; source_port: string; target_port: string }[];
        }
      | undefined;
    if (!fix?.node) return;
    const st = useWorkflow.getState();
    const wf = st.toWorkflow();
    const id = `adjust_${Date.now() % 100000}`;
    const anchor = wf.nodes.find((n) => n.id === fix.connect?.[0]?.source);
    wf.nodes.push({
      id,
      type: fix.node,
      params: fix.params ?? {},
      position: { x: (anchor?.position.x ?? 0) + 300, y: anchor?.position.y ?? 0 },
    });
    for (const c of fix.connect ?? [])
      wf.edges.push({ ...c, target: id, id: `e_${c.source}_${id}_${c.target_port}` });
    st.applyGuide(wf, `fix:${p.id}`);
  };
  return (
    <section aria-label={t("guide.pitfalls")} className="space-y-1.5" data-testid="pitfalls">
      <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted">{t("guide.pitfalls")}</h3>
      {pitfalls.map((p) => (
        <div
          key={p.id + p.nodes.join()}
          className={`rounded-lg border-s-4 p-2 text-xs ${p.severity === "red" ? "border-[var(--color-err)]" : "border-[var(--color-warn)]"} surface-2`}
        >
          <p className="flex items-center gap-1 font-semibold">
            <AlertTriangle size={13} aria-hidden /> {p.label}
          </p>
          <p className="mt-0.5" dir="ltr">
            {p.explain}
          </p>
          {(p.fix as { node?: string } | undefined)?.node && (
            <button
              type="button"
              className="btn mt-1 !py-0.5 text-xs"
              onClick={() => applyFix(p)}
              disabled={s.running}
            >
              {(p.fix as { label?: string }).label ?? t("guide.fix")}
            </button>
          )}
        </div>
      ))}
    </section>
  );
}

function Story({ parts }: { parts: StoryPart[] }) {
  const { t } = useTranslation();
  if (!parts.length) return null;
  return (
    <details className="text-xs" data-testid="story">
      <summary className="cursor-pointer font-semibold">{t("guide.story")}</summary>
      <ol className="mt-1 space-y-1" dir="ltr">
        {parts.map((p, i) => (
          <li key={i}>
            <span className="text-muted">{t(`guide.storyParts.${p.part}`)}: </span>
            {p.text}
          </li>
        ))}
      </ol>
    </details>
  );
}

export function GuidePanel({ onClose, onSettings }: { onClose: () => void; onSettings: () => void }) {
  const { t, i18n } = useTranslation();
  const s = useWorkflow();
  const columns = useDataColumns();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<GuideResponse | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [explained, setExplained] = useState<{
    message: string;
    story: StoryPart[];
    pitfalls: Pitfall[];
  } | null>(null);
  const hasData = useMemo(
    () => s.nodes.some((n) => s.manifests[n.data.type]?.category === "io"),
    [s.nodes, s.manifests],
  );
  const level =
    LEVELS[(Number(localStorage.getItem("statflow.explanationLevel") ?? 2) || 2) - 1] ?? "standard";

  const ask = async (opts: { plan?: Plan; method?: string } = {}) => {
    const q = question.trim() || s.question;
    if (!q) return;
    setBusy(true);
    setError(null);
    setExplained(null);
    try {
      const r = await api.guideAsk({
        workflow: s.toWorkflow(),
        question: q,
        language: i18n.language,
        level,
        plan: opts.plan ?? null,
        method: opts.method ?? null,
      });
      setRes(r);
      setPlan(r.plan);
      s.setJourney({ question: q });
      if (r.ran) s.applyGuide(r.workflow, `ai:${q}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    if (!res) return;
    setBusy(true);
    try {
      s.applyGuide(res.workflow, `ai:${s.question}`);
      s.setJourney({ plan });
      const ex = await api.guideExplain({ workflow: res.workflow, question: s.question, plan, level });
      setExplained(ex);
      setRes({ ...res, needs_approval: false });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const chosen = res?.actions.find((a) => a.op === "add_node")?.node?.type;
  const unverified = res?.actions.filter((a) => a.op === "add_node" && a.node?.unverified) ?? [];
  const g = res?.grounding;

  return (
    <aside
      className="surface flex w-[22rem] shrink-0 flex-col border-s border-base"
      aria-label={t("guide.title")}
      data-testid="guide-panel"
    >
      <header className="flex items-center gap-2 border-b border-base px-3 py-2">
        <Sparkles size={16} className="text-[var(--color-accent-text)]" aria-hidden />
        <h2 className="flex-1 text-sm font-semibold">{t("guide.title")}</h2>
        <button
          type="button"
          className="btn !px-2"
          onClick={onSettings}
          title={t("guide.settings")}
          aria-label={t("guide.settings")}
        >
          <Settings2 size={14} aria-hidden />
        </button>
        <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
          <X size={14} aria-hidden />
        </button>
      </header>
      <div className="flex-1 space-y-3 overflow-auto p-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void ask();
          }}
          className="space-y-2"
        >
          <label htmlFor="guide-question" className="text-sm font-medium">
            {t("guide.ask")}
          </label>
          <textarea
            id="guide-question"
            className="input min-h-16 resize-y"
            dir="auto"
            value={question}
            placeholder={t("guide.placeholder")}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void ask();
              }
            }}
            disabled={!hasData}
            data-testid="guide-question"
          />
          {!hasData && <p className="text-xs text-muted">{t("guide.needData")}</p>}
          <button
            type="submit"
            className="btn btn-primary w-full justify-center"
            disabled={busy || !hasData || !question.trim()}
            data-testid="guide-ask"
          >
            {busy ? (
              <Loader2 size={14} className="animate-spin" aria-hidden />
            ) : (
              <Send size={14} aria-hidden />
            )}
            {t("guide.askButton")}
          </button>
        </form>

        {error && (
          <p role="alert" className="rounded border border-[var(--color-err)] p-2 text-xs">
            {error}
          </p>
        )}

        {res && (
          <div className="space-y-3">
            <div className="flex gap-2">
              <Bot size={16} className="mt-0.5 shrink-0 text-[var(--color-accent-text)]" aria-hidden />
              <div className="space-y-1">
                <p
                  className="text-sm leading-relaxed whitespace-pre-line"
                  dir="auto"
                  data-testid="guide-message"
                >
                  <GlossaryText text={explained?.message || res.message} />
                </p>
                {res.note && <p className="text-xs text-muted">{res.note}</p>}
                <p className="flex items-center gap-1 text-[11px] text-muted" data-testid="grounding">
                  <ShieldCheck size={12} aria-hidden />
                  {res.provider === "off"
                    ? t("guide.rulesOnly")
                    : g && (g.fallback || g.regenerated)
                      ? t("guide.grounded.fixed", { count: g.ungrounded_before.length })
                      : t("guide.grounded.ok")}
                </p>
              </div>
            </div>

            {plan && res.needs_approval && (
              <section className="surface-2 space-y-3 rounded-xl border border-base p-3">
                <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                  {t("guide.plan")}
                </h3>
                <PlanCard plan={plan} columns={columns} onChange={setPlan} />
                {JSON.stringify(plan) !== JSON.stringify(res.plan) && (
                  <button
                    type="button"
                    className="btn w-full justify-center"
                    onClick={() => void ask({ plan: plan })}
                    disabled={busy}
                  >
                    {t("guide.updatePlan")}
                  </button>
                )}
                {res.recommendation && res.recommendation.options.length > 0 && (
                  <ul className="space-y-1.5">
                    {res.recommendation.options.map((o) => (
                      <Option
                        key={o.node + o.name}
                        o={o}
                        chosen={plan.goal === "questionnaire" || o.node === chosen}
                        onChoose={
                          plan.goal === "questionnaire"
                            ? undefined
                            : () => void ask({ plan: plan, method: o.node })
                        }
                      />
                    ))}
                  </ul>
                )}
                {unverified.length > 0 && (
                  <p className="flex items-start gap-1 text-xs text-[var(--color-warn-text)]" role="note">
                    <AlertTriangle size={13} className="mt-0.5 shrink-0" aria-hidden />
                    {t("guide.unverified", {
                      names: unverified
                        .map((a) => nodeName(t, s.manifests[a.node!.type], a.node!.type))
                        .join(", "),
                    })}
                  </p>
                )}
                {res.actions.some((a) => a.op === "add_node") && (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="btn btn-primary flex-1 justify-center"
                      onClick={() => void approve()}
                      disabled={busy}
                      data-testid="guide-approve"
                    >
                      <Check size={14} aria-hidden /> {t("guide.approve")}
                    </button>
                    <button type="button" className="btn" onClick={() => setRes(null)}>
                      {t("guide.dismiss")}
                    </button>
                  </div>
                )}
              </section>
            )}

            {explained && (
              <>
                <PitfallList pitfalls={explained.pitfalls} />
                <Story parts={explained.story} />
              </>
            )}
            {!explained && res.ran && <PitfallList pitfalls={res.pitfalls} />}
          </div>
        )}
      </div>
    </aside>
  );
}
