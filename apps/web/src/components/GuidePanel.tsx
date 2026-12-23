import { AlertTriangle } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ColumnInfo, MethodOptionView, Pitfall, Plan, StoryPart } from "../api/types";
import { useWorkflow } from "../store/workflow";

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
  "dimension_reduction",
  "clustering",
  "survival",
] as const;
const SURVEY_GOALS = new Set<string>(["reliability", "structure", "questionnaire"]);
const LIGHT: Record<string, string> = {
  green: "bg-[var(--color-ok)]",
  amber: "bg-[var(--color-warn)]",
  red: "bg-[var(--color-err)]",
};
export const LEVELS = ["beginner", "standard", "expert"];

/** Shared parts of the assistant: plan card, method options, pitfalls and story draft. */

/** Columns of the data the Guide works on (the last reader or preparation step that has run). */
export function useDataColumns(): ColumnInfo[] {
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
      {(g === "compare_groups" || g === "association" || g === "survival") && (
        <ColumnSelect
          label={t("guide.group")}
          value={plan.group}
          columns={columns}
          onChange={(v) => set({ group: v })}
        />
      )}
      {g === "survival" && (
        <div className="grid grid-cols-2 gap-2">
          <ColumnSelect
            label={t("guide.time")}
            value={plan.time}
            columns={columns}
            onChange={(v) => set({ time: v })}
          />
          <ColumnSelect
            label={t("guide.event")}
            value={plan.event}
            columns={columns}
            onChange={(v) => set({ event: v })}
          />
        </div>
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
      {(g === "prediction" || g === "correlation" || g === "survival") && (
        <MultiColumns
          label={t("guide.predictors")}
          value={plan.predictors}
          columns={columns}
          onChange={(v) => set({ predictors: v })}
        />
      )}
      {(g === "dimension_reduction" || g === "clustering") && (
        <MultiColumns
          label={t("guide.variables")}
          value={plan.variables}
          columns={columns}
          onChange={(v) => set({ variables: v })}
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
      {!SURVEY_GOALS.has(g) && g !== "describe" && g !== "dimension_reduction" && g !== "clustering" && (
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

export function Option({
  o,
  chosen,
  onChoose,
}: {
  o: MethodOptionView;
  chosen: boolean;
  onChoose?: () => void;
}) {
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

export function Story({ parts }: { parts: StoryPart[] }) {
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
