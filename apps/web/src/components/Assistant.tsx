import {
  AlertTriangle,
  Bot,
  Check,
  Cloud,
  Download,
  HardDrive,
  Loader2,
  Send,
  Settings2,
  ShieldCheck,
  Square,
  Trash2,
  User,
  X,
} from "lucide-react";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type {
  AgentEstimate,
  AgentMessage,
  Debate,
  SavedDebate,
  ChangeSet,
  ChatTurn,
  GuideResponse,
  Pitfall,
  Plan,
  PrivacyReport,
  ProviderErrorInfo,
  ProviderKind,
  ProviderStatus,
  SharingLevel,
  StoryPart,
} from "../api/types";
import { mentionedIds } from "../lib/mentions";
import { downloadText } from "../lib/platform";
import { useDock } from "../store/dock";
import { useWorkflow } from "../store/workflow";
import { ChangeSetCard } from "./ChangeSetCard";
import { ChecksCard } from "./ChecksCard";
import { duration } from "./AgentsSettings";
import { RecommendationCard } from "./RecommendationCard";
import { nodeLabel } from "./Dock";
import { GlossaryText } from "./Glossary";
import { LEVELS, Option, PitfallList, PlanCard, Story, useDataColumns } from "./GuidePanel";
import { MentionInput } from "./MentionInput";
import { nodeName } from "./nodeMeta";

function fmtValue(v: unknown): string {
  if (Array.isArray(v)) return v.join(", ");
  if (v === null || v === undefined || v === "") return "—";
  return String(v);
}

const PROVIDERS: ProviderKind[] = ["off", "opencode", "ollama"];
const SHARING: SharingLevel[] = ["metadata", "sample", "full"];
const DOT: Record<ProviderStatus["status"], string> = {
  connected: "bg-[var(--color-ok)]",
  slow: "bg-[var(--color-warn)]",
  offline: "bg-[var(--color-err)]",
  off: "bg-[var(--border-strong,#9ca3af)]",
};
const NO_TURNS: ChatTurn[] = [];
const NO_DEBATES: SavedDebate[] = [];
// "sample" sharing asks once per session (brief §3.3); the answer is not saved anywhere
let sampleAllowedThisSession = false;

/** Context window as people read it: 32768 → "32k". */
export function formatContext(n: number | null | undefined): string | null {
  if (!n) return null;
  return n >= 1000 ? `${Math.round(n / 1024)}k` : String(n);
}

