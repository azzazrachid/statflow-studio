import { Cpu, Download, KeyRound, Loader2, Lock, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { AgentsSettings, AiModeChooser, AutoSetupBox, CodingAgentSettings } from "./AgentsSettings";
import { api, ApiError, type KeyProvider } from "../api/client";
import type { GuideSettings, HardwareInfo, ProviderKind } from "../api/types";
import { useDock } from "../store/dock";

/** Cosmetic change sets (colours, titles, bins) applied without the diff-card click; off by default. */
function AutoCosmetic() {
  const { t } = useTranslation();
  const on = useDock((d) => d.autoCosmetic);
  return (
    <label className="flex items-start gap-2 text-xs">
      <input
        type="checkbox"
        checked={on}
        onChange={(e) => useDock.getState().setAutoCosmetic(e.target.checked)}
        data-testid="auto-cosmetic"
      />
      {t("ai.autoCosmetic")}
    </label>
  );
}

const GB = 1024 ** 3;
export const gb = (bytes: number | null | undefined) => (bytes ? (bytes / GB).toFixed(1) : "?");

/** A key for one provider: goes straight to the OS keychain and is never kept by the interface. */
function KeyField(props: { provider: KeyProvider; stored: boolean; onChange: (stored: boolean) => void }) {
  const { t } = useTranslation();
  const [key, setKey] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const store = async () => {
    try {
      const r = await api.saveKey(key.trim(), props.provider);
      setKey("");
      props.onChange(r.has_keys[props.provider]);
      setMsg(t("ai.keySaved"));
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    }
  };
  return (
    <div className="space-y-1">
      <p className="flex items-center gap-1 text-xs">
        <KeyRound size={13} aria-hidden /> {props.stored ? t("ai.keyStored") : t("ai.noKey")}
      </p>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void store();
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
          data-testid={`key-${props.provider}`}
        />
        <button type="submit" className="btn" disabled={key.trim().length < 10}>
          {t("ai.saveKey")}
        </button>
      </form>
      {props.stored && (
        <button
          type="button"
          className="text-xs text-[var(--color-err-text)] underline"
          onClick={() =>
            void api.deleteKey(props.provider).then((r) => props.onChange(r.has_keys[props.provider]))
          }
        >
          {t("ai.removeKey")}
        </button>
      )}
      {msg && (
        <p className="text-xs" role="status">
          {msg}
        </p>
      )}
    </div>
  );
}

/** What this computer can run, and downloading a model after its exact size is shown (brief §3.1). */
function LocalModels(props: { current: string; onUse: (name: string) => void }) {
  const { t } = useTranslation();
  const [hw, setHw] = useState<HardwareInfo | null>(null);
  const [confirm, setConfirm] = useState<{ name: string; size: number } | null>(null);
  const [progress, setProgress] = useState<{
    name: string;
    status: string;
    done?: number;
    total?: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const load = () =>
    void api
      .hardware()
      .then(setHw)
      .catch(() => setHw(null));
  useEffect(load, []);

  const ask = async (name: string) => {
    setError(null);
    try {
      const r = await api.ollamaSize(name);
      setConfirm({ name, size: r.size });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  };
  const pull = async (name: string) => {
    setConfirm(null);
    abort.current = new AbortController();
    setProgress({ name, status: "start" });
    let failed: string | null = null;
    await api
      .ollamaPull(
        name,
        (e) => {
          if (e.error) failed = e.error;
          setProgress({
            name,
            status: e.status,
            done: e.completed ?? undefined,
            total: e.total ?? undefined,
          });
        },
        abort.current.signal,
      )
      .catch((e) => (failed = String(e)));
    setProgress(null);
    if (failed) setError(failed);
    else if (!abort.current.signal.aborted) props.onUse(name);
    load();
  };

  if (!hw) return null;
  const h = hw.hardware;
  return (
    <div className="space-y-2 rounded-lg border border-base p-2 text-xs" data-testid="local-models">
      <p className="flex items-center gap-1 font-medium">
        <Cpu size={13} aria-hidden /> {t("ai.hardware.title")}
      </p>
      <p className="text-muted">
        {t("ai.hardware.summary", {
          ram: gb(h.ram),
          gpu: h.gpus.length ? `${h.gpus[0].name} (${gb(h.vram)} GB)` : t("ai.hardware.noGpu"),
        })}
      </p>
      {!hw.ollama_running && <p className="text-[var(--color-warn-text)]">{t("ai.ollamaDown")}</p>}
      <ul className="space-y-1">
        {hw.models.map((m) => (
          <li key={m.name} className="flex items-center gap-2">
            <span className="flex-1 font-mono">
              {m.name}
              {m.name === hw.recommended && (
                <span className="ms-1 rounded bg-[var(--color-accent-soft)] px-1 font-sans text-[var(--color-accent-text)]">
                  {t("ai.hardware.recommended")}
                </span>
              )}
            </span>
            <span className="text-muted">{m.size ? `${gb(m.size)} GB` : "—"}</span>
            <span className="w-24 text-end">{t(`ai.hardware.fits.${m.fits}`)}</span>
            {m.installed ? (
              <button
                type="button"
                className="btn !px-1.5 !py-0.5 text-xs"
                onClick={() => props.onUse(m.name)}
                disabled={m.name === props.current}
              >
                {m.name === props.current ? t("ai.hardware.inUse") : t("guide.useThis")}
              </button>
            ) : (
              <button
                type="button"
                className="btn !px-1.5 !py-0.5 text-xs"
                onClick={() => void ask(m.name)}
                disabled={!hw.ollama_running || !!progress}
                data-testid={`pull-${m.name}`}
              >
                <Download size={12} aria-hidden /> {t("ai.hardware.download")}
              </button>
            )}
          </li>
        ))}
      </ul>
      <p className="text-[11px] text-muted">
        {t("ai.hardware.rule", {
          factor: hw.rule.factor,
          working: hw.rule.working_gb,
          share: Math.round(hw.rule.ram_share * 100),
        })}
      </p>
      {confirm && (
        <div
          className="surface-2 space-y-1 rounded-lg border border-base p-2"
          role="group"
          data-testid="pull-confirm"
        >
          <p>{t("ai.hardware.confirm", { name: confirm.name, size: gb(confirm.size) })}</p>
          <div className="flex gap-1">
            <button
              type="button"
              className="btn btn-primary !py-0.5 text-xs"
              onClick={() => void pull(confirm.name)}
            >
              {t("ai.hardware.download")}
            </button>
            <button type="button" className="btn !py-0.5 text-xs" onClick={() => setConfirm(null)}>
              {t("guide.dismiss")}
            </button>
          </div>
        </div>
      )}
      {progress && (
        <div className="space-y-1" role="status">
          <p>
            {progress.name}: {progress.status}
          </p>
          {progress.total ? (
            <progress className="w-full" value={progress.done ?? 0} max={progress.total} />
          ) : (
            <Loader2 size={13} className="animate-spin" aria-hidden />
          )}
          <button type="button" className="btn !py-0.5 text-xs" onClick={() => abort.current?.abort()}>
            {t("assistant.stop")}
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-[var(--color-err-text)]">
          {error}
        </p>
      )}
    </div>
  );
}

function NumberField(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onSave: (v: number) => void;
}) {
  return (
    <label className="block text-xs">
      <span className="text-muted">{props.label}</span>
      <input
        className="input mt-0.5"
        type="number"
        min={props.min}
        max={props.max}
        step={props.step}
        defaultValue={props.value}
        onBlur={(e) => {
          const v = Number(e.target.value);
          if (Number.isFinite(v) && v >= props.min && v <= props.max) props.onSave(v);
        }}
      />
    </label>
  );
}

/**
 * Assistant settings (brief §3): AI off by default; local models through Ollama or an OpenAI-compatible
 * server; online APIs with the user's own key, which goes straight to the OS keychain.
 */
export function AISettings({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const [cfg, setCfg] = useState<GuideSettings | null>(null);
  const [models, setModels] = useState<{ available: boolean; models: string[] } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    void api.guideSettings().then(setCfg);
  }, []);
  useEffect(() => {
    if (cfg?.provider === "ollama") void api.ollamaModels(cfg.ollama_url).then(setModels);
    else if (cfg?.provider === "openai") void api.providerModels("openai", cfg.openai_url).then(setModels);
  }, [cfg?.provider, cfg?.ollama_url, cfg?.openai_url]);

  const save = async (patch: Partial<GuideSettings>) => {
    try {
      setCfg(await api.saveGuideSettings(patch));
      setMsg(null);
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message : String(e));
    }
  };
  const setKeys = (provider: KeyProvider, stored: boolean) =>
    setCfg((c) => (c ? { ...c, has_keys: { ...c.has_keys, [provider]: stored } } : c));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("ai.title")}
        className="surface max-h-[90vh] w-[32rem] overflow-auto rounded-xl p-5 shadow-xl"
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
            <AiModeChooser cfg={cfg} save={save} />
            <AutoSetupBox save={save} />
            {cfg.ai_mode === "off" && <p className="text-xs text-muted">{t("agentsCfg.offNote")}</p>}
            <fieldset className="space-y-2">
              <legend className="mb-1 font-medium">{t("ai.provider")}</legend>
              {(["off", "ollama", "openai", "anthropic"] as ProviderKind[]).map((p) => (
                <label key={p} className="flex items-start gap-2 rounded-lg border border-base p-2">
                  <input
                    type="radio"
                    name="provider"
                    checked={cfg.provider === p}
                    onChange={() => void save({ provider: p })}
                    data-testid={`provider-${p}`}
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
                <LocalModels current={cfg.ollama_model} onUse={(name) => void save({ ollama_model: name })} />
              </div>
            )}

            {cfg.provider === "openai" && (
              <div className="space-y-2">
                <label className="block text-xs">
                  <span className="text-muted">{t("ai.openaiUrl")}</span>
                  <input
                    className="input mt-0.5"
                    defaultValue={cfg.openai_url}
                    onBlur={(e) => void save({ openai_url: e.target.value })}
                    data-testid="openai-url"
                  />
                  <span className="mt-0.5 block text-[11px] text-muted">{t("ai.openaiUrlHint")}</span>
                </label>
                <label className="block text-xs">
                  <span className="text-muted">{t("ai.model")}</span>
                  <input
                    className="input mt-0.5"
                    list="openai-models"
                    defaultValue={cfg.openai_model}
                    onBlur={(e) => void save({ openai_model: e.target.value })}
                  />
                  <datalist id="openai-models">
                    {(models?.models ?? []).map((m) => (
                      <option key={m} value={m} />
                    ))}
                  </datalist>
                </label>
                {models && !models.available && (
                  <p className="text-xs text-[var(--color-warn-text)]">{t("ai.openaiDown")}</p>
                )}
                <p className="text-xs text-muted">{t("ai.openaiKeyOptional")}</p>
                <KeyField
                  provider="openai"
                  stored={cfg.has_keys.openai}
                  onChange={(v) => setKeys("openai", v)}
                />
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
                <KeyField
                  provider="anthropic"
                  stored={cfg.has_keys.anthropic}
                  onChange={(v) => setKeys("anthropic", v)}
                />
                <p className="text-xs text-muted">{t("ai.keyWhere")}</p>
              </div>
            )}

            <AutoCosmetic />

            {cfg.provider !== "off" && (
              <details className="text-xs" data-testid="model-settings">
                <summary className="cursor-pointer font-medium">{t("ai.modelSettings")}</summary>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  <NumberField
                    label={t("ai.temperatureActions")}
                    value={cfg.temperature_actions}
                    min={0}
                    max={2}
                    step={0.1}
                    onSave={(v) => void save({ temperature_actions: v })}
                  />
                  <NumberField
                    label={t("ai.temperatureExplain")}
                    value={cfg.temperature_explain}
                    min={0}
                    max={2}
                    step={0.1}
                    onSave={(v) => void save({ temperature_explain: v })}
                  />
                  <NumberField
                    label={t("ai.maxTokens")}
                    value={cfg.max_tokens}
                    min={64}
                    max={200000}
                    step={64}
                    onSave={(v) => void save({ max_tokens: v })}
                  />
                  <NumberField
                    label={t("ai.timeout")}
                    value={cfg.timeout_s}
                    min={5}
                    max={3600}
                    step={5}
                    onSave={(v) => void save({ timeout_s: v })}
                  />
                  <label className="col-span-2 block">
                    <span className="text-muted">{t("ai.toolMode")}</span>
                    <select
                      className="input mt-0.5"
                      value={cfg.tool_mode}
                      onChange={(e) => void save({ tool_mode: e.target.value as GuideSettings["tool_mode"] })}
                    >
                      {(["auto", "tools", "json", "parser"] as const).map((m) => (
                        <option key={m} value={m}>
                          {t(`ai.toolModes.${m}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              </details>
            )}

            <AgentsSettings cfg={cfg} save={save} />
            <CodingAgentSettings cfg={cfg} save={save} />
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
