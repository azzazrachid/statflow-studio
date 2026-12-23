import { MoreHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

export type MoreItem =
  | {
      kind: "action";
      id: string;
      label: string;
      icon: React.ReactNode;
      run: () => void;
      hint?: string;
      pressed?: boolean;
      disabled?: boolean;
      testid?: string;
    }
  | { kind: "custom"; id: string; node: React.ReactNode }
  | { kind: "heading"; id: string; label: string };

/** The toolbar's secondary tools in one place, so the bar keeps only what most analyses need. */
export function MoreMenu({ items }: { items: MoreItem[] }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        className={`btn !px-2 ${open ? "btn-primary" : ""}`}
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="true"
        aria-expanded={open}
        title={t("toolbar.more")}
        aria-label={t("toolbar.more")}
        data-testid="more-menu"
      >
        <MoreHorizontal size={16} aria-hidden />
      </button>
      {open && (
        <div
          className="surface fixed end-3 top-12 z-50 max-h-[calc(100vh-4rem)] w-72 overflow-y-auto rounded-xl border border-base p-1.5 shadow-xl"
          aria-label={t("toolbar.more")}
          data-testid="more-panel"
        >
          {items.map((item) => {
            if (item.kind === "heading")
              return (
                <p
                  key={item.id}
                  className="px-2 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-muted first:pt-1"
                >
                  {item.label}
                </p>
              );
            if (item.kind === "custom")
              return (
                <div key={item.id} className="px-2 py-1.5 text-sm">
                  {item.node}
                </div>
              );
            return (
              <button
                key={item.id}
                type="button"
                disabled={item.disabled}
                aria-pressed={item.pressed}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-start text-sm hover:bg-[var(--surface-3)] disabled:opacity-50 ${
                  item.pressed ? "font-semibold text-[var(--color-accent-text)]" : ""
                }`}
                onClick={() => {
                  item.run();
                  setOpen(false);
                }}
                data-testid={item.testid}
              >
                <span className="text-muted" aria-hidden>
                  {item.icon}
                </span>
                <span className="flex-1">{item.label}</span>
                {item.hint && <kbd className="font-mono text-[10px] text-muted">{item.hint}</kbd>}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
