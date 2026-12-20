import { Bot, History, RotateCcw, User, Wand2, X } from "lucide-react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import type { NodeManifest } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { nodeName } from "./nodeMeta";

/** Human-readable label of a history entry ("add:stats.t_test_independent" → "Added Compare two groups"). */
export function describe(label: string, t: TFunction, manifests: Record<string, NodeManifest>): string {
  const [kind, ...rest] = label.split(":");
  const arg = rest.join(":");
  switch (kind) {
    case "add":
    case "remove":
    case "custom":
      return t(`history.${kind}`, { name: nodeName(t, manifests[arg], arg) });
    case "params":
      return t("history.params", { id: arg });
    case "ai":
      return t("history.ai", { question: arg });
    case "change":
      return t("history.change", { intent: arg });
    case "fix":
      return t("history.fix");
    case "template":
      return t("history.template", { name: arg });
    default:
      return t(`history.${kind}`, { defaultValue: kind });
  }
}

/** Time-travel history (§7.15): every human and AI action, restorable (restoring is itself undoable). */
export function HistoryPanel({ onClose, docked = false }: { onClose?: () => void; docked?: boolean }) {
  const { t, i18n } = useTranslation();
  const s = useWorkflow();
  const time = (at: number) =>
    new Date(at).toLocaleTimeString(i18n.language, { hour: "2-digit", minute: "2-digit" });
  const Frame = docked ? "div" : "aside";
  return (
    <Frame
      className={docked ? "flex h-full flex-col" : "surface flex w-72 shrink-0 flex-col border-s border-base"}
      aria-label={docked ? undefined : t("history.title")}
      data-testid="history-panel"
    >
      {!docked && (
        <header className="flex items-center gap-2 border-b border-base px-3 py-2">
          <History size={15} aria-hidden />
          <h2 className="flex-1 text-sm font-semibold">{t("history.title")}</h2>
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </header>
      )}
      <ol className="flex-1 overflow-auto p-2 text-xs">
        <li className="mb-1 rounded-lg bg-[var(--color-accent-soft)] px-2 py-1.5 font-semibold">
          {t("history.now")}
        </li>
        {s.past
          .map((h, i) => ({ h, i }))
          .reverse()
          .map(({ h, i }) => (
            <li
              key={`${i}-${h.at}`}
              className="group flex items-start gap-2 rounded-lg px-2 py-1.5 hover:bg-[var(--surface-3)]"
            >
              {h.actor === "parser" ? (
                <Wand2
                  size={13}
                  className="mt-0.5 shrink-0 text-[var(--color-accent-text)]"
                  aria-label={t("history.byParser")}
                />
              ) : h.actor === "ai" ? (
                <Bot
                  size={13}
                  className="mt-0.5 shrink-0 text-[var(--color-accent-text)]"
                  aria-label={t("history.byAi")}
                />
              ) : (
                <User size={13} className="mt-0.5 shrink-0 text-muted" aria-label={t("history.byYou")} />
              )}
              <span className="flex-1" dir="auto">
                {describe(h.label, t, s.manifests)}
                <span className="block text-[10px] text-muted">{time(h.at)}</span>
              </span>
              <button
                type="button"
                className="opacity-0 transition group-hover:opacity-100 focus:opacity-100"
                onClick={() => s.restore(i)}
                title={t("history.restore")}
                aria-label={t("history.restore")}
              >
                <RotateCcw size={13} aria-hidden />
              </button>
            </li>
          ))}
        {s.past.length === 0 && <li className="px-2 py-3 text-muted">{t("history.empty")}</li>}
      </ol>
    </Frame>
  );
}
