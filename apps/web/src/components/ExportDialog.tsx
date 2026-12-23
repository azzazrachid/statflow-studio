import { Code2, FileDown, Loader2, ShieldCheck, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { CodeLanguage, ReportFormat, ReportOutline, SavedDebate } from "../api/types";
import { chartImages, downloadBase64 } from "../lib/charts";
import { downloadText, isTauri, pickSaveAs } from "../lib/platform";
import { track } from "../lib/telemetry";
import { academyEvent } from "../store/academy";
import { useWorkflow } from "../store/workflow";

const EXT: Record<ReportFormat, string> = { docx: "docx", html: "html", pdf: "pdf" };
const CODE_EXT: Record<CodeLanguage, string> = { python: "py", r: "R", quarto: "qmd" };
const LEVELS = ["beginner", "standard", "expert"];
const THEMES = ["apa", "corporate", "minimal"] as const;
type ExportTab = "report" | "code" | "certificate";

/** Share step of the journey: Word / HTML / PDF report, the workflow as R / Python / Quarto code, or a
 * reproducibility certificate. */
export function ExportDialog({
  onClose,
  initialTab = "report",
}: {
  onClose: () => void;
  initialTab?: ExportTab;
}) {
  const { t, i18n } = useTranslation();
  const s = useWorkflow();
  const [tab, setTab] = useState<ExportTab>(initialTab);
  const [format, setFormat] = useState<ReportFormat>("docx");
  const [title, setTitle] = useState(s.title === "Untitled analysis" ? t("export.defaultTitle") : s.title);
  const [author, setAuthor] = useState(() => localStorage.getItem("statflow.author") ?? "");
  const [language, setLanguage] = useState(i18n.language);
  const [level, setLevel] = useState(
    LEVELS[(Number(localStorage.getItem("statflow.explanationLevel") ?? 2) || 2) - 1],
  );
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem("statflow.reportTheme");
    return THEMES.find((x) => x === saved) ?? "apa";
  });
  const [lang, setLang] = useState<CodeLanguage>("python");
  const [engine, setEngine] = useState("python");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [verifyNow, setVerifyNow] = useState(true);
  const [certMsg, setCertMsg] = useState<string | null>(null);

  const exportReport = async () => {
    setBusy(true);
    setMsg(null);
    localStorage.setItem("statflow.author", author);
    localStorage.setItem("statflow.reportTheme", theme);
    try {
      const ext = EXT[format];
      const path = isTauri()
        ? await pickSaveAs(`${title}.${ext}`, t(`export.formats.${format}`), [ext])
        : null;
      if (isTauri() && !path) return;
      const charts = await chartImages(s.results);
      const res = await api.exportReport({
        workflow: s.toWorkflow(),
        format,
        title,
        author,
        language,
        level,
        theme,
        charts,
        ...(path ? { path } : {}),
        ...(s.ui.report ? { outline: s.ui.report as ReportOutline } : {}),
        ...(Array.isArray(s.ui.debates) && s.ui.debates.length
          ? { debates: s.ui.debates as SavedDebate[] }
          : {}),
      });
      if (res.content_base64)
        downloadBase64(res.filename, res.content_base64, res.mime ?? "application/octet-stream");
      track("feature", { name: "report_export" });
      // the reproducibility appendix cites this script: give it to the user with the report
      if (res.script) downloadText(res.script.filename, res.script.content, "text/x-python");
      s.setJourney({ shared: true });
      const name = res.path ?? res.filename;
      const script = res.script_path ?? res.script?.filename;
      setMsg(script ? t("export.doneWithScript", { name, script }) : t("export.done", { name }));
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const exportCode = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const ext = CODE_EXT[lang];
      const path = isTauri()
        ? await pickSaveAs(`${title}.${ext}`, t(`export.languages.${lang}`), [ext])
        : null;
      if (isTauri() && !path) return;
      const res = await api.exportCode({
        workflow: s.toWorkflow(),
        language: lang,
        title,
        quarto_engine: engine,
        ...(path ? { path } : {}),
      });
      academyEvent("export_code");
      track("feature", { name: "code_export" });
      const content = (res as { content?: string }).content;
      if (content !== undefined) downloadText(res.filename, content, "text/plain");
      s.setJourney({ shared: true });
      setMsg(t("export.done", { name: res.path ?? res.filename }));
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const exportCertificate = async () => {
    setBusy(true);
    setMsg(null);
    setCertMsg(null);
    try {
      const resultHashes = Object.fromEntries(
        Object.entries(s.results)
          .map(([id, r]) => [id, r.hash ?? ""] as const)
          .filter(([, h]) => h),
      );
      const ext = EXT[format];
      const path = isTauri()
        ? await pickSaveAs(`${title}.${ext}`, t(`export.formats.${format}`), [ext])
        : null;
      if (isTauri() && !path) return;
      const res = await api.certificate({
        workflow: s.toWorkflow(),
        result_hashes: resultHashes,
        title,
        language,
        format,
        verify: verifyNow,
        ...(path ? { path } : {}),
      });
      if (res.content_base64) {
        downloadBase64(res.filename, res.content_base64, res.mime ?? "application/pdf");
      }
      const v = res.verification;
      setCertMsg(
        v
          ? v.identical
            ? t("export.certificateIdentical")
            : t("export.certificateChanged", { changed: v.changed, checked: v.checked })
          : t("export.certificateUnverified"),
      );
      track("feature", { name: "certificate" });
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("export.title")}
        className="surface w-[28rem] rounded-xl p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="export-dialog"
      >
        <div className="mb-3 flex items-center gap-2">
          <h2 className="flex-1 font-semibold">{t("export.title")}</h2>
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </div>
        <div role="tablist" className="mb-4 flex gap-1">
          {(["report", "code", "certificate"] as const).map((k) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={tab === k}
              className={`btn flex-1 justify-center ${tab === k ? "btn-primary" : ""}`}
              onClick={() => setTab(k)}
            >
              {k === "report" ? (
                <FileDown size={14} aria-hidden />
              ) : k === "code" ? (
                <Code2 size={14} aria-hidden />
              ) : (
                <ShieldCheck size={14} aria-hidden />
              )}
              {t(`export.${k}`)}
            </button>
          ))}
        </div>
        <div className="space-y-3 text-sm">
          <label className="block text-xs">
            <span className="text-muted">{t("export.docTitle")}</span>
            <input
              className="input mt-0.5"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              dir="auto"
            />
          </label>
          {tab === "report" ? (
            <>
              <label className="block text-xs">
                <span className="text-muted">{t("export.author")}</span>
                <input
                  className="input mt-0.5"
                  value={author}
                  onChange={(e) => setAuthor(e.target.value)}
                  dir="auto"
                />
              </label>
              <div className="grid grid-cols-3 gap-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("export.format")}</span>
                  <select
                    className="input mt-0.5"
                    value={format}
                    onChange={(e) => setFormat(e.target.value as ReportFormat)}
                    data-testid="export-format"
                  >
                    {(["docx", "html", "pdf"] as const).map((f) => (
                      <option key={f} value={f}>
                        {t(`export.formats.${f}`)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs">
                  <span className="text-muted">{t("export.language")}</span>
                  <select
                    className="input mt-0.5"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                  >
                    <option value="en">English</option>
                    <option value="fr">Français</option>
                    <option value="ar">العربية</option>
                  </select>
                </label>
                <label className="block text-xs">
                  <span className="text-muted">{t("export.level")}</span>
                  <select className="input mt-0.5" value={level} onChange={(e) => setLevel(e.target.value)}>
                    {LEVELS.map((l, i) => (
                      <option key={l} value={l}>
                        {t(`report.level${i + 1}`)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <fieldset className="text-xs">
                <legend className="text-muted">{t("export.theme")}</legend>
                <div className="mt-0.5 grid grid-cols-3 gap-2" data-testid="export-theme">
                  {THEMES.map((th) => (
                    <label
                      key={th}
                      className={`cursor-pointer rounded-lg border p-2 ${
                        theme === th
                          ? "border-[var(--color-accent)] ring-1 ring-[var(--color-accent)]"
                          : "border-base"
                      }`}
                    >
                      <input
                        type="radio"
                        name="report-theme"
                        value={th}
                        checked={theme === th}
                        onChange={() => setTheme(th)}
                        className="sr-only"
                      />
                      <span className="block font-medium">{t(`export.themes.${th}`)}</span>
                      <span className="block text-muted">{t(`export.themeHints.${th}`)}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <p className="text-xs text-muted">{t("export.reportHint")}</p>
              {!!s.ui.report && (
                <p className="text-xs text-muted" data-testid="export-outline">
                  {t("export.usesOutline")}
                </p>
              )}
              <button
                type="button"
                className="btn btn-primary w-full justify-center"
                onClick={() => void exportReport()}
                disabled={busy || !s.nodes.length}
                data-testid="export-report"
              >
                {busy ? (
                  <Loader2 size={14} className="animate-spin" aria-hidden />
                ) : (
                  <FileDown size={14} aria-hidden />
                )}
                {t("export.createReport")}
              </button>
            </>
          ) : tab === "code" ? (
            <>
              <div className="grid grid-cols-2 gap-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("export.codeLanguage")}</span>
                  <select
                    className="input mt-0.5"
                    value={lang}
                    onChange={(e) => setLang(e.target.value as CodeLanguage)}
                  >
                    {(["python", "r", "quarto"] as const).map((l) => (
                      <option key={l} value={l}>
                        {t(`export.languages.${l}`)}
                      </option>
                    ))}
                  </select>
                </label>
                {lang === "quarto" && (
                  <label className="block text-xs">
                    <span className="text-muted">{t("export.engine")}</span>
                    <select
                      className="input mt-0.5"
                      value={engine}
                      onChange={(e) => setEngine(e.target.value)}
                    >
                      <option value="python">Python</option>
                      <option value="r">R</option>
                    </select>
                  </label>
                )}
              </div>
              <p className="text-xs text-muted">{t("export.codeHint")}</p>
              <button
                type="button"
                className="btn btn-primary w-full justify-center"
                onClick={() => void exportCode()}
                disabled={busy || !s.nodes.length}
              >
                {busy ? (
                  <Loader2 size={14} className="animate-spin" aria-hidden />
                ) : (
                  <Code2 size={14} aria-hidden />
                )}
                {t("export.createCode")}
              </button>
            </>
          ) : (
            <>
              <p className="text-xs text-muted">{t("export.certificateHint")}</p>
              <div className="grid grid-cols-2 items-end gap-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("export.format")}</span>
                  <select
                    className="input mt-0.5"
                    value={format}
                    onChange={(e) => setFormat(e.target.value as ReportFormat)}
                    data-testid="certificate-format"
                  >
                    {(["pdf", "html", "docx"] as const).map((f) => (
                      <option key={f} value={f}>
                        {t(`export.formats.${f}`)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex items-center gap-2 pb-2 text-xs">
                  <input
                    type="checkbox"
                    checked={verifyNow}
                    onChange={(e) => setVerifyNow(e.target.checked)}
                  />
                  {t("export.certificateVerify")}
                </label>
              </div>
              <button
                type="button"
                className="btn btn-primary w-full justify-center"
                onClick={() => void exportCertificate()}
                disabled={busy || !s.nodes.length}
                data-testid="export-certificate"
              >
                {busy ? (
                  <Loader2 size={14} className="animate-spin" aria-hidden />
                ) : (
                  <ShieldCheck size={14} aria-hidden />
                )}
                {t("export.certificateDownload")}
              </button>
              {certMsg && (
                <p className="text-xs" data-testid="certificate-status">
                  {certMsg}
                </p>
              )}
            </>
          )}
          {msg && (
            <p className="break-all text-xs" role="status" data-testid="export-status">
              {msg}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
