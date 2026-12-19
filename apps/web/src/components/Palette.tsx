import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useWorkflow } from "../store/workflow";
import { nodeIcon, nodeName, nodeSummary } from "./nodeMeta";

export const DND_MIME = "application/x-statflow-node";
const CATEGORY_ORDER = ["io", "prep", "explore", "stats", "survey", "viz", "bi", "report"];

export function Palette() {
  const { t } = useTranslation();
  const manifests = useWorkflow((s) => s.manifests);
  const selectedId = useWorkflow((s) => s.selectedId);
  const addNode = useWorkflow((s) => s.addNode);
  const [q, setQ] = useState("");

  const groups = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = Object.values(manifests).filter((m) => {
      if (!needle) return true;
      return [m.id, m.name, nodeName(t, m), nodeSummary(t, m), m.help.summary, ...(m.keywords ?? [])]
        .join(" ")
        .toLowerCase()
        .includes(needle);
    });
    return CATEGORY_ORDER.map((c) => ({ c, items: list.filter((m) => m.category === c) })).filter(
      (g) => g.items.length,
    );
  }, [manifests, q, t]);

  return (
    <aside
      className="surface flex w-60 shrink-0 flex-col border-e border-base"
      aria-label={t("palette.title")}
    >
      <div className="p-3 pb-2">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
          {t("palette.title")}
        </h2>
        <label className="relative block">
          <Search size={14} className="pointer-events-none absolute start-2 top-2.5 text-muted" aria-hidden />
          <input
            className="input ps-7"
            placeholder={t("palette.search")}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label={t("palette.search")}
          />
        </label>
      </div>
      <div className="flex-1 overflow-y-auto px-2 pb-3">
        {groups.length === 0 && <p className="px-2 text-xs text-muted">{t("palette.noMatch", { q })}</p>}
        {groups.map(({ c, items }) => (
          <section key={c} className="mb-3">
            <h3 className="px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
              {t(`categories.${c}`)}
            </h3>
            <ul>
              {items.map((m) => {
                const Icon = nodeIcon(m);
                return (
                  <li key={m.id}>
                    <button
                      type="button"
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData(DND_MIME, m.id);
                        e.dataTransfer.effectAllowed = "move";
                      }}
                      onClick={() => addNode(m.id, { connectFrom: selectedId ?? undefined })}
                      title={nodeSummary(t, m)}
                      className="flex min-h-9 w-full items-start gap-2 rounded-lg px-2 py-1.5 text-start leading-snug hover:bg-[var(--surface-3)]"
                      data-testid={`palette-${m.id}`}
                    >
                      <Icon
                        size={16}
                        className="mt-0.5 shrink-0 text-[var(--color-accent-text)]"
                        aria-hidden
                      />
                      <span className="line-clamp-2">{nodeName(t, m)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
      <p className="border-t border-base p-3 text-[11px] leading-snug text-muted">{t("palette.hint")}</p>
    </aside>
  );
}