/** Splits text on node ids so references can be clicked (select and centre the node). */
export function splitNodeRefs(text: string, ids: string[]): { text: string; node?: string }[] {
  const known = ids.filter((id) => id.length >= 2).sort((a, b) => b.length - a.length);
  if (!known.length) return [{ text }];
  const escaped = known.map((id) => id.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp(`(?<![\\w])(${escaped.join("|")})(?![\\w])`, "g");
  const out: { text: string; node?: string }[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    if (m.index! > last) out.push({ text: text.slice(last, m.index) });
    out.push({ text: m[0], node: m[0] });
    last = m.index! + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

function MessageText({ text }: { text: string }) {
  const { t } = useTranslation();
  const nodes = useWorkflow((s) => s.nodes);
  const manifests = useWorkflow((s) => s.manifests);
  const parts = useMemo(() => {
    const raw = splitNodeRefs(
      text,
      nodes.map((n) => n.id),
    );
    // "@hist_1" and "#ttest.result": the chip replaces the sigil
    return raw.map((p, i) =>
      !p.node && raw[i + 1]?.node && /[@#]$/.test(p.text) ? { ...p, text: p.text.slice(0, -1) } : p,
    );
  }, [text, nodes]);
  const highlight = useDock((d) => d.setHighlight);
  return (
    <>
      {parts.map((p, i) =>
        p.node ? (
          <button
            key={i}
            type="button"
            className="rounded bg-[var(--color-accent-soft)] px-1 font-medium text-[var(--color-accent-text)] underline-offset-2 hover:underline"
            onClick={() => useDock.getState().centreOn(p.node!)}
            onMouseEnter={() => highlight(p.node!)}
            onMouseLeave={() => highlight(null)}
            onFocus={() => highlight(p.node!)}
            onBlur={() => highlight(null)}
            title={t("assistant.goToNode", {
              name: nodeLabel(
                t,
                nodes.find((n) => n.id === p.node),
                manifests,
              ),
            })}
            data-testid={`node-ref-${p.node}`}
          >
            {nodeLabel(
              t,
              nodes.find((n) => n.id === p.node),
              manifests,
            )}
          </button>
        ) : (
          <Fragment key={i}>
            <GlossaryText text={p.text} />
          </Fragment>
        ),
      )}
    </>
  );
}

// ----------------------------------------------------------------------------- model bar
function useProviderStatus(): [ProviderStatus | null, (refresh?: boolean) => void] {
  const [status, setStatus] = useState<ProviderStatus | null>(null);
  const load = useCallback((refresh = false) => {
    void api
      .providerStatus(undefined, refresh)
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);
  useEffect(() => {
    load();
    const timer = setInterval(() => load(), 30000); // the dot follows the server (offline, slow, back)
    return () => clearInterval(timer);
  }, [load]);
  return [status, load];
}

function ModelBar(props: {
  status: ProviderStatus | null;
  reload: (refresh?: boolean) => void;
  onSettings: () => void;
}) {
  const { t } = useTranslation();
  const { status, reload } = props;
  const [models, setModels] = useState<string[]>([]);
  const provider = status?.provider ?? "off";
  useEffect(() => {
    if (provider === "off") return setModels([]);
    void api
      .providerModels(provider)
      .then((r) => setModels(r.models))
      .catch(() => setModels([]));
  }, [provider]);
  const choose = async (patch: Record<string, unknown>) => {
    await api.saveGuideSettings(patch);
    reload(true);
  };
  const caps = status?.capabilities ?? {};
  const ctx = formatContext(caps.context_window);
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs" data-testid="model-bar">
      <select
        className="input !w-auto !py-0.5 text-xs"
        value={provider}
        onChange={(e) => void choose({ provider: e.target.value })}
        aria-label={t("assistant.provider")}
        data-testid="provider-select"
      >
        {[...PROVIDERS, ...(PROVIDERS.includes(provider) ? [] : [provider])].map((p) => (
          <option key={p} value={p}>
            {t(`ai.${p}`)}
          </option>
        ))}
      </select>
      {provider !== "off" && (
        <select
          className="input !w-auto max-w-44 !py-0.5 text-xs"
          value={status?.model ?? ""}
          onChange={(e) => void choose({ [`${provider}_model`]: e.target.value })}
          aria-label={t("ai.model")}
          data-testid="model-select"
        >
          {[...new Set([status?.model ?? "", ...models])].filter(Boolean).map((m) => (
            <option key={m}>{m}</option>
          ))}
          {!status?.model && !models.length && (
            <option value="" disabled>
              {t("assistant.noModel")}
            </option>
          )}
        </select>
      )}
      <span
        className="flex items-center gap-1"
        data-testid="provider-status"
        title={status?.detail ?? undefined}
        data-status={status?.status ?? "off"}
      >
        <span className={`h-2 w-2 rounded-full ${DOT[status?.status ?? "off"]}`} aria-hidden />
        {t(`assistant.status.${status?.status ?? "off"}`)}
        {status?.code === "model_missing" && (
          <span className="text-muted">· {t("assistant.modelMissing")}</span>
        )}
      </span>
      {status?.status === "offline" && status.detail && (
        <span
          className="max-w-80 truncate text-[var(--color-err-text)]"
          title={status.detail}
          data-testid="provider-detail"
        >
          · {status.detail}
        </span>
      )}
      {provider !== "off" &&
        (status?.leaves_machine ? (
          <span className="flex items-center gap-0.5 text-muted" title={t("assistant.online")}>
            <Cloud size={12} aria-hidden /> {t("assistant.onlineShort")}
          </span>
        ) : (
          <span className="flex items-center gap-0.5 text-muted" title={t("assistant.local")}>
            <HardDrive size={12} aria-hidden /> {t("assistant.localShort")}
          </span>
        ))}
      {ctx && (
        <span
          className="rounded border border-base px-1"
          title={t("assistant.contextHint")}
          data-testid="context-window"
        >
          {t("assistant.context", { n: ctx })}
        </span>
      )}
      {caps.tools && <span className="rounded border border-base px-1">{t("assistant.badges.tools")}</span>}
      {caps.structured && (
        <span className="rounded border border-base px-1">{t("assistant.badges.structured")}</span>
      )}
      <span
        className="rounded bg-[var(--color-accent-soft)] px-1 font-medium text-[var(--color-accent-text)]"
        title={t(`assistant.modeHint.${status?.mode ?? "off"}`)}
        data-testid="assistant-mode"
        data-mode={status?.mode ?? "off"}
      >
        {t(`assistant.mode.${status?.mode ?? "off"}`)}
      </span>
      <button
        type="button"
        className="btn ms-auto !px-1.5 !py-0.5"
        onClick={props.onSettings}
        title={t("guide.settings")}
        aria-label={t("guide.settings")}
        data-testid="assistant-settings"
      >
        <Settings2 size={13} aria-hidden />
      </button>
    </div>
  );
}

// ----------------------------------------------------------------------------- sharing level
function SharingSelect({ cloud }: { cloud: boolean }) {
  const { t } = useTranslation();
  const sharing = useWorkflow((s) => (s.ui.sharing as SharingLevel | undefined) ?? "metadata");
  const setUi = useWorkflow((s) => s.setUi);
  const [asking, setAsking] = useState<SharingLevel | null>(null);
  const pick = (level: SharingLevel) => {
    if (level === "sample" && !sampleAllowedThisSession) return setAsking("sample");
    if (level === "full") return setAsking("full");
    setUi({ sharing: level });
  };
  return (
    <div className="text-xs">
      <label className="flex items-center gap-1.5">
        <ShieldCheck size={13} aria-hidden />
        <span className="text-muted">{t("assistant.sharing.label")}</span>
        <select
          className="input !w-auto !py-0.5 text-xs"
          value={sharing}
          onChange={(e) => pick(e.target.value as SharingLevel)}
          data-testid="sharing-select"
        >
          {SHARING.map((l) => (
            <option key={l} value={l}>
              {t(`assistant.sharing.${l}`)}
            </option>
          ))}
        </select>
      </label>
      {asking && (
        <div
          className="surface-2 mt-1 space-y-1 rounded-lg border border-base p-2"
          role="group"
          data-testid="sharing-confirm"
        >
          <p>{t(`assistant.sharing.${asking}Ask`)}</p>
          {asking === "full" && cloud && (
            <p className="flex items-start gap-1 text-[var(--color-warn-text)]">
              <AlertTriangle size={13} className="mt-0.5 shrink-0" aria-hidden />{" "}
              {t("assistant.sharing.cloudWarning")}
            </p>
          )}
          <div className="flex gap-1">
            <button
              type="button"
              className="btn btn-primary !py-0.5 text-xs"
              onClick={() => {
                if (asking === "sample") sampleAllowedThisSession = true;
                setUi({ sharing: asking });
                setAsking(null);
              }}
              data-testid="sharing-allow"
            >
              {t("assistant.sharing.allow")}
            </button>
            <button type="button" className="btn !py-0.5 text-xs" onClick={() => setAsking(null)}>
              {t("guide.dismiss")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function PrivacyNote({ report }: { report?: PrivacyReport | Record<string, never> }) {
  const { t } = useTranslation();
  if (!report || !("masked" in report)) return null;
  const kinds = Object.entries(report.masked);
  if (!kinds.length && !report.hidden_columns.length) return null;
  return (
    <p className="flex items-start gap-1 text-[11px] text-muted" data-testid="privacy-note">
      <ShieldCheck size={12} className="mt-px shrink-0" aria-hidden />
      <span>
        {t("assistant.masked", {
          items: kinds.map(([k, n]) => t(`assistant.pii.${k}`, { count: n })).join(", ") || "—",
        })}
        {report.hidden_columns.length > 0 && (
          <> {t("assistant.hiddenColumns", { names: report.hidden_columns.join(", ") })}</>
        )}
      </span>
    </p>
  );
}

function ErrorBox(props: {
  error: ProviderErrorInfo;
  onSettings: () => void;
  onLocal: () => void;
  onRetry: () => void;
}) {
  const { t } = useTranslation();
  const { error } = props;
  const action =
    error.fix === "open_settings" || error.fix === "pull_model"
      ? { label: t(`assistant.fix.${error.fix}`), run: props.onSettings }
      : error.fix === "switch_local"
        ? { label: t("assistant.fix.switch_local"), run: props.onLocal }
        : error.fix === "retry"
          ? { label: t("assistant.fix.retry"), run: props.onRetry }
          : null;
  return (
    <div
      role="alert"
      className="rounded-lg border border-[var(--color-warn)] p-2 text-xs"
      data-testid="assistant-error"
      data-code={error.code}
    >
      <p>{error.message}</p>
      {action && (
        <button
          type="button"
          className="btn mt-1 !py-0.5 text-xs"
          onClick={action.run}
          data-testid="assistant-fix"
        >
          {action.label}
        </button>
      )}
    </div>
  );
}

// ----------------------------------------------------------------------------- assistant
export function Assistant({ onSettings, onReport }: { onSettings: () => void; onReport?: () => void }) {
  const { t, i18n } = useTranslation();
  const s = useWorkflow();
  const columns = useDataColumns();
  const focusTick = useDock((d) => d.focusTick);
  const [status, reloadStatus] = useProviderStatus();
  const turns = useWorkflow((st) => (st.ui.conversation as ChatTurn[] | undefined) ?? NO_TURNS);
  const keep = useWorkflow((st) => st.ui.keepConversation === true);
  const sharing = useWorkflow((st) => (st.ui.sharing as SharingLevel | undefined) ?? "metadata");
  const cli = status?.provider === "opencode";
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState("");
  const [steps, setSteps] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<GuideResponse | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [extras, setExtras] = useState<{ story: StoryPart[]; pitfalls: Pitfall[] } | null>(null);
  const [useContext, setUseContext] = useState(true);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [live, setLive] = useState<AgentMessage[] | null>(null);
  const [eta, setEta] = useState<AgentEstimate | null>(null);
  const [writing, setWriting] = useState<{ name: string; round: number } | null>(null);
  const kept = useWorkflow((st) => (st.ui.debates as SavedDebate[] | undefined) ?? NO_DEBATES);
  const turnRef = useRef<{ id: string; abort: AbortController; soft?: boolean } | null>(null);
  const [stopping, setStopping] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const hasData = useMemo(
    () => s.nodes.some((n) => s.manifests[n.data.type]?.category === "io"),
    [s.nodes, s.manifests],
  );
  const selected = s.nodes.find((n) => n.id === s.selectedId);
  const level =
    LEVELS[(Number(localStorage.getItem("statflow.explanationLevel") ?? 2) || 2) - 1] ?? "standard";

  useEffect(() => {
    if (focusTick) inputRef.current?.focus();
  }, [focusTick]);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [turns.length, draft]);

  const setTurns = (next: ChatTurn[]) => s.setUi({ conversation: next }, { quiet: !keep });
  const addTurns = (...more: ChatTurn[]) =>
    setTurns([...((useWorkflow.getState().ui.conversation as ChatTurn[] | undefined) ?? []), ...more]);

  /** Keep a debate for the report appendix (`ui.debates`, saved with the project) or take it out. */
  const keepDebate = (debate: SavedDebate, keep: boolean) => {
    const all = (useWorkflow.getState().ui.debates as SavedDebate[] | undefined) ?? [];
    const rest = all.filter((d) => d.id !== debate.id);
    s.setUi({ debates: keep ? [...rest, debate] : rest });
  };

  /** "/debate <question>" (Preview, ADR 0028): agents discuss the method; the Advisor has the final word. */
  const debate = async (question_: string, typed: string) => {
    addTurns({ role: "user", content: typed, at: Date.now() });
    setQuestion("");
    if (!question_) {
      addTurns({ role: "assistant", content: t("agents.needQuestion"), at: Date.now() });
      return;
    }
    setBusy(true);
    setError(null);
    setRes(null);
    setLive([]);
    setWriting(null);
    const id = crypto.randomUUID?.() ?? String(Date.now());
    const abort = new AbortController();
    turnRef.current = { id, abort, soft: true };
    setStopping(false);
    setEta(null);
    // the time estimate for this data and question (engine, measured speed when known); shown while it runs
    api.agentsEstimate(s.toWorkflow(), question_).then(
      (e) => e.roles.length && setEta(e),
      () => undefined,
    );
    try {
      let result: Debate | null = null;
      await api.agentsDebateStream(
        { workflow: s.toWorkflow(), question: question_, language: i18n.language, sharing, turn_id: id },
        (e) => {
          if (e.type === "message") {
            setLive((x) => [...(x ?? []), e.message]);
            setWriting(null);
          } else if (e.type === "thinking") setWriting({ name: e.name, round: e.round });
          else if (e.type === "error") setError(e.message);
          else if (e.type === "done") result = e.result;
        },
        abort.signal,
      );
      if (result) {
        const r: Debate = result;
        const saved: SavedDebate = { ...r, id, at: Date.now() };
        keepDebate(saved, true); // in the report appendix unless the user unticks it
        s.setJourney({ question: question_ });
        const cs = r.card.change_set;
        addTurns({
          role: "assistant",
          content: r.card.summary,
          at: Date.now(),
          provider: r.provider ?? "off",
          model: r.model ?? undefined,
          debate: saved,
          ...(cs ? { changeSet: { ...cs, actor: "ai" as const }, status: "pending" as const } : {}),
        });
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
      setLive(null);
      setWriting(null);
      setStopping(false);
      turnRef.current = null;
    }
  };

  /** "/build <goal>" (Stage 7): the Advisor designs a whole workflow; it comes back as one change set. */
  const buildWorkflow = async (goal: string, typed: string) => {
    addTurns({ role: "user", content: typed, at: Date.now() });
    setQuestion("");
    if (!goal) {
      addTurns({ role: "assistant", content: t("agents.needQuestion"), at: Date.now() });
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const r = await api.guideBuild(s.toWorkflow(), goal);
      s.setJourney({ question: goal });
      addTurns({
        role: "assistant",
        content: r.summary,
        at: Date.now(),
        provider: "off",
        model: "rules",
        changeSet: { ...r.change_set, actor: "parser" as const },
        status: "pending" as const,
      });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const ask = async (opts: { plan?: Plan; method?: string; text?: string } = {}) => {
    const q = (opts.text ?? question).trim() || (opts.plan || opts.method ? s.question : "");
    if (!q || busy) return;
    const slash = /^\/debate(?:\s+([\s\S]*))?$/.exec(q);
    if (slash && !opts.plan && !opts.method) return debate((slash[1] ?? "").trim() || s.question || "", q);
    const build = /^\/build(?:\s+([\s\S]*))?$/.exec(q);
    if (build && !opts.plan && !opts.method) return buildWorkflow((build[1] ?? "").trim(), q);
    const history = turns.map((x) => ({ role: x.role, content: x.content }));
    const fresh = !opts.plan && !opts.method;
    setBusy(true);
    setError(null);
    setExtras(null);
    setDraft("");
    setSteps([]);
    if (fresh) {
      addTurns({ role: "user", content: q, at: Date.now() });
      setQuestion("");
    }
    useDock.getState().setPulse(
      mentionedIds(
        q,
        s.nodes.map((n) => n.id),
      ),
    );
    const id = crypto.randomUUID?.() ?? String(Date.now());
    const abort = new AbortController();
    turnRef.current = { id, abort };
    try {
      let result: GuideResponse | null = null;
      await api.guideAskStream(
        {
          workflow: s.toWorkflow(),
          question: q,
          language: i18n.language,
          level,
          plan: opts.plan ?? null,
          method: opts.method ?? null,
          history: fresh ? history : history.slice(0, -1),
          sharing,
          turn_id: id,
          context_node: useContext ? (selected?.id ?? null) : null,
        },
        (e) => {
          if (e.type === "delta") setDraft((d) => d + e.text);
          else if (e.type === "reset") setDraft("");
          else if (e.type === "step") setSteps((x) => [...x, e.tool]);
          else if (e.type === "mode") reloadStatus();
          else if (e.type === "error") setError(e.message);
          else if (e.type === "done") result = e.result;
        },
        abort.signal,
      );
      if (result) {
        const r: GuideResponse = result;
        setRes(r);
        setPlan(r.plan);
        s.setJourney({ question: q });
        if (r.ran) s.applyGuide(r.workflow, `ai:${q}`);
        if (r.command === "undo") s.undo();
        if (r.command === "report") onReport?.();
        const cs = r.change_set ?? undefined;
        let status: ChatTurn["status"] = cs ? "pending" : undefined;
        if (cs && cs.valid && cs.impact === "cosmetic" && useDock.getState().autoCosmetic) {
          s.applyChangeSet(cs, cs.actor ?? "ai"); // the user chose to apply cosmetic changes directly
          status = "applied";
        }
        if (r.message)
          addTurns({
            role: "assistant",
            content: r.message,
            at: Date.now(),
            provider: r.provider,
            model: r.model,
            ...(cs ? { changeSet: cs, status } : {}),
            ...(r.clarify ? { clarify: r.clarify } : {}),
            ...(r.checks ? { checks: r.checks } : {}),
            ...(r.warning ? { warning: r.warning } : {}),
          });
        if (r.error) reloadStatus();
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setDraft("");
      setBusy(false);
      useDock.getState().setPulse([]);
      turnRef.current = null;
    }
  };

  /** Update one turn (a diff card applied, rejected or edited); the assistant reports applied changes. */
  const updateTurn = (index: number, cs: ChangeSet, status: NonNullable<ChatTurn["status"]>) => {
    const all = (useWorkflow.getState().ui.conversation as ChatTurn[] | undefined) ?? [];
    const next = all.map((x, i) => (i === index ? { ...x, changeSet: cs, status } : x));
    if (status === "applied") {
      const names = cs.changes
        .map((c) =>
          c.op === "set"
            ? `${c.label ?? c.param}: ${fmtValue(c.from)} → ${fmtValue(c.to)}`
            : t(`assistant.change.op.${c.op}`, {
                source: c.source ?? c.node?.inputs?.[0]?.source ?? "",
                target: c.target ?? c.node_id ?? "",
                name: c.label ?? c.node?.type ?? "",
              }),
        )
        .join("; ");
      next.push({
        role: "assistant",
        content: t("assistant.change.done", { changes: names }),
        at: Date.now(),
      });
    }
    setTurns(next);
  };

  /** "Apply the same colour to the 3 other charts?": a new change set, validated, shown as its own card. */
  const extend = async (cs: ChangeSet) => {
    if (!cs.extend) return;
    try {
      const next = await api.validateChanges(
        s.toWorkflow(),
        { intent: t("assistant.change.extendIntent", { intent: cs.intent }), changes: cs.extend.changes },
        cs.extend.nodes,
      );
      addTurns({
        role: "assistant",
        content: t("assistant.change.extendAsk"),
        at: Date.now(),
        changeSet: { ...next, actor: cs.actor, extend: null },
        status: "pending",
      });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  };

  /** A clarifying question answered by a click: the same request, with the chosen node mentioned. */
  const choose = (index: number, id: string, phrase: string) => {
    const all = (useWorkflow.getState().ui.conversation as ChatTurn[] | undefined) ?? [];
    const original = [...all.slice(0, index)].reverse().find((x) => x.role === "user")?.content ?? "";
    const text = phrase.startsWith("@") ? original.replace(phrase, `@${id}`) : `@${id} ${original}`;
    void ask({ text });
  };

  const stop = () => {
    const turn = turnRef.current;
    if (!turn) return;
    void api.guideCancel(turn.id).catch(() => undefined);
    // a debate stops between two agent turns and still returns its card (marked "stopped by you")
    if (turn.soft) setStopping(true);
    else turn.abort.abort();
  };

  const approve = async () => {
    if (!res) return;
    setBusy(true);
    try {
      s.applyGuide(res.workflow, `ai:${s.question}`);
      s.setJourney({ plan });
      const ex = await api.guideExplain({ workflow: res.workflow, question: s.question, plan, level });
      addTurns({ role: "assistant", content: ex.message, at: Date.now(), provider: "off", model: "rules" });
      setExtras({ story: ex.story, pitfalls: ex.pitfalls });
      setRes({ ...res, needs_approval: false });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const exportChat = () => {
    const lines = [`# ${s.title}`, ""];
    for (const x of turns)
      lines.push(
        `**${t(x.role === "user" ? "assistant.you" : "assistant.title")}** — ${new Date(x.at).toLocaleString(i18n.language)}`,
        "",
        x.content,
        "",
      );
    downloadText(`${s.title} - ${t("assistant.title")}.md`, lines.join("\n"));
  };

  const chosen = res?.actions.find((a) => a.op === "add_node")?.node?.type;
  const unverified = res?.actions.filter((a) => a.op === "add_node" && a.node?.unverified) ?? [];
  const g = res?.grounding;
  const lastAssistant = turns.map((x) => x.role).lastIndexOf("assistant");

  return (
    <div className="flex h-full flex-col" data-testid="guide-panel" aria-label={t("guide.title")}>
      <div className="space-y-1 border-b border-base px-3 py-1.5">
        <ModelBar status={status} reload={reloadStatus} onSettings={onSettings} />
        <div className="flex flex-wrap items-start gap-2">
          <SharingSelect cloud={!!status?.leaves_machine} />
          <div className="ms-auto flex items-center gap-1 text-xs">
            <label className="flex items-center gap-1" title={t("assistant.keepHint")}>
              <input
                type="checkbox"
                checked={keep}
                onChange={(e) => s.setUi({ keepConversation: e.target.checked })}
                data-testid="keep-conversation"
              />
              {t("assistant.keep")}
            </label>
            <button
              type="button"
              className="btn !px-1.5 !py-0.5"
              onClick={exportChat}
              disabled={!turns.length}
              title={t("assistant.export")}
              aria-label={t("assistant.export")}
            >
              <Download size={13} aria-hidden />
            </button>
            <button
              type="button"
              className="btn !px-1.5 !py-0.5"
              onClick={() => setConfirmDelete(true)}
              disabled={!turns.length || busy}
              title={t("assistant.delete")}
              aria-label={t("assistant.delete")}
              data-testid="delete-conversation"
            >
              <Trash2 size={13} aria-hidden />
            </button>
          </div>
        </div>
        {confirmDelete && (
          <div
            className="surface-2 flex items-center gap-2 rounded-lg border border-base p-1.5 text-xs"
            role="group"
          >
            <span className="flex-1">{t("assistant.deleteAsk")}</span>
            <button
              type="button"
              className="btn !py-0.5 text-xs text-[var(--color-err-text)]"
              onClick={() => {
                setTurns([]);
                setRes(null);
                setExtras(null);
                setConfirmDelete(false);
              }}
              data-testid="delete-confirm"
            >
              {t("assistant.delete")}
            </button>
            <button type="button" className="btn !py-0.5 text-xs" onClick={() => setConfirmDelete(false)}>
              {t("guide.dismiss")}
            </button>
          </div>
        )}
      </div>

      <div
        className={`min-h-0 flex-1 overflow-auto ${
          cli ? "bg-[#0b0e11] p-2 font-mono text-xs text-[#d7e3dc]" : "space-y-3 p-3"
        }`}
        aria-live="polite"
        data-testid="assistant-log"
      >
        {cli && (
          <p className="mb-1 px-1 text-[11px] text-[#6d7a84]">
            <span className="text-[#7fd1a8]">$</span> opencode
            {status?.model ? ` --model ${status.model}` : ""}
          </p>
        )}
        {turns.length === 0 && !busy && (
          <p className={cli ? "px-1 text-[#6d7a84]" : "text-sm text-muted"}>
            {hasData ? t(cli ? "assistant.cliHint" : "assistant.empty") : t("guide.needData")}
          </p>
        )}
        {turns.map((x, i) => (
          <div
            key={`${x.at}-${i}`}
            className={
              cli
                ? "flex items-start gap-1 px-1 py-0.5"
                : `flex gap-2 ${x.role === "user" ? "justify-end" : ""}`
            }
          >
            {!cli && x.role === "assistant" && (
              <Bot size={16} className="mt-0.5 shrink-0 text-[var(--color-accent-text)]" aria-hidden />
            )}
            {cli && x.role === "user" && <span className="shrink-0 text-[#7fd1a8] select-none">❯</span>}
            <div
              className={
                cli
                  ? x.role === "user"
                    ? "min-w-0 flex-1 whitespace-pre-line text-[#7fd1a8]"
                    : "min-w-0 flex-1 space-y-1 whitespace-pre-line border-s border-[#22302a] ps-2 text-[#d7e3dc]"
                  : `max-w-[85%] rounded-xl px-3 py-1.5 text-sm leading-relaxed whitespace-pre-line ${
                      x.role === "user" ? "bg-[var(--color-accent-soft)]" : "surface-2"
                    }`
              }
              dir="auto"
              data-testid={i === lastAssistant ? "guide-message" : undefined}
            >
              {x.warning && (
                <p
                  className="mb-1 flex items-center gap-1 text-xs font-medium text-[var(--color-warn-text,var(--color-err-text))]"
                  data-testid="assistant-warning"
                  data-code={x.warning}
                >
                  <AlertTriangle size={13} aria-hidden />
                  {t(`assistant.warning.${x.warning}`)}
                </p>
              )}
              {x.debate ? (
                <RecommendationCard
                  debate={x.debate}
                  inReport={kept.some((d) => d.id === x.debate!.id)}
                  onReport={(keep) => keepDebate(x.debate!, keep)}
                />
              ) : x.checks ? (
                <ChecksCard
                  data={x.checks}
                  added={!!x.changeSet}
                  onAdd={() => x.checks?.add && updateTurn(i, x.checks.add, "pending")}
                />
              ) : (
                <MessageText text={x.content} />
              )}
              {x.clarify && (
                <div className="mt-1.5 flex flex-wrap gap-1" role="group" aria-label={t("assistant.choose")}>
                  {x.clarify.choices.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      className="btn !py-0.5 text-xs"
                      onClick={() => choose(i, c.id, x.clarify!.phrase)}
                      onMouseEnter={() => useDock.getState().setHighlight(c.id)}
                      onMouseLeave={() => useDock.getState().setHighlight(null)}
                      disabled={busy}
                      data-testid={`clarify-${c.id}`}
                    >
                      {c.label}
                    </button>
                  ))}
                </div>
              )}
              {x.changeSet && (
                <div className="mt-2 whitespace-normal">
                  <ChangeSetCard
                    changeSet={x.changeSet}
                    status={x.status ?? "pending"}
                    onChange={(cs, st) => updateTurn(i, cs, st)}
                    onExtend={(cs) => void extend(cs)}
                  />
                </div>
              )}
            </div>
            {!cli && x.role === "user" && (
              <User size={15} className="mt-1 shrink-0 text-muted" aria-label={t("assistant.you")} />
            )}
          </div>
        ))}
        {busy && (
          <div className="flex gap-2" data-testid="assistant-streaming">
            <Loader2
              size={16}
              className="mt-0.5 shrink-0 animate-spin text-[var(--color-accent-text)]"
              aria-hidden
            />
            <div className="space-y-1 text-sm">
              {steps.length > 0 && (
                <ul className="text-[11px] text-muted">
                  {steps.map((tool, i) => (
                    <li key={i}>{t(`assistant.tools.${tool}`, { defaultValue: tool })}</li>
                  ))}
                </ul>
              )}
              {live ? (
                <div data-testid="debate-live">
                  <ul className="space-y-0.5 text-xs">
                    {live.map((m, i) => (
                      <li key={i} dir="auto">
                        <span className="font-medium">{m.name}</span>
                        <span className="text-muted">
                          {" "}
                          ({t("agents.round", { n: m.round })}, {t(`agents.source.${m.source}`)}):
                        </span>{" "}
                        {m.claim}
                      </li>
                    ))}
                  </ul>
                  {eta && (
                    <p className="text-muted" data-testid="debate-eta">
                      {t("agents.estimate", {
                        min: duration(eta.seconds_min, t),
                        max: duration(eta.seconds_max, t),
                      })}
                    </p>
                  )}
                  <p className="text-muted">
                    {stopping
                      ? t("agents.stopping")
                      : writing
                        ? t("agents.writing", { name: writing.name, round: writing.round })
                        : t("agents.deciding")}
                  </p>
                </div>
              ) : draft ? (
                <p className="whitespace-pre-line" dir="auto">
                  {draft}
                </p>
              ) : (
                <p className="text-muted">{t("assistant.thinking")}</p>
              )}
            </div>
          </div>
        )}

        {res && !busy && (
          <div className="space-y-2">
            {res.note && <p className="text-xs text-muted">{res.note}</p>}
            {res.error && res.error.code !== "cancelled" && (
              <ErrorBox
                error={res.error}
                onSettings={onSettings}
                onLocal={() =>
                  void api.saveGuideSettings({ provider: "ollama" }).then(() => reloadStatus(true))
                }
                onRetry={() => {
                  const lastUser = [...turns].reverse().find((x) => x.role === "user");
                  if (lastUser) void ask({ text: lastUser.content });
                }}
              />
            )}
            <p className="flex items-center gap-1 text-[11px] text-muted" data-testid="grounding">
              <ShieldCheck size={12} aria-hidden />
              {res.provider === "off"
                ? t("guide.rulesOnly")
                : g && (g.fallback || g.regenerated)
                  ? t("guide.grounded.fixed", { count: g.ungrounded_before.length })
                  : t("guide.grounded.ok")}
            </p>
            <PrivacyNote report={res.privacy} />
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
                    onClick={() => void ask({ plan })}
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
                          plan.goal === "questionnaire" ? undefined : () => void ask({ plan, method: o.node })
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
            {extras && (
              <>
                <PitfallList pitfalls={extras.pitfalls} />
                <Story parts={extras.story} />
              </>
            )}
            {!extras && res.ran && <PitfallList pitfalls={res.pitfalls} />}
          </div>
        )}
        {error && (
          <p role="alert" className="rounded border border-[var(--color-err)] p-2 text-xs">
            {error}
          </p>
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void ask();
        }}
        className="space-y-1 border-t border-base p-2"
      >
        {selected && useContext && (
          <span
            className="inline-flex items-center gap-1 rounded-full border border-base px-2 py-0.5 text-[11px]"
            data-testid="context-chip"
          >
            {t("assistant.about", { name: nodeLabel(t, selected, s.manifests) })}
            <button
              type="button"
              onClick={() => setUseContext(false)}
              aria-label={t("assistant.removeContext")}
            >
              <X size={11} aria-hidden />
            </button>
          </span>
        )}
        {selected && !useContext && (
          <button
            type="button"
            className="text-[11px] text-muted underline"
            onClick={() => setUseContext(true)}
          >
            {t("assistant.addContext", { name: nodeLabel(t, selected, s.manifests) })}
          </button>
        )}
        <div className="flex items-end gap-2">
          {cli && (
            <span className="pb-2 font-mono text-sm text-[#7fd1a8] select-none" aria-hidden>
              ❯
            </span>
          )}
          <label htmlFor="guide-question" className="sr-only">
            {t("guide.ask")}
          </label>
          <MentionInput
            ref={inputRef}
            value={question}
            placeholder={t("assistant.placeholder")}
            onChange={setQuestion}
            onSubmit={() => void ask()}
            disabled={!hasData}
            className={
              cli
                ? "!border-[#22302a] !bg-[#0b0e11] font-mono !text-[#d7e3dc] placeholder:!text-[#6d7a84]"
                : undefined
            }
          />
          {busy ? (
            <button type="button" className="btn" onClick={stop} data-testid="assistant-stop">
              <Square size={13} aria-hidden /> {t("assistant.stop")}
            </button>
          ) : (
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!hasData || !question.trim()}
              data-testid="guide-ask"
              aria-label={t("guide.askButton")}
            >
              <Send size={14} aria-hidden />
              <span className="hidden sm:inline">{t("guide.askButton")}</span>
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
