import { Lightbulb, Loader2, Plus, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { DiscoveryResult } from "../api/types";
import { useWorkflow } from "../store/workflow";

const DATA_CATEGORIES = new Set(["io", "prep", "survey"]);

/** Discoveries (§6.1): a few verified, exploratory patterns — never presented as confirmatory. */
export function DiscoveriesPanel({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const s = useWorkflow();
  const [res, setRes] = useState<DiscoveryResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [added, setAdded] = useState<string[]>([]);

  // the selected node if it produces a table, otherwise the first data source
  const tableNode = (() => {
    const producesTable = (id: string) => {
      const n = s.nodes.find((x) => x.id === id);
      const m = n && s.manifests[n.data.type];
      // data steps only — summaries (Describe, Frequencies…) also output tables but are not data
      return !!m && DATA_CATEGORIES.has(m.category) && m.outputs.some((p) => p.type === "table");
    };
    if (s.selectedId && producesTable(s.selectedId)) return s.selectedId;
    return s.nodes.find((n) => producesTable(n.id))?.id;
  })();

  const find = async () => {
    if (!tableNode) return;
    setBusy(true);
    setError("");
    try {
      setRes(await api.discover({ workflow: s.toWorkflow(), node_id: tableNode, language: i18n.language }));
      setAdded([]);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    } finally {
      setBusy(false);
    }
  };

  const analyse = (key: string) => {
    const d = res?.discoveries.find((x) => x.key === key);
    if (!d || !res) return;
    const st = useWorkflow.getState();
    st.addNode(d.node.type, { params: d.node.params, connectFrom: res.node_id });
    st.addNode(d.chart.type, { params: d.chart.params, connectFrom: res.node_id });
    setAdded((a) => [...a, key]);
  };

  return (
    <aside
      className="surface flex w-80 shrink-0 flex-col border-s border-base"
      aria-label={t("discoveries.title")}
      data-testid="discoveries-panel"
    >
      <header className="flex items-center gap-2 border-b border-base px-3 py-2">
        <Lightbulb size={15} aria-hidden />
        <h2 className="flex-1 text-sm font-semibold">{t("discoveries.title")}</h2>
        <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
          <X size={14} aria-hidden />
        </button>
      </header>
      <div className="flex-1 space-y-3 overflow-auto p-3 text-sm">
        <p className="text-xs text-muted">{t("discoveries.intro")}</p>
        <button
          type="button"
          className="btn btn-primary w-full justify-center"
          onClick={() => void find()}
          disabled={!tableNode || busy}
          data-testid="discoveries-find"
        >
          {busy ? (
            <Loader2 size={15} className="animate-spin" aria-hidden />
          ) : (
            <Lightbulb size={15} aria-hidden />
          )}
          {t("discoveries.find")}
        </button>
        {!tableNode && <p className="text-xs text-muted">{t("guide.needData")}</p>}
        {error && (
          <p role="alert" className="text-xs text-[var(--color-err-text)]">
            {error}
          </p>
        )}
        {res && res.discoveries.length === 0 && (
          <p className="rounded-lg bg-[var(--surface-3)] p-2 text-xs" data-testid="discoveries-none">
            {t("discoveries.none", { count: res.tested })}
          </p>
        )}
        {res && res.discoveries.length > 0 && (
          <ul className="space-y-2" data-testid="discoveries-list">
            {res.discoveries.map((d) => (
              <li key={d.key} className="rounded-xl border border-base p-3">
                <span className="mb-1 inline-block rounded bg-[var(--color-warn)] px-1.5 text-[10px] font-semibold uppercase text-black">
                  {t("discoveries.exploratory")}
                </span>
                <p dir="auto">{d.sentence}</p>
                <button
                  type="button"
                  className="btn mt-2 w-full justify-center text-xs"
                  onClick={() => analyse(d.key)}
                  disabled={added.includes(d.key)}
                  data-testid="discovery-analyse"
                >
                  <Plus size={13} aria-hidden />
                  {added.includes(d.key) ? t("discoveries.added") : t("discoveries.analyse")}
                </button>
              </li>
            ))}
          </ul>
        )}
        {res && (
          <p className="text-[11px] text-muted" dir="auto">
            {res.note}
          </p>
        )}
      </div>
    </aside>
  );
}
