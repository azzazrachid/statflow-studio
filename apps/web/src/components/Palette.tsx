import { ChevronDown, Search, Zap } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { NodeManifest } from "../api/types";
import { SUGGESTED_NEXT, useWorkflow } from "../store/workflow";
import { HubPanel } from "./HubPanel";
import { nodeIcon, nodeName, nodeSummary, suggestedNext } from "./nodeMeta";

export const DND_MIME = "application/x-statflow-node";
const CATEGORY_ORDER = ["io", "prep", "explore", "stats", "survey", "viz", "bi", "report"];

/** Categories shown open: the data readers until data is loaded, then what comes next. */
function defaultOpen(hasData: boolean): Set<string> {
  return new Set(hasData ? ["explore", "stats", "viz"] : ["io"]);
}

export function Palette() {
  const { t } = useTranslation();
  const manifests = useWorkflow((s) => s.manifests);
  const selectedId = useWorkflow((s) => s.selectedId);
  const selectedType = useWorkflow((s) => s.nodes.find((n) => n.id === s.selectedId)?.data.type);
  const hasData = useWorkflow((s) => s.nodes.some((n) => s.manifests[n.data.type]?.category === "io"));
  const addNode = useWorkflow((s) => s.addNode);
  const [q, setQ] = useState("");
  // null = follow the default for the current stage; a set once the user opens or closes a category
  const [openSet, setOpenSet] = useState<Set<string> | null>(null);
  const open = openSet ?? defaultOpen(hasData);
  const toggle = (c: string) => {
    const next = new Set(open);
    if (next.has(c)) next.delete(c);
    else next.add(c);
    setOpenSet(next);
  };

  const needle = q.trim().toLowerCase();
  const groups = useMemo(() => {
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
  }, [manifests, needle, t]);

  const selectedManifest = selectedType ? manifests[selectedType] : undefined;
  const suggestions =
    selectedManifest && !needle ? suggestedNext(selectedManifest, manifests, SUGGESTED_NEXT, 4) : [];

  const item = (m: NodeManifest, testid: string) => {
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
          data-testid={testid}
        >
          <Icon size={16} className="mt-0.5 shrink-0 text-[var(--color-accent-text)]" aria-hidden />
          <span className="line-clamp-2">{nodeName(t, m)}</span>
        </button>
      </li>
    );
  };

  return (
    <aside
      className="surface flex w-60 shrink-0 flex-col border-e border-base"
      aria-label={t("palette.title")}
    >
      <HubPanel />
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
        {suggestions.length > 0 && selectedManifest && (
          <section
            className="mb-3 rounded-xl bg-[var(--color-accent-soft)] p-1.5"
            data-testid="palette-suggested"
          >
            <h3 className="flex items-center gap-1 px-1.5 py-1 text-[11px] font-semibold text-[var(--color-accent-text)]">
              <Zap size={12} aria-hidden />
              <span className="line-clamp-1">
                {t("palette.suggested", { name: nodeName(t, selectedManifest) })}
              </span>
            </h3>
            <ul>{suggestions.map((id) => item(manifests[id], `palette-next-${id}`))}</ul>
          </section>
        )}
        {groups.length === 0 && <p className="px-2 text-xs text-muted">{t("palette.noMatch", { q })}</p>}
        {groups.map(({ c, items }) => {
          const expanded = needle !== "" || open.has(c);
          return (
            <section key={c} className="mb-1">
              <h3>
                <button
                  type="button"
                  className="flex w-full items-center gap-1 rounded-md px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted hover:bg-[var(--surface-3)]"
                  onClick={() => toggle(c)}
                  aria-expanded={expanded}
                  data-testid={`palette-cat-${c}`}
                >
                  <ChevronDown
                    size={13}
                    className={`transition ${expanded ? "" : "-rotate-90 rtl:rotate-90"}`}
                    aria-hidden
                  />
                  <span className="flex-1 text-start">{t(`categories.${c}`)}</span>
                  <span className="rounded-full bg-[var(--surface-3)] px-1.5 font-normal normal-case tracking-normal">
                    {items.length}
                  </span>
                </button>
              </h3>
              {expanded && <ul className="mb-2">{items.map((m) => item(m, `palette-${m.id}`))}</ul>}
            </section>
          );
        })}
      </div>
      <p className="border-t border-base p-3 text-[11px] leading-snug text-muted">{t("palette.hint")}</p>
    </aside>
  );
}
