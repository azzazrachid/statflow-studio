/**
 * OpenCode coding agent (ADR 0029, Preview). OpenCode is an optional external tool: StatFlow starts it only
 * here and stops it when idle. Every file change or command it wants arrives as an approval card ("allow
 * once" or "refuse"; there is no "always"). Hosted models need consent, and their data terms are shown.
 */
import { Bot, Check, Send, Square, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { AgentEvent, AgentModel, ModelTerms, SharingLevel, WsStatus } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { errorCode, errorText } from "./CodeTab";

type Item =
  | { kind: "you"; text: string }
  | { kind: "text"; text: string }
  | { kind: "tool"; id: string; title: string; tool: string; status: string }
  | { kind: "permission"; id: string; tool: string; title: string; detail: unknown; decided?: boolean }
  | { kind: "end"; text: string; error?: boolean };

function detailText(detail: unknown): { path?: string; body?: string } {
  if (!detail || typeof detail !== "object") return { body: detail == null ? undefined : String(detail) };
  const d = detail as Record<string, unknown>;
  const path = (d.path ?? d.filePath ?? d.file) as string | undefined;
  const body = (d.content ?? d.command ?? d.newString ?? d.patch ?? d.diff) as string | undefined;
  return { path, body: body ?? (path ? undefined : JSON.stringify(detail, null, 2)) };
}

export function AgentPanel({
  ws,
  status,
  onStatus,
  onFilesChanged,
}: {
  ws: string;
  status: WsStatus | null;
  onStatus: (s: WsStatus) => void;
  onFilesChanged: () => void;
}) {
  const { t } = useTranslation();
  const sharing = useWorkflow((s) => (s.ui.sharing as SharingLevel | undefined) ?? "metadata");
  const [models, setModels] = useState<AgentModel[]>([]);
  const [model, setModel] = useState(status?.opencode_model ?? "");
  const [showAll, setShowAll] = useState(false);
  const [consent, setConsent] = useState(false);
  const [items, setItems] = useState<Item[]>([]);
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => setModel((m) => m || status?.opencode_model || ""), [status?.opencode_model]);

  const visible = useMemo(
    () => models.filter((m) => showAll || m.terms !== "check_terms" || m.id === model),
    [models, showAll, model],
  );
  const terms: ModelTerms | null = models.find((m) => m.id === model)?.terms ?? null;

  if (!status) return <p className="text-muted">{t("workspace.agent.loading")}</p>;
  if (!status.opencode.found)
    return (
      <div className="space-y-2" data-testid="agent-missing">
        <p className="font-semibold">{t("workspace.agent.missingTitle")}</p>
        <p>{t("workspace.agent.missingBody")}</p>
        <p className="text-muted">{t("workspace.agent.missingWhy")}</p>
        <button
          type="button"
          className="btn !py-0.5 text-xs"
          onClick={() => api.wsStatus(ws).then(onStatus)}
          data-testid="agent-recheck"
        >
          {t("workspace.agent.recheck")}
        </button>
      </div>
    );

  if (status.opencode.supported === false)
    return (
      <div className="space-y-2" data-testid="agent-unsupported">
        <p className="font-semibold">
          {t("workspace.agent.unsupportedTitle", { version: status.opencode.version })}
        </p>
        <p>{t("workspace.agent.unsupportedBody")}</p>
        <button
          type="button"
          className="btn !py-0.5 text-xs"
          onClick={() => api.wsStatus(ws).then(onStatus)}
          data-testid="agent-recheck"
        >
          {t("workspace.agent.recheck")}
        </button>
      </div>
    );

  const start = async () => {
    setStarting(true);
    setError(null);
    try {
      const out = await api.agentStart(ws, "", sharing);
      setModels(out.models);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setStarting(false);
    }
  };

  const choose = async (id: string) => {
    setModel(id);
    const m = models.find((x) => x.id === id);
    if (m && m.terms !== "local" && !status.hosted_consent) setConsent(true);
    await api.saveGuideSettings({ opencode_model: id }).catch(() => undefined);
  };

  const agree = async () => {
    await api.saveGuideSettings({ opencode_hosted_consent: true });
    onStatus({ ...status, hosted_consent: true });
    setConsent(false);
  };

  const onEvent = (e: AgentEvent) => {
    setItems((list) => {
      const last = list[list.length - 1];
      switch (e.type) {
        case "text":
          if (last?.kind === "text")
            return [...list.slice(0, -1), { kind: "text", text: last.text + e.text }];
          return [...list, { kind: "text", text: e.text }];
        case "tool":
          return [...list, { kind: "tool", id: e.id, title: e.title, tool: e.kind, status: e.status }];
        case "tool_update":
          return list.map((i) => (i.kind === "tool" && i.id === e.id ? { ...i, status: e.status } : i));
        case "permission":
          return [...list, { kind: "permission", id: e.id, tool: e.kind, title: e.title, detail: e.detail }];
        case "permission_done":
          return list.map((i) => (i.kind === "permission" && i.id === e.id ? { ...i, decided: true } : i));
        case "done":
          return [...list, { kind: "end", text: t("workspace.agent.done", { reason: e.stop_reason }) }];
        case "error":
          return [...list, { kind: "end", text: e.message, error: true }];
        default:
          return list;
      }
    });
  };

  const send = async () => {
    const text = prompt.trim();
    if (!text || running) return;
    setPrompt("");
    setError(null);
    setItems((list) => [...list, { kind: "you", text }]);
    setRunning(true);
    abort.current = new AbortController();
    try {
      await api.agentStream({ ws, model, sharing, prompt: text }, onEvent, abort.current.signal);
    } catch (e) {
      const code = errorCode(e);
      if (code === "consent_needed") setConsent(true);
      setItems((list) => [...list, { kind: "end", text: errorText(e), error: true }]);
    } finally {
      setRunning(false);
      onFilesChanged();
    }
  };

  const decide = async (id: string, allow: boolean) => {
    setItems((list) =>
      list.map((i) => (i.kind === "permission" && i.id === id ? { ...i, decided: true } : i)),
    );
    await api.agentDecide(ws, id, allow).catch((e) => setError(errorText(e)));
  };

  return (
    <div className="flex h-full flex-col gap-2" data-testid="agent-panel">
      <div className="flex flex-wrap items-center gap-2">
        <Bot size={14} aria-hidden />
        <span className="text-muted">
          OpenCode {status.opencode.version}
          {status.opencode.tested === false && ` · ${t("workspace.agent.untested")}`}
        </span>
        {models.length === 0 ? (
          <button
            type="button"
            className="btn !py-0.5 text-xs"
            onClick={start}
            disabled={starting}
            data-testid="agent-start"
          >
            {starting ? t("workspace.agent.starting") : t("workspace.agent.start")}
          </button>
        ) : (
          <>
            <select
              className="input !w-auto !py-0.5 text-xs"
              value={model}
              onChange={(e) => void choose(e.target.value)}
              aria-label={t("workspace.agent.model")}
              data-testid="agent-model"
            >
              <option value="">{t("workspace.agent.chooseModel")}</option>
              {visible.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} — {t(`workspace.agent.terms.${m.terms}`)}
                </option>
              ))}
            </select>
            <label className="inline-flex items-center gap-1">
              <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} />
              {t("workspace.agent.showAll")}
            </label>
          </>
        )}
      </div>
      {terms && (
        <p className="text-muted" data-testid="agent-terms">
          {t(`workspace.agent.termsLong.${terms}`, { date: status.terms_checked })}
          {sharing !== "full" && ` ${t("workspace.agent.dataDenied")}`}
        </p>
      )}
      {status.hosted_consent && (
        <button
          type="button"
          className="btn self-start !py-0.5 text-xs"
          onClick={async () => {
            await api.saveGuideSettings({ opencode_hosted_consent: false });
            onStatus({ ...status, hosted_consent: false });
            if (terms && terms !== "local") setConsent(true);
          }}
          data-testid="agent-withdraw"
        >
          {t("workspace.agent.withdraw")}
        </button>
      )}
      {consent && (
        <div
          className="space-y-2 rounded-md border border-[var(--color-warn)] p-2"
          data-testid="agent-consent"
        >
          <p className="font-semibold">{t("workspace.agent.consentTitle")}</p>
          <p>{t("workspace.agent.consentBody")}</p>
          <div className="flex gap-2">
            <button
              type="button"
              className="btn btn-primary !py-0.5 text-xs"
              onClick={agree}
              data-testid="agent-agree"
            >
              {t("workspace.agent.agree")}
            </button>
            <button
              type="button"
              className="btn !py-0.5 text-xs"
              onClick={() => (setConsent(false), setModel(""))}
            >
              {t("workspace.agent.decline")}
            </button>
          </div>
        </div>
      )}
      {error && <p className="text-[var(--color-err)]">{error}</p>}
      <div
        className="min-h-0 flex-1 space-y-1.5 overflow-auto"
        aria-live="polite"
        data-testid="agent-transcript"
      >
        {items.length === 0 && models.length > 0 && <p className="text-muted">{t("workspace.agent.hint")}</p>}
        {items.map((i, n) => {
          if (i.kind === "you")
            return (
              <p key={n} className="rounded bg-[var(--surface-3)] p-1.5">
                {i.text}
              </p>
            );
          if (i.kind === "text")
            return (
              <p key={n} className="whitespace-pre-wrap">
                {i.text}
              </p>
            );
          if (i.kind === "tool")
            return (
              <p key={n} className="text-muted font-mono">
                {i.tool} · {i.title} · {i.status}
              </p>
            );
          if (i.kind === "end")
            return (
              <p key={n} className={i.error ? "text-[var(--color-err)]" : "text-muted italic"}>
                {i.text}
              </p>
            );
          const d = detailText(i.detail);
          return (
            <div
              key={n}
              className="space-y-1 rounded-md border border-[var(--color-accent)] p-2"
              data-testid="agent-permission"
            >
              <p className="font-semibold">
                {t(
                  `workspace.agent.ask.${i.tool === "execute" ? "execute" : i.tool === "read" ? "read" : "edit"}`,
                )}
              </p>
              {d.path && <p className="font-mono">{d.path}</p>}
              {d.body && (
                <pre className="max-h-48 overflow-auto rounded bg-[var(--surface-3)] p-1.5">{d.body}</pre>
              )}
              {i.decided ? (
                <p className="text-muted">{t("workspace.agent.decided")}</p>
              ) : (
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="btn btn-primary !py-0.5 text-xs"
                    onClick={() => decide(i.id, true)}
                    data-testid="agent-allow"
                  >
                    <Check size={13} aria-hidden /> {t("workspace.agent.allowOnce")}
                  </button>
                  <button
                    type="button"
                    className="btn !py-0.5 text-xs"
                    onClick={() => decide(i.id, false)}
                    data-testid="agent-refuse"
                  >
                    <X size={13} aria-hidden /> {t("workspace.agent.refuse")}
                  </button>
                </div>
              )}
            </div>
          );
        })}
      </div>
      {models.length > 0 && (
        <div className="flex items-end gap-2">
          <textarea
            className="input min-h-[2.5rem] flex-1 text-xs"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder={t("workspace.agent.placeholder")}
            aria-label={t("workspace.agent.placeholder")}
            disabled={!model || consent}
            data-testid="agent-prompt"
          />
          {running ? (
            <button
              type="button"
              className="btn !py-1 text-xs"
              onClick={() => void api.agentCancel(ws)}
              data-testid="agent-stop"
            >
              <Square size={13} aria-hidden /> {t("workspace.agent.stop")}
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary !py-1 text-xs"
              onClick={send}
              disabled={!model || consent || !prompt.trim()}
              data-testid="agent-send"
            >
              <Send size={13} aria-hidden /> {t("workspace.agent.send")}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
