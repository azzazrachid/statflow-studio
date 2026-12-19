import { LayoutTemplate, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { useWorkflow } from "../store/workflow";

/** "Save this workflow as a template" (§6.2): stored in the user's own folder, reusable from Home. */
export function SaveTemplateDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const s = useWorkflow();
  const [title, setTitle] = useState(s.title);
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api.saveTemplate({
        title: title.trim(),
        description: description.trim(),
        workflow: s.toWorkflow(),
      });
      s.toast({ kind: "success", message: t("templates.saved", { title: title.trim() }) });
      onClose();
    } catch (e) {
      s.toast({ kind: "error", message: String((e as Error).message ?? e) });
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("templates.save")}
        className="surface w-[26rem] rounded-2xl p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="save-template"
      >
        <div className="flex items-center gap-2">
          <LayoutTemplate size={16} aria-hidden />
          <h2 className="flex-1 font-semibold">{t("templates.save")}</h2>
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </div>
        <p className="mt-2 text-xs text-muted">{t("templates.saveHint")}</p>
        <label className="mt-3 block text-sm">
          <span className="font-medium">{t("export.docTitle")}</span>
          <input className="input mt-1" value={title} onChange={(e) => setTitle(e.target.value)} dir="auto" />
        </label>
        <label className="mt-3 block text-sm">
          <span className="font-medium">{t("templates.description")}</span>
          <textarea
            className="input mt-1 min-h-16"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            dir="auto"
          />
        </label>
        <div className="mt-4 flex justify-end">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void save()}
            disabled={busy || !title.trim() || !s.nodes.length}
            data-testid="save-template-ok"
          >
            {t("templates.save")}
          </button>
        </div>
      </div>
    </div>
  );
}
