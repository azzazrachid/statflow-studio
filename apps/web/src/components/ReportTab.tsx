import {
  ArrowDown,
  ArrowUp,
  FileDown,
  GripVertical,
  Loader2,
  Plus,
  RotateCcw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useState, type DragEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { ReportItem, ReportOutline, ReportSection, ReportSectionKind, SavedDebate } from "../api/types";
import { useWorkflow } from "../store/workflow";
import { nodeLabel } from "./Dock";

const NO_DEBATES: SavedDebate[] = [];

/** Sections the author writes; the others are built from the run (data, methods, references, appendix). */
const WRITTEN: ReportSectionKind[] = ["intro", "results", "discussion"];
const DRAFTABLE = new Set<ReportSectionKind>(["intro", "results", "discussion"]);

export function defaultOutline(): ReportOutline {
  return {
    sections: [
      { kind: "summary", items: [{ type: "auto" }] },
      { kind: "intro", items: [] },
      { kind: "data", items: [{ type: "auto" }] },
      { kind: "methods", items: [{ type: "auto" }] },
      { kind: "results", items: [{ type: "auto" }] },
      { kind: "discussion", items: [] },
      { kind: "references", items: [{ type: "auto" }] },
      { kind: "appendix", items: [{ type: "auto" }] },
    ],
  };
}

/** Pure outline edits (tested): adding a chosen result replaces "all results" in that section. */
export function addNode(outline: ReportOutline, section: number, nodeId: string): ReportOutline {
  return {
    sections: outline.sections.map((s, i) => {
      if (i !== section) return s;
      const items = s.items.filter(
        (it) =>
          !(it.type === "auto" && s.kind === "results") && !(it.type === "node" && it.node_id === nodeId),
      );
      return { ...s, items: [...items, { type: "node", node_id: nodeId }] };
    }),
  };
}

export function moveItem(outline: ReportOutline, section: number, index: number, by: -1 | 1): ReportOutline {
  return {
    sections: outline.sections.map((s, i) => {
      if (i !== section) return s;
      const j = index + by;
      if (j < 0 || j >= s.items.length) return s;
      const items = [...s.items];
      [items[index], items[j]] = [items[j], items[index]];
      return { ...s, items };
    }),
  };
}

function patchSection(
  outline: ReportOutline,
  section: number,
  fn: (s: ReportSection) => ReportSection,
): ReportOutline {
  return { sections: outline.sections.map((s, i) => (i === section ? fn(s) : s)) };
}

/** Report tab of the dock: arrange results into sections, write or draft text, then export. */
export function ReportTab({ onExport }: { onExport: () => void }) {
  const { t, i18n } = useTranslation();
  const nodes = useWorkflow((s) => s.nodes);
  const results = useWorkflow((s) => s.results);
  const manifests = useWorkflow((s) => s.manifests);
  const stored = useWorkflow((s) => s.ui.report as ReportOutline | undefined);
  const debates = useWorkflow((s) => (s.ui.debates as SavedDebate[] | undefined) ?? NO_DEBATES);
  const setUi = useWorkflow((s) => s.setUi);
  const outline = stored ?? defaultOutline();
  const [target, setTarget] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState<number | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [over, setOver] = useState<number | null>(null);

  const save = (o: ReportOutline) => setUi({ report: o });
  const results_ = nodes.filter((n) =>
    Object.values(results[n.id]?.outputs ?? {}).some((p) => p.kind === "report" || p.kind === "chart"),
  );
  const resultsIndex = outline.sections.findIndex((s) => s.kind === "results");
  const sectionName = (s: ReportSection) => s.title || t(`reportBuilder.sections.${s.kind}`);

  const draft = async (i: number) => {
    setBusy(i);
    setNote(null);
    try {
      const r = await api.draftSection({
        workflow: useWorkflow.getState().toWorkflow(),
        section: outline.sections[i].kind as "intro" | "results" | "discussion",
        language: i18n.language,
      });
      if (!r.text) return setNote(t("reportBuilder.draftEmpty"));
      save(
        patchSection(outline, i, (s) => ({
          ...s,
          items: [...s.items, { type: "text", text: r.text, ai: true, reviewed: false }],
        })),
      );
      setNote(t("reportBuilder.drafted", { model: r.model, removed: r.removed }));
    } catch (e) {
      setNote(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  const onDrop = (e: DragEvent, i: number) => {
    e.preventDefault();
    setOver(null);
    const id = e.dataTransfer.getData("application/x-statflow-node");
    if (id) save(addNode(outline, i, id));
  };

  const itemLabel = (it: ReportItem) =>
    it.type === "auto"
      ? t(`reportBuilder.auto.${outline.sections.find((s) => s.items.includes(it))?.kind ?? "results"}`)
      : it.type === "node"
        ? nodeLabel(
            t,
            nodes.find((n) => n.id === it.node_id),
            manifests,
          )
        : "";

  return (
    <div
      className="grid h-full min-h-0 grid-cols-[minmax(13rem,1fr)_3fr] gap-3 p-2 text-sm"
      data-testid="report-tab"
    >
      <aside className="min-h-0 overflow-auto" aria-label={t("reportBuilder.available")}>
        <h3 className="mb-1 text-xs font-semibold uppercase text-muted">{t("reportBuilder.available")}</h3>
        {!results_.length && <p className="text-xs text-muted">{t("reportBuilder.noResults")}</p>}
        <ul className="space-y-1">
          {results_.map((n) => (
            <li
              key={n.id}
              draggable
              onDragStart={(e) => {
                e.dataTransfer.setData("application/x-statflow-node", n.id);
                e.dataTransfer.effectAllowed = "copy";
              }}
              className="flex flex-wrap items-center gap-1 rounded border border-base px-1.5 py-1"
              data-testid={`report-source-${n.id}`}
            >
              <GripVertical size={12} className="shrink-0 cursor-grab text-muted" aria-hidden />
              <span className="min-w-0 basis-[calc(100%-1.25rem)] break-words" dir="auto">
                {nodeLabel(t, n, manifests)}
              </span>
              <label className="sr-only" htmlFor={`report-to-${n.id}`}>
                {t("reportBuilder.addTo")}
              </label>
              <select
                id={`report-to-${n.id}`}
                className="input !w-auto min-w-0 flex-1 !py-0 text-xs"
                value={target[n.id] ?? resultsIndex}
                onChange={(e) => setTarget({ ...target, [n.id]: Number(e.target.value) })}
              >
                {outline.sections.map((s, i) =>
                  WRITTEN.includes(s.kind) ? (
                    <option key={i} value={i}>
                      {sectionName(s)}
                    </option>
                  ) : null,
                )}
              </select>
              <button
                type="button"
                className="btn !px-1.5 !py-0.5"
                onClick={() => save(addNode(outline, target[n.id] ?? resultsIndex, n.id))}
                aria-label={t("reportBuilder.addNamed", { name: nodeLabel(t, n, manifests) })}
                data-testid={`report-add-${n.id}`}
              >
                <Plus size={12} aria-hidden />
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-muted">{t("reportBuilder.hint")}</p>
        {debates.length > 0 && (
          <section className="mt-3" data-testid="report-debates">
            <h3 className="mb-1 text-xs font-semibold uppercase text-muted">{t("reportBuilder.debates")}</h3>
            <ul className="space-y-1">
              {debates.map((d) => (
                <li
                  key={d.id}
                  className="flex items-start gap-1 rounded border border-base px-1.5 py-1 text-xs"
                >
                  <span className="min-w-0 flex-1 break-words" dir="auto">
                    {d.question}
                    <span className="block text-muted">
                      {d.card.method?.name ?? t("agents.agreement.none")}
                    </span>
                  </span>
                  <button
                    type="button"
                    className="btn !px-1.5 !py-0.5"
                    onClick={() => setUi({ debates: debates.filter((x) => x.id !== d.id) })}
                    aria-label={t("reportBuilder.removeDebate", { question: d.question })}
                    data-testid={`report-debate-remove-${d.id}`}
                  >
                    <X size={12} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-1 text-xs text-muted">{t("reportBuilder.debatesHint")}</p>
          </section>
        )}
      </aside>

      <div className="min-h-0 space-y-2 overflow-auto pe-1">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="flex-1 text-xs font-semibold uppercase text-muted">{t("reportBuilder.outline")}</h3>
          <button
            type="button"
            className="btn text-xs"
            onClick={() => setUi({ report: undefined })}
            disabled={!stored}
            data-testid="report-reset"
          >
            <RotateCcw size={12} aria-hidden /> {t("reportBuilder.reset")}
          </button>
          <button
            type="button"
            className="btn btn-primary text-xs"
            onClick={onExport}
            disabled={!nodes.length}
            data-testid="report-export"
          >
            <FileDown size={12} aria-hidden /> {t("reportBuilder.export")}
          </button>
        </div>
        {note && (
          <p className="text-xs text-muted" role="status" data-testid="report-note">
            {note}
          </p>
        )}
        {outline.sections.map((section, i) => {
          const written = WRITTEN.includes(section.kind);
          return (
            <section
              key={i}
              className={`rounded-lg border p-2 ${over === i ? "border-[var(--color-accent)]" : "border-base"}`}
              onDragOver={(e) => {
                if (!written) return;
                e.preventDefault();
                setOver(i);
              }}
              onDragLeave={() => setOver(null)}
              onDrop={(e) => written && onDrop(e, i)}
              aria-label={sectionName(section)}
              data-testid={`report-section-${section.kind}`}
            >
              <div className="mb-1 flex items-center gap-2">
                <h4 className="flex-1 font-medium">{sectionName(section)}</h4>
                {DRAFTABLE.has(section.kind) && (
                  <button
                    type="button"
                    className="btn !px-1.5 !py-0.5 text-xs"
                    onClick={() => void draft(i)}
                    disabled={busy !== null}
                    title={t("reportBuilder.draftHint")}
                    data-testid={`report-draft-${section.kind}`}
                  >
                    {busy === i ? (
                      <Loader2 size={12} className="animate-spin" aria-hidden />
                    ) : (
                      <Sparkles size={12} aria-hidden />
                    )}
                    {t("reportBuilder.draft")}
                  </button>
                )}
                <button
                  type="button"
                  className="btn !px-1.5 !py-0.5 text-xs"
                  onClick={() =>
                    save(
                      patchSection(outline, i, (s) => ({
                        ...s,
                        items: [...s.items, { type: "text", text: "" }],
                      })),
                    )
                  }
                  data-testid={`report-addtext-${section.kind}`}
                >
                  <Plus size={12} aria-hidden /> {t("reportBuilder.addText")}
                </button>
              </div>
              {!section.items.length && (
                <p className="text-xs text-muted">
                  {written ? t("reportBuilder.emptyWritten") : t("reportBuilder.emptyAuto")}
                </p>
              )}
              <ol className="space-y-1">
                {section.items.map((it, j) => (
                  <li
                    key={j}
                    className="flex items-start gap-1"
                    data-testid={`report-item-${section.kind}-${j}`}
                  >
                    <div className="min-w-0 flex-1">
                      {it.type === "text" ? (
                        <>
                          {it.ai && (
                            <span
                              className={`mb-0.5 inline-block rounded px-1 text-[0.7rem] ${
                                it.reviewed ? "bg-[var(--color-surface-2)]" : "bg-amber-100 text-amber-900"
                              }`}
                              data-testid="report-ai-badge"
                            >
                              {it.reviewed ? t("reportBuilder.aiReviewed") : t("reportBuilder.aiDraft")}
                            </span>
                          )}
                          <textarea
                            className="input min-h-16 w-full text-sm"
                            dir="auto"
                            value={it.text}
                            aria-label={t("reportBuilder.textFor", { section: sectionName(section) })}
                            onChange={(e) =>
                              save(
                                patchSection(outline, i, (s) => ({
                                  ...s,
                                  items: s.items.map((x, k) =>
                                    k === j ? { ...it, text: e.target.value } : x,
                                  ),
                                })),
                              )
                            }
                          />
                          {it.ai && (
                            <label className="flex items-center gap-1 text-xs">
                              <input
                                type="checkbox"
                                checked={!!it.reviewed}
                                onChange={(e) =>
                                  save(
                                    patchSection(outline, i, (s) => ({
                                      ...s,
                                      items: s.items.map((x, k) =>
                                        k === j ? { ...it, reviewed: e.target.checked } : x,
                                      ),
                                    })),
                                  )
                                }
                                data-testid="report-reviewed"
                              />
                              {t("reportBuilder.markReviewed")}
                            </label>
                          )}
                        </>
                      ) : (
                        <span className={it.type === "auto" ? "text-muted" : ""} dir="auto">
                          {itemLabel(it)}
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      className="btn !px-1 !py-0.5"
                      onClick={() => save(moveItem(outline, i, j, -1))}
                      disabled={j === 0}
                      aria-label={t("reportBuilder.up")}
                    >
                      <ArrowUp size={12} aria-hidden />
                    </button>
                    <button
                      type="button"
                      className="btn !px-1 !py-0.5"
                      onClick={() => save(moveItem(outline, i, j, 1))}
                      disabled={j === section.items.length - 1}
                      aria-label={t("reportBuilder.down")}
                    >
                      <ArrowDown size={12} aria-hidden />
                    </button>
                    <button
                      type="button"
                      className="btn !px-1 !py-0.5"
                      onClick={() =>
                        save(
                          patchSection(outline, i, (s) => ({
                            ...s,
                            items: s.items.filter((_, k) => k !== j),
                          })),
                        )
                      }
                      aria-label={t("reportBuilder.remove")}
                      data-testid={`report-remove-${section.kind}-${j}`}
                    >
                      <Trash2 size={12} aria-hidden />
                    </button>
                  </li>
                ))}
              </ol>
            </section>
          );
        })}
      </div>
    </div>
  );
}
