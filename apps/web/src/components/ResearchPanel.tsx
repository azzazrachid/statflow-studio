import { FlaskConical, Plus, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type {
  ResearchDetail,
  ResearchIndex,
  ResearchProject,
  ResearchReference,
  ResearchVariable,
} from "../api/types";

const ROLES = ["independent", "dependent", "control", "moderator"];
const MEASURES = ["scale", "ordinal", "nominal", "binary", "text"];

const lines = (text: string) =>
  text
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean);

/** StatFlow Research (R1): the project workspace - context, variables, references, stages, notes. */
export function ResearchPanel({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const [index, setIndex] = useState<ResearchIndex | null>(null);
  const [detail, setDetail] = useState<ResearchDetail | null>(null);
  const [project, setProject] = useState<ResearchProject | null>(null);
  const [newTitle, setNewTitle] = useState("");
  const [status, setStatus] = useState<"saving" | "saved" | "">("");
  const [error, setError] = useState("");
  const saved = useRef("");

  const openProject = async (id: string) => {
    const d = await api.researchProject(id);
    setDetail(d);
    setProject(d.project);
    saved.current = JSON.stringify(d.project);
    setStatus("");
  };

  const refresh = async (select?: string) => {
    try {
      const idx = await api.researchProjects();
      setIndex(idx);
      const id = select ?? idx.projects[0]?.id;
      if (id) await openProject(id);
      else {
        setProject(null);
        setDetail(null);
      }
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // debounced autosave: the project is saved shortly after each edit
  useEffect(() => {
    if (!project) return;
    const body = JSON.stringify(project);
    if (body === saved.current) return;
    setStatus("saving");
    const timer = setTimeout(async () => {
      try {
        const d = await api.researchUpdate(project.id, project as unknown as Record<string, unknown>);
        setDetail(d);
        saved.current = JSON.stringify(d.project);
        setStatus("saved");
        const idx = await api.researchProjects();
        setIndex(idx);
      } catch (e) {
        setError(String((e as Error).message ?? e));
        setStatus("");
      }
    }, 800);
    return () => clearTimeout(timer);
  }, [project]);

  const patch = (p: Partial<ResearchProject>) => setProject((x) => (x ? { ...x, ...p } : x));
  const patchVariable = (i: number, p: Partial<ResearchVariable>) =>
    project && patch({ variables: project.variables.map((v, j) => (j === i ? { ...v, ...p } : v)) });
  const patchReference = (i: number, p: Partial<ResearchReference>) =>
    project && patch({ references: project.references.map((r, j) => (j === i ? { ...r, ...p } : r)) });

  const create = async () => {
    if (!newTitle.trim()) return;
    try {
      const d = await api.researchCreate({ title: newTitle.trim() });
      setNewTitle("");
      await refresh(d.project.id);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  const remove = async (id: string) => {
    if (!window.confirm(t("research.confirmDelete"))) return;
    try {
      await api.researchDelete(id);
      if (project?.id === id) {
        setProject(null);
        setDetail(null);
      }
      await refresh();
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("research.title")}
        className="surface flex h-[85vh] w-[72rem] max-w-[96vw] flex-col overflow-hidden rounded-2xl shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="research-panel"
      >
        <header className="flex items-center gap-3 border-b border-base px-5 py-3">
          <FlaskConical size={20} className="text-[var(--color-accent-text)]" aria-hidden />
          <h2 className="flex-1 text-lg font-semibold">{t("research.title")}</h2>
          {status && (
            <span className="text-xs text-muted" data-testid="research-status">
              {t(`research.${status}`)}
            </span>
          )}
          <button type="button" aria-label={t("research.close")} onClick={onClose}>
            <X size={18} />
          </button>
        </header>
        <div className="flex min-h-0 flex-1">
          <aside className="flex w-64 shrink-0 flex-col border-e border-base">
            <div className="space-y-1 border-b border-base p-2">
              <input
                className="input"
                placeholder={t("research.newPlaceholder")}
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void create()}
                aria-label={t("research.new")}
                data-testid="research-new"
              />
              <button
                type="button"
                className="btn w-full justify-center !py-1 text-xs"
                disabled={!newTitle.trim()}
                onClick={() => void create()}
                data-testid="research-create"
              >
                <Plus size={13} aria-hidden /> {t("research.create")}
              </button>
            </div>
            <ul className="flex-1 overflow-y-auto p-1">
              {index?.projects.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => void openProject(p.id)}
                    className={`w-full rounded-lg px-2 py-1.5 text-start text-xs ${
                      project?.id === p.id ? "bg-[var(--color-accent-soft)]" : "hover:bg-[var(--surface-3)]"
                    }`}
                    data-testid={`research-${p.id}`}
                  >
                    <span className="block truncate font-medium">{p.title}</span>
                    <span className="block text-[11px] text-muted">
                      {t(`research.kinds.${p.kind}`)} · {p.done}/{p.total}
                    </span>
                  </button>
                </li>
              ))}
              {index && index.projects.length === 0 && (
                <li className="px-2 py-1 text-xs text-muted">{t("research.empty")}</li>
              )}
            </ul>
          </aside>
          <section className="min-w-0 flex-1 overflow-y-auto p-4">
            {!project || !detail ? (
              <p className="text-sm text-muted">{t("research.noSelection")}</p>
            ) : (
              <div className="space-y-3 text-sm">
                <div className="flex flex-wrap gap-1" data-testid="research-stages">
                  {Object.entries(detail.stages).map(([stage, done]) => (
                    <span
                      key={stage}
                      className={`rounded-full px-2 py-0.5 text-[11px] ${
                        done ? "bg-[var(--color-ok)] text-white" : "bg-[var(--surface-3)] text-muted"
                      }`}
                    >
                      {t(`research.stages.${stage}`)}
                    </span>
                  ))}
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <label className="col-span-2 block text-xs">
                    <span className="text-muted">{t("research.fields.title")}</span>
                    <input
                      className="input mt-0.5"
                      value={project.title}
                      onChange={(e) => patch({ title: e.target.value })}
                      dir="auto"
                    />
                  </label>
                  <label className="block text-xs">
                    <span className="text-muted">{t("research.fields.kind")}</span>
                    <select
                      className="input mt-0.5"
                      value={project.kind}
                      onChange={(e) => patch({ kind: e.target.value })}
                    >
                      {(index?.kinds ?? []).map((k) => (
                        <option key={k} value={k}>
                          {t(`research.kinds.${k}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                <label className="block text-xs">
                  <span className="text-muted">{t("research.fields.problematique")}</span>
                  <textarea
                    className="input mt-0.5 min-h-16 w-full"
                    value={project.problematique}
                    onChange={(e) => patch({ problematique: e.target.value })}
                    dir="auto"
                  />
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {(["questions", "objectives", "hypotheses"] as const).map((key) => (
                    <label key={key} className="block text-xs">
                      <span className="text-muted">{t(`research.fields.${key}`)}</span>
                      <textarea
                        className="input mt-0.5 min-h-24 w-full"
                        value={project[key].join("\n")}
                        onChange={(e) => patch({ [key]: lines(e.target.value) })}
                        dir="auto"
                      />
                    </label>
                  ))}
                </div>

                <section className="space-y-1">
                  <div className="flex items-center gap-2">
                    <h3 className="text-xs font-semibold">{t("research.fields.variables")}</h3>
                    <button
                      type="button"
                      className="btn ms-auto !px-2 !py-0.5 text-xs"
                      onClick={() =>
                        patch({
                          variables: [
                            ...project.variables,
                            { name: "", role: "independent", measure: "scale", definition: "" },
                          ],
                        })
                      }
                    >
                      <Plus size={11} aria-hidden /> {t("research.addVariable")}
                    </button>
                  </div>
                  {project.variables.map((v, i) => (
                    <div key={i} className="flex items-center gap-1 text-xs">
                      <input
                        className="input !w-40"
                        placeholder={t("research.fields.variableName")}
                        value={v.name}
                        onChange={(e) => patchVariable(i, { name: e.target.value })}
                        aria-label={`${t("research.fields.variableName")} ${i + 1}`}
                      />
                      <select
                        className="input !w-32"
                        value={v.role}
                        onChange={(e) => patchVariable(i, { role: e.target.value })}
                        aria-label={`${t("research.fields.role")} ${i + 1}`}
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {t(`research.roles.${r}`)}
                          </option>
                        ))}
                      </select>
                      <select
                        className="input !w-28"
                        value={v.measure}
                        onChange={(e) => patchVariable(i, { measure: e.target.value })}
                        aria-label={`${t("research.fields.measure")} ${i + 1}`}
                      >
                        {MEASURES.map((m) => (
                          <option key={m} value={m}>
                            {t(`research.measures.${m}`)}
                          </option>
                        ))}
                      </select>
                      <input
                        className="input flex-1"
                        placeholder={t("research.definition")}
                        value={v.definition}
                        onChange={(e) => patchVariable(i, { definition: e.target.value })}
                        aria-label={`${t("research.definition")} ${i + 1}`}
                      />
                      <button
                        type="button"
                        aria-label={`${t("research.remove")} ${i + 1}`}
                        onClick={() => patch({ variables: project.variables.filter((_, j) => j !== i) })}
                      >
                        <Trash2 size={12} aria-hidden />
                      </button>
                    </div>
                  ))}
                </section>

                <section className="space-y-1">
                  <div className="flex items-center gap-2">
                    <h3 className="text-xs font-semibold">{t("research.fields.references")}</h3>
                    <button
                      type="button"
                      className="btn ms-auto !px-2 !py-0.5 text-xs"
                      onClick={() =>
                        patch({
                          references: [
                            ...project.references,
                            { authors: "", year: "", title: "", source: "", doi: "", verified: false },
                          ],
                        })
                      }
                    >
                      <Plus size={11} aria-hidden /> {t("research.addReference")}
                    </button>
                  </div>
                  {project.references.map((r, i) => (
                    <div key={i} className="flex items-center gap-1 text-xs">
                      <input
                        className="input !w-40"
                        placeholder={t("research.authors")}
                        value={r.authors}
                        onChange={(e) => patchReference(i, { authors: e.target.value })}
                        aria-label={`${t("research.authors")} ${i + 1}`}
                      />
                      <input
                        className="input !w-16"
                        placeholder={t("research.year")}
                        value={r.year}
                        onChange={(e) => patchReference(i, { year: e.target.value })}
                        aria-label={`${t("research.year")} ${i + 1}`}
                      />
                      <input
                        className="input flex-1"
                        placeholder={t("research.refTitle")}
                        value={r.title}
                        onChange={(e) => patchReference(i, { title: e.target.value })}
                        aria-label={`${t("research.refTitle")} ${i + 1}`}
                      />
                      <input
                        className="input !w-24"
                        placeholder={t("research.doi")}
                        value={r.doi}
                        onChange={(e) => patchReference(i, { doi: e.target.value })}
                        aria-label={`${t("research.doi")} ${i + 1}`}
                      />
                      <button
                        type="button"
                        aria-label={`${t("research.remove")} ${i + 1}`}
                        onClick={() => patch({ references: project.references.filter((_, j) => j !== i) })}
                      >
                        <Trash2 size={12} aria-hidden />
                      </button>
                    </div>
                  ))}
                </section>

                <label className="block text-xs">
                  <span className="text-muted">{t("research.fields.notes")}</span>
                  <textarea
                    className="input mt-0.5 min-h-20 w-full"
                    value={project.notes}
                    onChange={(e) => patch({ notes: e.target.value })}
                    dir="auto"
                  />
                </label>
                {error && <p className="text-xs text-[var(--color-err-text)]">{error}</p>}
                <button
                  type="button"
                  className="btn !py-0.5 text-xs text-[var(--color-err-text)]"
                  onClick={() => void remove(project.id)}
                >
                  <Trash2 size={12} aria-hidden /> {t("research.delete")}
                </button>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
