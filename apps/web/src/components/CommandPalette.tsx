import { Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useWorkflow } from "../store/workflow";
import { nodeIcon, nodeName } from "./nodeMeta";

export interface Command {
  id: string;
  label: string;
  hint?: string;
  group: string;
  run: () => void;
}

/** Normalise for matching: case, accents and Arabic diacritics do not matter. */
export function fold(s: string): string {
  return s
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f\u064b-\u065f]/g, "");
}

export function matches(query: string, text: string): boolean {
  const words = fold(query).split(/\s+/).filter(Boolean);
  const hay = fold(text);
  return words.every((w) => hay.includes(w));
}

/** Order of matches: a label that starts with the query, then one with a word that does, then the rest. */
export function rank(query: string, label: string): number {
  const q = fold(query).trim();
  const l = fold(label);
  if (!q) return 0;
  if (l.startsWith(q)) return 0;
  return l.split(/[\s(/·-]+/).some((w) => w.startsWith(q)) ? 1 : 2;
}

/**
 * Ctrl+K command palette and "/" quick-add (§5.8). In "add" mode only nodes are listed; they are added
 * after the selected node (or the data) and connected automatically.
 */
export function CommandPalette(props: {
  mode: "all" | "add";
  commands: Command[];
  onClose: () => void;
  initialQuery?: string;
}) {
  const { t } = useTranslation();
  const s = useWorkflow();
  const [q, setQ] = useState(props.initialQuery ?? "");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => input.current?.focus(), []);

  const nodeCommands = useMemo<Command[]>(
    () =>
      Object.values(s.manifests).map((m) => ({
        id: `node:${m.id}`,
        label: nodeName(t, m),
        hint: `${t(`categories.${m.category}`, { defaultValue: m.category })} · ${m.id}`,
        group: t("palette.addNode"),
        run: () => {
          const st = useWorkflow.getState();
          st.addNode(m.id, {
            connectFrom:
              st.selectedId ?? st.nodes.find((n) => st.manifests[n.data.type]?.category === "io")?.id,
          });
        },
      })),
    [s.manifests, t],
  );
  const all = props.mode === "add" ? nodeCommands : [...props.commands, ...nodeCommands];
  const shown = all
    .filter((c) => !q || matches(q, `${c.label} ${c.hint ?? ""}`))
    .map((c, i) => ({ c, i, r: rank(q, c.label) }))
    .sort((a, b) => a.r - b.r || a.i - b.i) // stable: same rank keeps the usual order
    .map((x) => x.c)
    .slice(0, 40);

  const choose = (c: Command | undefined) => {
    if (!c) return;
    props.onClose();
    c.run();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/30 pt-[12vh]"
      onClick={props.onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("palette.commandTitle")}
        className="surface w-[34rem] overflow-hidden rounded-xl shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="command-palette"
      >
        <div className="flex items-center gap-2 border-b border-base px-3">
          <Search size={16} className="text-muted" aria-hidden />
          <input
            ref={input}
            className="h-11 flex-1 bg-transparent text-sm outline-none"
            placeholder={props.mode === "add" ? t("palette.addPlaceholder") : t("palette.commandPlaceholder")}
            value={q}
            dir="auto"
            role="combobox"
            aria-expanded="true"
            aria-controls="command-list"
            aria-activedescendant={shown[active] ? `cmd-${active}` : undefined}
            onChange={(e) => {
              setQ(e.target.value);
              setActive(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((a) => Math.min(a + 1, shown.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((a) => Math.max(a - 1, 0));
              } else if (e.key === "Enter") {
                e.preventDefault();
                choose(shown[active]);
              } else if (e.key === "Escape") {
                props.onClose();
              }
            }}
          />
          <kbd className="surface-3 rounded px-1.5 text-[10px] text-muted">Esc</kbd>
        </div>
        <ul id="command-list" role="listbox" className="max-h-[50vh] overflow-auto py-1">
          {shown.length === 0 && <li className="px-4 py-3 text-sm text-muted">{t("palette.noCommand")}</li>}
          {shown.map((c, i) => {
            const Icon = c.id.startsWith("node:") ? nodeIcon(s.manifests[c.id.slice(5)]) : null;
            return (
              <li
                key={c.id}
                id={`cmd-${i}`}
                role="option"
                aria-selected={i === active}
                className={`flex cursor-pointer items-center gap-3 px-4 py-2 text-sm ${i === active ? "bg-[var(--color-accent-soft)]" : ""}`}
                onMouseEnter={() => setActive(i)}
                onClick={() => choose(c)}
              >
                {Icon && <Icon size={15} className="text-[var(--color-accent-text)]" aria-hidden />}
                <span className="flex-1">{c.label}</span>
                <span className="text-xs text-muted">{c.hint ?? c.group}</span>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
