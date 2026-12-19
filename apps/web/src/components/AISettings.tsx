import { KeyRound, Loader2, Lock, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { GuideSettings } from "../api/types";

/**
 * AI provider settings (§9): AI off by default; a local model through Ollama; or Claude with the user's own
 * key, which goes straight to the OS keychain (Windows Credential Manager) and is never kept by the UI.
 */
export function AISettings({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const [cfg, setCfg] = useState<GuideSettings | null>(null);
  const [key, setKey] = useState("");
  const [models, setModels] = useState<{ available: boolean; models: string[] } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    void api.guideSettings().then(setCfg);
  }, []);
  useEffect(() => {
    if (cfg?.provider === "ollama") void api.ollamaModels(cfg.ollama_url).then(setModels);
  }, [cfg?.provider, cfg?.ollama_url]);

  const save = async (patch: Partial<GuideSettings>) => {
    try {
      setCfg(await api.saveGuideSettings(patch));
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    }
  };
  const storeKey = async () => {
    try {
      const r = await api.saveKey(key.trim());
      setKey("");
      setCfg((c) => (c ? { ...c, has_key: r.has_key } : c));
      setMsg(t("ai.keySaved"));
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("ai.title")}
        className="surface max-h-[90vh] w-[30rem] overflow-auto rounded-xl p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        data-testid="ai-settings"
      >
        <div className="mb-3 flex items-center">
          <h2 className="flex-1 font-semibold">{t("ai.title")}</h2>
          <button type="button" className="btn !px-2" onClick={onClose} aria-label={t("shortcuts.close")}>
            <X size={14} aria-hidden />
          </button>
        </div>
        {!cfg ? (
          <Loader2 className="animate-spin" aria-hidden />
        ) : (
          <div className="space-y-4 text-sm">
            <fieldset className="space-y-2">
              <legend className="mb-1 font-medium">{t("ai.provider")}</legend>
              {(["off", "ollama", "anthropic"] as const).map((p) => (
                <label key={p} className="flex items-start gap-2 rounded-lg border border-base p-2">
                  <input
                    type="radio"
                    name="provider"
                    checked={cfg.provider === p}
                    onChange={() => void save({ provider: p })}
                  />
                  <span>
                    <span className="font-medium">{t(`ai.${p}`)}</span>
                    <span className="block text-xs text-muted">{t(`ai.${p}Hint`)}</span>
                  </span>
                </label>
              ))}
            </fieldset>

            {cfg.provider === "ollama" && (
              <div className="space-y-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("ai.ollamaUrl")}</span>
                  <input
                    className="input mt-0.5"
                    defaultValue={cfg.ollama_url}
                    onBlur={(e) => void save({ ollama_url: e.target.value })}
                  />
                </label>
                {models && !models.available ? (
                  <p className="text-xs text-[var(--color-warn-text)]">{t("ai.ollamaDown")}</p>
                ) : (
                  <label className="block text-xs">
                    <span className="text-muted">{t("ai.model")}</span>
                    <select
                      className="input mt-0.5"
                      value={cfg.ollama_model}
                      onChange={(e) => void save({ ollama_model: e.target.value })}
                    >
                      {[...new Set([cfg.ollama_model, ...(models?.models ?? [])])].map((m) => (
                        <option key={m}>{m}</option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
            )}

            {cfg.provider === "anthropic" && (
              <div className="space-y-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("ai.model")}</span>
                  <input
                    className="input mt-0.5"
                    defaultValue={cfg.anthropic_model}
                    onBlur={(e) => void save({ anthropic_model: e.target.value })}
                  />
                </label>
                <p className="flex items-center gap-1 text-xs">
                  <KeyRound size={13} aria-hidden /> {cfg.has_key ? t("ai.keyStored") : t("ai.noKey")}
                </p>
                <form
                  className="flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void storeKey();
                  }}
                >
                  <input
                    className="input"
                    type="password"
                    autoComplete="off"
                    value={key}
                    onChange={(e) => setKey(e.target.value)}
                    placeholder={t("ai.keyPlaceholder")}
                    aria-label={t("ai.keyPlaceholder")}
                  />
                  <button type="submit" className="btn" disabled={key.trim().length < 10}>
                    {t("ai.saveKey")}
                  </button>
                </form>
                {cfg.has_key && (
                  <button
                    type="button"
                    className="text-xs text-[var(--color-err-text)] underline"
                    onClick={() => void api.deleteKey().then((r) => setCfg({ ...cfg, has_key: r.has_key }))}
                  >
                    {t("ai.removeKey")}
                  </button>
                )}
                <p className="text-xs text-muted">{t("ai.keyWhere")}</p>
              </div>
            )}

            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={cfg.auto_approve}
                onChange={(e) => void save({ auto_approve: e.target.checked })}
              />
              {t("ai.autoApprove")}
            </label>
            <p className="flex items-start gap-1.5 rounded-lg bg-[var(--color-accent-soft)] p-2 text-xs">
              <Lock size={13} className="mt-0.5 shrink-0" aria-hidden /> {t("ai.privacy")}
            </p>
            {msg && (
              <p className="text-xs" role="status">
                {msg}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
