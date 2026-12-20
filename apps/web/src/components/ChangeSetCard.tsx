import { AlertTriangle, Bot, Check, CircleCheck, CircleX, Pencil, Undo2, Wand2, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { ChangeEntry, ChangeSet, Impact } from "../api/types";
import { mentionNodes } from "../lib/mentions";
import { useDock } from "../store/dock";
import { useWorkflow } from "../store/workflow";
import { nodeLabel } from "./Dock";

const IMPACT_STYLE: Record<Impact, string> = {
  cosmetic: "bg-[var(--surface-3)] text-muted",
  analytical: "bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]",
  data: "bg-[var(--color-warn-soft,var(--surface-3))] text-[var(--color-warn-text)]",
  structural: "bg-[var(--color-err-soft,var(--surface-3))] text-[var(--color-err-text)]",
};
const NEEDS_CONFIRM: Impact[] = ["data", "structural"];

function Value({ v }: { v: unknown }) {
  const { t } = useTranslation();
  if (typeof v === "boolean") return <>{t(v ? "assistant.change.on" : "assistant.change.off")}</>;
  if (v === null || v === undefined || v === "") return <span className="text-muted">—</span>;
  if (Array.isArray(v)) return <>{v.join(", ")}</>;
  const text = String(v);
  if (/^#[0-9a-f]{3}([0-9a-f]{3})?$/i.test(text))
    return (
      <span className="inline-flex items-center gap-1">
        <span className="inline-block h-3 w-3 rounded-sm border border-base" style={{ background: text }} />
        <span className="font-mono">{text}</span>
      </span>
    );
  return <span dir="auto">{text}</span>;
}

/** What the user typed in Edit mode, read back with the type of the proposed value. */
function parseEdited(text: string, like: unknown): unknown {
  if (typeof like === "boolean")
    return ["true", "1", "yes", "on", "oui", "نعم"].includes(text.trim().toLowerCase());
  if (typeof like === "number") {
    const n = Number(text.replace(",", "."));
    return Number.isFinite(n) ? n : text;
  }
  if (Array.isArray(like))
    return text
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
  return text;
}

/** Diff card for a change set (brief §4.3–4.4): before → after with validation ticks, impact level,
 * Apply / Edit / Reject. Data-altering and structural changes ask for a second confirmation. */
export function ChangeSetCard(props: {
  changeSet: ChangeSet;
  status: "pending" | "applied" | "rejected";
  onChange: (cs: ChangeSet, status: "pending" | "applied" | "rejected") => void;
  onExtend: (cs: ChangeSet) => void;
}) {
  const { changeSet: cs, status } = props;
  const { t } = useTranslation();
  const s = useWorkflow();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Record<number, string>>({});
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const displays = useMemo(
    () =>
      new Map(
        mentionNodes(
          s.nodes,
          (n) =>
            nodeLabel(
              t,
              s.nodes.find((x) => x.id === n.id),
              s.manifests,
            ),
          (type) => s.manifests[type]?.category ?? "",
          (type) =>
            (s.manifests[type]?.parameters ?? [])
              .filter((p) => p.type === "column" || p.type === "columns")
              .map((p) => p.id),
          () => undefined,
        ).map((e) => [e.id, e.display]),
      ),
    [s.nodes, s.manifests, t],
  );
  // two histograms read "Histogram (final_grade)" and "Histogram (age)", as in the mention list
  const label = (id?: string) =>
    (id && displays.get(id)) ||
    nodeLabel(
      t,
      s.nodes.find((n) => n.id === id),
      s.manifests,
    );
  const touched = [...new Set(cs.changes.map((c) => c.node_id ?? c.target ?? "").filter(Boolean))];
  const ActorIcon = cs.actor === "parser" ? Wand2 : Bot;

  const apply = () => {
    if (!cs.valid) return;
    if (NEEDS_CONFIRM.includes(cs.impact) && !confirm) {
      setConfirm(true);
      return;
    }
    s.applyChangeSet(cs, cs.actor ?? "ai");
    setConfirm(false);
    props.onChange(cs, "applied");
  };

  const recheck = async () => {
    setBusy(true);
    setError(null);
    try {
      const changes = cs.changes.map((c, i): Partial<ChangeEntry> => {
        const base: Partial<ChangeEntry> = { ...c };
        if (c.op === "set" && i in draft) base.to = parseEdited(draft[i], c.to);
        delete base.from; // the user edits the target value; the current value is read again
        return base;
      });
      const next = await api.validateChanges(
        s.toWorkflow(),
        { intent: cs.intent, changes, explanation: cs.explanation },
        touched,
      );
      props.onChange({ ...next, actor: "user", extend: null }, "pending");
      setEditing(false);
      setDraft({});
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const issueFor = (i: number) => cs.issues.filter((x) => x.index === i);
  const general = cs.issues.filter((x) => x.index === null);
  const removed = cs.changes.filter((c) => c.op === "remove_node");

  return (
    <section
      className="surface-2 space-y-2 rounded-xl border border-base p-2.5 text-xs"
      aria-label={t("assistant.change.title")}
      data-testid="change-card"
      data-impact={cs.impact}
      data-status={status}
    >
      <header className="flex flex-wrap items-center gap-1.5">
        <ActorIcon size={13} className="text-[var(--color-accent-text)]" aria-hidden />
        <span className="font-semibold">{t("assistant.change.title")}</span>
        <span
          className={`rounded-full px-1.5 py-px text-[10px] font-semibold ${IMPACT_STYLE[cs.impact]}`}
          data-testid="change-impact"
          title={t(`assistant.impactHint.${cs.impact}`)}
        >
          {t(`assistant.impact.${cs.impact}`)}
        </span>
        <span className="text-[10px] text-muted">
          {t(cs.actor === "parser" ? "assistant.change.byParser" : "assistant.change.byAi")}
        </span>
      </header>
      {cs.explanation && (
        <p dir="auto" className="text-muted">
          {cs.explanation}
        </p>
      )}
      <table className="w-full border-separate border-spacing-y-0.5">
        <thead className="sr-only">
          <tr>
            <th>{t("assistant.change.node")}</th>
            <th>{t("assistant.change.setting")}</th>
            <th>{t("assistant.change.before")}</th>
            <th>{t("assistant.change.after")}</th>
            <th>{t("assistant.change.valid")}</th>
          </tr>
        </thead>
        <tbody>
          {cs.changes.map((c, i) => (
            <tr key={i} data-testid={`change-row-${c.node_id ?? c.target}-${c.param ?? c.op}`}>
              <td className="pe-2 align-top">
                <button
                  type="button"
                  className="font-medium underline-offset-2 hover:underline"
                  onClick={() => {
                    const id = c.node_id ?? c.target ?? c.node?.id;
                    if (id) useDock.getState().centreOn(id);
                  }}
                >
                  {c.op === "add_node" && !s.nodes.some((n) => n.id === c.node?.id)
                    ? t("assistant.change.newNode")
                    : label(c.node_id ?? c.target ?? c.node?.id)}
                </button>
              </td>
              {c.op === "set" ? (
                <>
                  <td className="pe-2 align-top">
                    {c.label ?? c.param}
                    {c.implied && (
                      <span className="block text-[10px] text-muted">{t("assistant.change.implied")}</span>
                    )}
                  </td>
                  <td className="pe-1 align-top text-muted">
                    <Value v={c.from} />
                  </td>
                  <td className="pe-1 align-top">
                    {editing ? (
                      <input
                        className="input !h-6 !py-0 text-xs"
                        defaultValue={Array.isArray(c.to) ? c.to.join(", ") : String(c.to ?? "")}
                        onChange={(e) => setDraft((d) => ({ ...d, [i]: e.target.value }))}
                        aria-label={t("assistant.change.newValue", { name: c.label ?? c.param })}
                        data-testid={`change-edit-${c.param}`}
                      />
                    ) : (
                      <>
                        <span aria-hidden className="me-1 text-muted">
                          →
                        </span>
                        <Value v={c.to} />
                      </>
                    )}
                  </td>
                </>
              ) : (
                <td colSpan={3} className="align-top">
                  {t(`assistant.change.op.${c.op}`, {
                    source: label(c.source ?? c.node?.inputs?.[0]?.source),
                    target: label(c.target),
                    name: c.label ?? c.node?.type,
                  })}
                </td>
              )}
              <td className="w-4 align-top">
                {c.ok === false ? (
                  <CircleX
                    size={13}
                    className="text-[var(--color-err-text)]"
                    aria-label={t("assistant.change.invalid")}
                  />
                ) : (
                  <CircleCheck
                    size={13}
                    className="text-[var(--color-ok-text,var(--color-accent-text))]"
                    aria-label={t("assistant.change.ok")}
                  />
                )}
              </td>
              {issueFor(i).length > 0 && (
                <td className="sr-only">
                  {issueFor(i)
                    .map((x) => x.message)
                    .join("; ")}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {(cs.issues.length > 0 || general.length > 0) && (
        <ul role="alert" className="space-y-0.5 text-[var(--color-err-text)]" data-testid="change-issues">
          {cs.issues.map((x, i) => (
            <li key={i} className="flex items-start gap-1">
              <AlertTriangle size={12} className="mt-0.5 shrink-0" aria-hidden />
              {x.message}
            </li>
          ))}
        </ul>
      )}
      {Object.entries(cs.summary ?? {}).map(([id, v]) => (
        <p key={id} data-testid="change-summary">
          {t("assistant.change.rows", {
            name: label(id),
            before: v.rows_before,
            after: v.rows_after,
            colsBefore: v.cols_before,
            colsAfter: v.cols_after,
          })}
        </p>
      ))}
      {removed.length > 0 && (
        <p data-testid="change-structure">
          {t("assistant.change.removes", {
            names: removed.map((c) => label(c.node_id)).join(", "),
            count: s.edges.filter((e) =>
              removed.some((c) => c.node_id === e.source || c.node_id === e.target),
            ).length,
          })}
        </p>
      )}
      {cs.downstream.length > 0 && cs.impact !== "cosmetic" && (
        <p className="text-muted" data-testid="change-downstream">
          {t("assistant.change.downstream", { names: cs.downstream.map((id) => label(id)).join(", ") })}
        </p>
      )}
      {error && (
        <p role="alert" className="text-[var(--color-err-text)]">
          {error}
        </p>
      )}

      {status === "pending" && (
        <div className="space-y-1.5">
          {confirm && (
            <p
              className="rounded border border-[var(--color-warn)] p-1.5"
              role="alert"
              data-testid="change-confirm-text"
            >
              {t(
                cs.impact === "data" ? "assistant.change.confirmData" : "assistant.change.confirmStructure",
                {
                  count: cs.downstream.length,
                },
              )}
            </p>
          )}
          <div className="flex flex-wrap gap-1.5">
            {editing ? (
              <>
                <button
                  type="button"
                  className="btn btn-primary !py-0.5 text-xs"
                  onClick={() => void recheck()}
                  disabled={busy}
                  data-testid="change-recheck"
                >
                  <Check size={12} aria-hidden /> {t("assistant.change.check")}
                </button>
                <button type="button" className="btn !py-0.5 text-xs" onClick={() => setEditing(false)}>
                  {t("guide.dismiss")}
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  className="btn btn-primary !py-0.5 text-xs"
                  onClick={apply}
                  disabled={!cs.valid || busy}
                  data-testid={confirm ? "change-confirm" : "change-apply"}
                >
                  <Check size={12} aria-hidden />{" "}
                  {t(confirm ? "assistant.change.confirm" : "assistant.change.apply")}
                </button>
                {cs.changes.some((c) => c.op === "set") && (
                  <button
                    type="button"
                    className="btn !py-0.5 text-xs"
                    onClick={() => setEditing(true)}
                    data-testid="change-edit"
                  >
                    <Pencil size={12} aria-hidden /> {t("assistant.change.edit")}
                  </button>
                )}
                <button
                  type="button"
                  className="btn !py-0.5 text-xs"
                  onClick={() => {
                    setConfirm(false);
                    props.onChange(cs, "rejected");
                  }}
                  data-testid="change-reject"
                >
                  <X size={12} aria-hidden /> {t("assistant.change.reject")}
                </button>
              </>
            )}
          </div>
        </div>
      )}
      {status === "applied" && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className="flex items-center gap-1 font-semibold text-[var(--color-ok-text,var(--color-accent-text))]"
            data-testid="change-applied"
          >
            <CircleCheck size={12} aria-hidden /> {t("assistant.change.applied")}
          </span>
          {s.past[s.past.length - 1]?.label === `change:${cs.intent}` && (
            <button
              type="button"
              className="btn !py-0.5 text-xs"
              onClick={() => {
                s.undo(); // the change was the last step: undo it and offer the card again
                props.onChange(cs, "pending");
              }}
              data-testid="change-undo"
            >
              <Undo2 size={12} aria-hidden /> {t("assistant.change.undo")}
            </button>
          )}
          {cs.extend && cs.extend.nodes.length > 0 && (
            <button
              type="button"
              className="btn !py-0.5 text-xs"
              onClick={() => props.onExtend(cs)}
              data-testid="change-extend"
            >
              {t("assistant.change.extend", {
                count: cs.extend.nodes.length,
                names: cs.extend.nodes.map((id) => label(id)).join(", "),
              })}
            </button>
          )}
        </div>
      )}
      {status === "rejected" && (
        <p className="text-muted" data-testid="change-rejected">
          {t("assistant.change.rejected")}
        </p>
      )}
    </section>
  );
}
