import { forwardRef, useImperativeHandle, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SlashCommand } from "../api/types";
import { activeTrigger, mentionNodes, suggestions, type Suggestion } from "../lib/mentions";
import { useDock } from "../store/dock";
import { useWorkflow } from "../store/workflow";
import { useDataColumns } from "./GuidePanel";
import { nodeName } from "./nodeMeta";

/** The assistant's question box with `@` node and column, `#` result and `/` command completion (§4.1). */
export const MentionInput = forwardRef<
  HTMLTextAreaElement,
  {
    value: string;
    onChange: (v: string) => void;
    onSubmit: () => void;
    disabled?: boolean;
    placeholder?: string;
    className?: string;
  }
>(function MentionInput({ value, onChange, onSubmit, disabled, placeholder, className }, ref) {
  const { t } = useTranslation();
  const inner = useRef<HTMLTextAreaElement>(null);
  useImperativeHandle(ref, () => inner.current!);
  const [caret, setCaret] = useState(0);
  const [active, setActive] = useState(0);
  const [closed, setClosed] = useState(false);
  const nodes = useWorkflow((s) => s.nodes);
  const manifests = useWorkflow((s) => s.manifests);
  const results = useWorkflow((s) => s.results);
  const columns = useDataColumns();
  const setHighlight = useDock((d) => d.setHighlight);

  const entries = useMemo(
    () =>
      mentionNodes(
        nodes,
        (n) => nodeName(t, manifests[n.data.type], n.data.type),
        (type) => manifests[type]?.category ?? "",
        (type) =>
          (manifests[type]?.parameters ?? [])
            .filter((p) => p.type === "column" || p.type === "columns")
            .map((p) => p.id),
        (id) => results[id]?.status,
      ),
    [nodes, manifests, results, t],
  );
  const source = useMemo(() => {
    for (let i = nodes.length - 1; i >= 0; i--) {
      const cat = manifests[nodes[i].data.type]?.category;
      if (cat === "io" || cat === "prep") return nodes[i].id;
    }
    return "";
  }, [nodes, manifests]);
  const trig = closed ? null : activeTrigger(value, caret);
  const items: Suggestion[] = useMemo(
    () =>
      trig
        ? suggestions(
            trig.trigger,
            trig.query,
            entries,
            source ? columns.map((c) => ({ node: source, name: c.name, kind: c.kind })) : [],
            (c: SlashCommand) => t(`assistant.commands.${c}`),
            (type) => nodeName(t, manifests[type], type),
          ).slice(0, 12)
        : [],
    [trig?.trigger, trig?.query, entries, columns, source, manifests, t], // eslint-disable-line react-hooks/exhaustive-deps
  );
  const open = items.length > 0;
  const current = Math.min(active, Math.max(0, items.length - 1));

  const choose = (item: Suggestion) => {
    if (!trig) return;
    const next = value.slice(0, trig.start) + item.insert + value.slice(caret);
    const pos = trig.start + item.insert.length;
    onChange(next);
    setHighlight(null);
    requestAnimationFrame(() => {
      inner.current?.focus();
      inner.current?.setSelectionRange(pos, pos);
      setCaret(pos);
    });
  };

  return (
    <div className="relative flex-1">
      {open && (
        <ul
          id="mention-list"
          role="listbox"
          aria-label={t("assistant.mentions")}
          className="surface absolute bottom-full z-30 mb-1 max-h-64 w-full overflow-auto rounded-lg border border-base p-1 text-sm shadow-lg"
          data-testid="mention-list"
        >
          {items.map((item, i) => (
            <li
              key={`${item.kind}-${item.insert}`}
              id={`mention-${i}`}
              role="option"
              aria-selected={i === current}
              className={`flex cursor-pointer items-baseline gap-2 rounded px-2 py-1 ${
                i === current ? "bg-[var(--color-accent-soft)]" : ""
              }`}
              onMouseDown={(e) => {
                e.preventDefault();
                choose(item);
              }}
              onMouseEnter={() => {
                setActive(i);
                setHighlight(item.id ?? null);
              }}
              onMouseLeave={() => setHighlight(null)}
              data-testid={`mention-option-${item.kind}-${item.id ?? item.label}`}
            >
              <span className="truncate font-medium" dir="auto">
                {item.label}
              </span>
              <span className="ms-auto shrink-0 truncate text-[11px] text-muted">{item.detail}</span>
            </li>
          ))}
        </ul>
      )}
      <textarea
        id="guide-question"
        ref={inner}
        className={`input min-h-10 w-full resize-y ${className ?? ""}`}
        rows={2}
        dir="auto"
        value={value}
        placeholder={placeholder}
        aria-autocomplete="list"
        aria-controls={open ? "mention-list" : undefined}
        aria-activedescendant={open ? `mention-${current}` : undefined}
        onChange={(e) => {
          onChange(e.target.value);
          setCaret(e.target.selectionStart ?? e.target.value.length);
          setClosed(false);
          setActive(0);
        }}
        onSelect={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
        onBlur={() => setHighlight(null)}
        onKeyDown={(e) => {
          if (open) {
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              const next = (current + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length;
              setActive(next);
              setHighlight(items[next].id ?? null);
              return;
            }
            if (e.key === "Enter" || e.key === "Tab") {
              e.preventDefault();
              choose(items[current]);
              return;
            }
            if (e.key === "Escape") {
              e.preventDefault();
              setClosed(true);
              setHighlight(null);
              return;
            }
          }
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            onSubmit();
          }
        }}
        disabled={disabled}
        data-testid="guide-question"
      />
    </div>
  );
});
