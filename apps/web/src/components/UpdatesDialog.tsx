import { Download, Loader2, RefreshCw, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  autoCheckEnabled,
  checkForUpdate,
  installUpdate,
  setAutoCheck,
  type UpdateState,
} from "../lib/updates";

const DOWNLOAD_PAGE = "https://azzazrachid.github.io/statflow-studio/download/";

/** "Check for updates": asks before anything is downloaded; nothing happens in the background by default. */
export function UpdatesDialog({ onClose, initial }: { onClose: () => void; initial?: UpdateState }) {
  const { t } = useTranslation();
  const [state, setState] = useState<UpdateState | null>(initial ?? null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<number | null | undefined>(undefined);
  const [auto, setAuto] = useState(autoCheckEnabled);

  const check = async () => {
    setBusy(true);
    setState(await checkForUpdate());
    setBusy(false);
  };
  useEffect(() => {
    if (!initial) void check();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const install = async () => {
    setProgress(null);
    try {
      await installUpdate(setProgress);
    } catch (e) {
      setProgress(undefined);
      setState({ kind: "error", message: e instanceof Error ? e.message : String(e) });
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("updates.title")}
        className="surface w-[26rem] rounded-xl p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="updates-dialog"
      >
        <div className="mb-3 flex items-center gap-2">
          <h2 className="flex-1 font-semibold">{t("updates.title")}</h2>
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </div>
        <div className="space-y-3 text-sm" role="status" aria-live="polite" data-testid="updates-status">
          {busy || !state ? (
            <p className="flex items-center gap-2 text-muted">
              <Loader2 size={14} className="animate-spin" aria-hidden /> {t("updates.checking")}
            </p>
          ) : state.kind === "unsupported" ? (
            <p>
              {t("updates.unsupported")}{" "}
              <a
                className="text-[var(--color-accent-text)] underline"
                href={DOWNLOAD_PAGE}
                target="_blank"
                rel="noreferrer"
              >
                {t("updates.downloadPage")}
              </a>
            </p>
          ) : state.kind === "none" ? (
            <p>{t("updates.latest", { version: state.current })}</p>
          ) : state.kind === "error" ? (
            <p className="text-[var(--color-err-text)]">{t("updates.error", { message: state.message })}</p>
          ) : (
            <>
              <p className="font-medium">
                {t("updates.available", { version: state.version, current: state.current })}
              </p>
              {state.notes && (
                <pre
                  className="max-h-40 overflow-auto whitespace-pre-wrap rounded border border-base p-2 text-xs"
                  dir="auto"
                >
                  {state.notes}
                </pre>
              )}
              <p className="text-xs text-muted">{t("updates.installHint")}</p>
              {progress !== undefined ? (
                <div>
                  <progress
                    className="w-full"
                    max={1}
                    value={progress ?? undefined}
                    aria-label={t("updates.downloading")}
                  />
                  <p className="text-xs text-muted">{t("updates.downloading")}</p>
                </div>
              ) : (
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="btn btn-primary flex-1 justify-center"
                    onClick={() => void install()}
                  >
                    <Download size={14} aria-hidden />
                    {t("updates.install")}
                  </button>
                  <button type="button" className="btn flex-1 justify-center" onClick={onClose}>
                    {t("updates.later")}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
        <div className="mt-4 flex items-center justify-between gap-2 border-t border-base pt-3 text-xs">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={auto}
              onChange={(e) => {
                setAuto(e.target.checked);
                setAutoCheck(e.target.checked);
              }}
              data-testid="updates-auto"
            />
            {t("updates.autoCheck")}
          </label>
          <button
            type="button"
            className="btn !px-2 !py-1 text-xs"
            onClick={() => void check()}
            disabled={busy}
          >
            <RefreshCw size={12} aria-hidden />
            {t("updates.checkNow")}
          </button>
        </div>
      </div>
    </div>
  );
}
