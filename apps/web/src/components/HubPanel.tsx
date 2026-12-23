import { ChevronDown, ChevronRight, Download, Package, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { HubDetail, HubIndex, HubWorkflow } from "../api/types";
import { useWorkflow } from "../store/workflow";

const OPEN_KEY = "statflow.hubOpen";

/**
 * StatFlow Hub (workflow marketplace): a collapsible section of the left sidebar with search, categories,
 * details and one-click install. The index is local; nothing is downloaded.
 */
export function HubPanel() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(() => localStorage.getItem(OPEN_KEY) === "1");
  const [index, setIndex] = useState<HubIndex | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<HubDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setIndex(await api.hub({ q: query, category }));
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  }, [query, category]);

  useEffect(() => {
    if (open) void load();
  }, [open, load]);

  const toggleOpen = () => {
    const next = !open;
    setOpen(next);
    localStorage.setItem(OPEN_KEY, next ? "1" : "0");
  };

  const select = async (w: HubWorkflow) => {
    if (selected === w.id) {
      setSelected(null);
      setDetail(null);
      return;
    }
    setSelected(w.id);
    setDetail(null);
    setError("");
    try {
      setDetail(await api.hubDetail(w.id));
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const install = async (w: HubWorkflow) => {
    setBusy(true);
    setError("");
    try {
      await api.hubInstall(w.id);
      await load();
      setDetail(await api.hubDetail(w.id));
      useWorkflow.getState().toast({ kind: "success", message: t("hub.installedToast", { name: w.title }) });
    } catch (e) {
      setError(String((e as Error).message ?? e));
    } finally {
      setBusy(false);
    }
  };

  const uninstall = async (w: HubWorkflow) => {
    setBusy(true);
    try {
      await api.hubUninstall(w.id);
      await load();
      setDetail(await api.hubDetail(w.id));
    } catch (e) {
      setError(String((e as Error).message ?? e));
    } finally {
      setBusy(false);
    }
  };

  const openWorkflow = async (w: HubWorkflow) => {
    try {
      const d = detail?.workflow.id === w.id ? detail : await api.hubDetail(w.id);
      useWorkflow.getState().loadProject({ ...d.project, title: w.title }, null);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  return (
    <section className="border-b border-base" data-testid="hub-panel">
      <button
        type="button"
        className="flex w-full items-center gap-1.5 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-muted hover:text-[var(--text)]"
        onClick={toggleOpen}
        aria-expanded={open}
        data-testid="hub-toggle"
      >
        {open ? <ChevronDown size={13} aria-hidden /> : <ChevronRight size={13} aria-hidden />}
        <Package size={14} aria-hidden /> {t("hub.title")}
        {index && (
          <span className="ms-auto rounded-full bg-[var(--surface-3)] px-1.5 text-[10px] font-normal">
            {index.workflows.length}
          </span>
        )}
      </button>
      {open && (
        <div className="max-h-[22rem] space-y-2 overflow-y-auto px-2 pb-2" data-testid="hub-content">
          <input
            className="input"
            placeholder={t("hub.search")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={t("hub.search")}
            data-testid="hub-search"
          />
          <div className="flex flex-wrap gap-1">
            {["", ...(index?.categories ?? [])].map((c) => (
              <button
                key={c || "all"}
                type="button"
                onClick={() => setCategory(c)}
                className={`rounded-full border px-2 py-0.5 text-[11px] ${
                  category === c
                    ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]"
                    : "border-base"
                }`}
              >
                {c || t("hub.all")}
              </button>
            ))}
          </div>
          {index?.workflows.length === 0 && <p className="px-1 text-xs text-muted">{t("hub.empty")}</p>}
          <ul className="space-y-1">
            {index?.workflows.map((w) => (
              <li key={w.id}>
                <button
                  type="button"
                  onClick={() => void select(w)}
                  aria-expanded={selected === w.id}
                  className="flex w-full items-start gap-1.5 rounded-lg px-1.5 py-1 text-start text-xs hover:bg-[var(--surface-3)]"
                  data-testid={`hub-${w.id}`}
                >
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{w.title}</span>
                    <span className="block truncate text-[11px] text-muted">{w.methods.join(" · ")}</span>
                  </span>
                  {w.installed && (
                    <span className="rounded-full bg-[var(--color-ok)] px-1.5 text-[10px] font-semibold text-white">
                      {t("hub.installedBadge")}
                    </span>
                  )}
                </button>
                {selected === w.id && (
                  <div className="mx-1 mb-1 space-y-1 rounded-lg border border-base p-2 text-[11px]">
                    <p className="text-muted">{w.description}</p>
                    {w.badges.length > 0 && (
                      <p className="flex flex-wrap gap-1">
                        {w.badges.map((b) => (
                          <span
                            key={b}
                            className={`rounded-full px-1.5 ${
                              b === "official" || b === "verified"
                                ? "bg-[var(--color-accent-soft)] text-[var(--color-accent-text)]"
                                : "bg-[var(--surface-3)]"
                            }`}
                          >
                            {t(`hub.badges.${b}`)}
                          </span>
                        ))}
                      </p>
                    )}
                    {detail?.workflow.id === w.id ? (
                      <>
                        <p>
                          <span className="text-muted">{t("hub.methods")}: </span>
                          {detail.workflow.methods.join(", ")}
                        </p>
                        {detail.workflow.example_data && (
                          <p>
                            <span className="text-muted">{t("hub.exampleData")}: </span>
                            {detail.workflow.example_data}
                          </p>
                        )}
                        {detail.workflow.expected_outputs.length > 0 && (
                          <p>
                            <span className="text-muted">{t("hub.outputs")}: </span>
                            {detail.workflow.expected_outputs.join(", ")}
                          </p>
                        )}
                        {detail.missing_nodes.length > 0 && (
                          <p className="text-[var(--color-err-text)]">
                            {t("hub.missing", { nodes: detail.missing_nodes.join(", ") })}
                          </p>
                        )}
                        <div className="flex flex-wrap gap-1 pt-1">
                          <button
                            type="button"
                            className="btn !px-2 !py-0.5 text-xs"
                            disabled={busy || detail.missing_nodes.length > 0}
                            onClick={() => void install(w)}
                            data-testid={`hub-install-${w.id}`}
                          >
                            <Download size={11} aria-hidden /> {t("hub.install")}
                          </button>
                          <button
                            type="button"
                            className="btn !px-2 !py-0.5 text-xs"
                            onClick={() => void openWorkflow(w)}
                          >
                            <Upload size={11} aria-hidden /> {t("hub.open")}
                          </button>
                          {w.installed && (
                            <button
                              type="button"
                              className="btn !px-2 !py-0.5 text-xs"
                              disabled={busy}
                              onClick={() => void uninstall(w)}
                            >
                              <Trash2 size={11} aria-hidden /> {t("hub.uninstall")}
                            </button>
                          )}
                        </div>
                      </>
                    ) : (
                      <p className="text-muted">{t("hub.loading")}</p>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
          {error && <p className="px-1 text-[11px] text-[var(--color-err-text)]">{error}</p>}
        </div>
      )}
    </section>
  );
}
