/**
 * AI mode, multi-agent configuration and coding agent settings (plan Stage 3, Preview): mode, automatic
 * setup from this PC's hardware, presets, a model per agent, and a time and cost estimate computed by the
 * engine (measured speed when available). Keys are never shown or stored here: the keychain fields below
 * in the dialog handle them.
 */
import { Gauge, Wand2 } from "lucide-react";
import { useEffect, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type {
  AgentEstimate,
  AgentPreset,
  AgentRole,
  AiMode,
  AutoSetup,
  ChatTurn,
  GuideSettings,
  ProviderKind,
} from "../api/types";
import { useWorkflow } from "../store/workflow";

export const AGENT_ROLES: AgentRole[] = [
  "data_analyst",
  "methodologist",
  "econometrician",
  "critical_reviewer",
];
const PRESET_ROLES: Record<AgentPreset, AgentRole[]> = {
  fast: ["methodologist", "critical_reviewer"],
  balanced: ["data_analyst", "methodologist", "econometrician", "critical_reviewer"],
  rigorous: AGENT_ROLES,
};

type Save = (patch: Partial<GuideSettings>) => Promise<void>;

/** "2 min", "45 s": the estimate's time in a short readable form. */
export function duration(seconds: number, t: TFunction): string {
  if (seconds < 90) return t("agentsCfg.seconds", { n: Math.max(1, Math.round(seconds)) });
  return t("agentsCfg.minutes", { n: Math.round(seconds / 60) });
}

export function AiModeChooser({ cfg, save }: { cfg: GuideSettings; save: Save }) {
  const { t } = useTranslation();
  return (
    <fieldset className="space-y-2" data-testid="ai-mode">
      <legend className="mb-1 font-medium">{t("agentsCfg.mode")}</legend>
      {(["off", "single", "multi"] as AiMode[]).map((m) => (
        <label key={m} className="flex items-start gap-2 rounded-lg border border-base p-2">
          <input
            type="radio"
            name="ai-mode"
            checked={cfg.ai_mode === m}
            onChange={() => void save({ ai_mode: m })}
            data-testid={`ai-mode-${m}`}
          />
          <span>
            <span className="font-medium">{t(`agentsCfg.modes.${m}`)}</span>
            <span className="block text-xs text-muted">{t(`agentsCfg.modes.${m}Hint`)}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

export function AutoSetupBox({ save }: { save: Save }) {
  const { t } = useTranslation();
  const [preference, setPreference] = useState<"private" | "balanced" | "quality">("balanced");
  const [result, setResult] = useState<AutoSetup | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      setResult(await api.agentsAutoSetup(preference));
    } finally {
      setBusy(false);
    }
  };
  const apply = async () => {
    if (!result) return;
    const patch: Partial<GuideSettings> = { ai_mode: result.ai_mode, agents_preset: result.agents_preset };
    if (result.provider) patch.provider = result.provider as ProviderKind;
    if (result.ollama_model) patch.ollama_model = result.ollama_model;
    await save(patch);
    setResult(null);
  };
  const ram = result?.hardware.ram ? (result.hardware.ram / 1024 ** 3).toFixed(1) : null;
  const vram = result?.hardware.vram ? (result.hardware.vram / 1024 ** 3).toFixed(1) : null;
  return (
    <div className="space-y-2 rounded-lg border border-base p-2" data-testid="auto-setup">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Wand2 size={14} aria-hidden />
        <span className="font-medium">{t("agentsCfg.auto")}</span>
        <select
          className="input !w-auto !py-0.5 text-xs"
          value={preference}
          onChange={(e) => setPreference(e.target.value as typeof preference)}
          aria-label={t("agentsCfg.preference")}
          data-testid="auto-preference"
        >
          {(["private", "balanced", "quality"] as const).map((p) => (
            <option key={p} value={p}>
              {t(`agentsCfg.preferences.${p}`)}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn !py-0.5 text-xs"
          onClick={run}
          disabled={busy}
          data-testid="auto-run"
        >
          {t("agentsCfg.autoRun")}
        </button>
      </div>
      {result && (
        <div className="space-y-1 text-xs" data-testid="auto-result">
          <p className="text-muted">
            {t("agentsCfg.detected", { ram: ram ?? "?", cores: result.hardware.cores ?? "?" })}
            {vram ? ` ${t("agentsCfg.detectedGpu", { vram })}` : ` ${t("agentsCfg.noGpu")}`}
          </p>
          <p>
            <span className="font-medium">{t("agentsCfg.suggestion")}</span>{" "}
            {t(`agentsCfg.modes.${result.ai_mode}`)} · {t(`agentsCfg.presets.${result.agents_preset}`)}
            {result.provider === "ollama" && result.ollama_model && ` · Ollama ${result.ollama_model}`}
            {(result.provider === "anthropic" || result.provider === "openai") &&
              ` · ${t(`ai.${result.provider}`)}`}
          </p>
          <ul className="list-disc ps-4">
            {result.reasons.map((r) => (
              <li key={r}>{t(`agentsCfg.reasons.${r}`)}</li>
            ))}
            {result.suggest_cloud && <li>{t("agentsCfg.reasons.suggest_cloud")}</li>}
            {result.provider === "ollama" && !result.ollama_running && (
              <li>{t("agentsCfg.reasons.ollama_down")}</li>
            )}
          </ul>
          <button
            type="button"
            className="btn btn-primary !py-0.5 text-xs"
            onClick={apply}
            data-testid="auto-apply"
          >
            {t("agentsCfg.apply")}
          </button>
        </div>
      )}
    </div>
  );
}

function RoleModel({ cfg, role, save }: { cfg: GuideSettings; role: AgentRole; save: Save }) {
  const { t } = useTranslation();
  const own = cfg.agent_models[role];
  const set = (provider: string, model: string) => {
    const next = { ...cfg.agent_models };
    if (provider) next[role] = { provider: provider as ProviderKind, model };
    else delete next[role];
    void save({ agent_models: next });
  };
  return (
    <tr className="border-t border-base">
      <td className="py-1 pe-2">{t(`agentsCfg.roles.${role}`)}</td>
      <td className="py-1 pe-2">
        <select
          className="input !w-auto !py-0.5 text-xs"
          value={own?.provider ?? ""}
          onChange={(e) => set(e.target.value, own?.model ?? "")}
          aria-label={t("agentsCfg.roleProvider", { role: t(`agentsCfg.roles.${role}`) })}
          data-testid={`role-provider-${role}`}
        >
          <option value="">{t("agentsCfg.sameAsAssistant")}</option>
          <option value="off">{t("agentsCfg.rulesOnly")}</option>
          <option value="ollama">{t("ai.ollama")}</option>
          <option value="openai">{t("ai.openai")}</option>
          <option value="anthropic">{t("ai.anthropic")}</option>
        </select>
      </td>
      <td className="py-1">
        {own && own.provider !== "off" && (
          <input
            className="input !py-0.5 text-xs"
            defaultValue={own.model}
            placeholder={t("ai.model")}
            onBlur={(e) => e.target.value !== own.model && set(own.provider, e.target.value.trim())}
            aria-label={t("agentsCfg.roleModel", { role: t(`agentsCfg.roles.${role}`) })}
            data-testid={`role-model-${role}`}
          />
        )}
      </td>
    </tr>
  );
}

/** The engine's estimate for the current data and the assistant's latest question. */
export function EstimateBox({ cfg }: { cfg: GuideSettings }) {
  const { t } = useTranslation();
  const [est, setEst] = useState<AgentEstimate | null>(null);
  const sig = JSON.stringify([
    cfg.ai_mode,
    cfg.agents_preset,
    cfg.agent_models,
    cfg.provider,
    cfg.ollama_model,
  ]);
  useEffect(() => {
    let live = true;
    const st = useWorkflow.getState();
    const turns = (st.ui.conversation as ChatTurn[] | undefined) ?? [];
    // the latest question asked in the assistant (without a leading /debate), if any
    const last = [...turns].reverse().find((x) => x.role === "user")?.content ?? "";
    const question = last.replace(/^\/debate\s*/i, "");
    api.agentsEstimate(st.toWorkflow(), question).then(
      (e) => live && setEst(e),
      () => live && setEst(null),
    );
    return () => {
      live = false;
    };
  }, [sig]);
  if (!est) return null;
  if (!est.roles.length) return <p className="text-xs text-muted">{t("agentsCfg.noModelRoles")}</p>;
  const measured = est.roles.every((r) => r.source === "measured");
  return (
    <div className="space-y-1 rounded-lg bg-[var(--surface-3)] p-2 text-xs" data-testid="agents-estimate">
      <p className="flex items-center gap-1.5 font-medium">
        <Gauge size={13} aria-hidden />
        {t("agentsCfg.estimate", {
          min: duration(est.seconds_min, t),
          max: duration(est.seconds_max, t),
          calls: est.model_calls_max,
        })}
      </p>
      <p>
        {t("agentsCfg.tokens", {
          input: est.tokens_in.toLocaleString(),
          output: est.tokens_out.toLocaleString(),
        })}{" "}
        {est.cost_usd === null
          ? t("agentsCfg.costUnknown")
          : est.cost_usd === 0
            ? t("agentsCfg.costFree")
            : t("agentsCfg.cost", { usd: est.cost_usd.toFixed(4), date: est.prices_checked })}
      </p>
      <p className="text-muted">
        {measured ? t("agentsCfg.measured") : t("agentsCfg.defaults")}{" "}
        {est.measured_prompt ? t("agentsCfg.promptMeasured") : t("agentsCfg.promptTypical")}
      </p>
      {est.leaves_machine && <p className="text-[var(--color-warn-text)]">{t("agentsCfg.leaves")}</p>}
    </div>
  );
}

export function AgentsSettings({ cfg, save }: { cfg: GuideSettings; save: Save }) {
  const { t } = useTranslation();
  if (cfg.ai_mode !== "multi") return null;
  const speaking = PRESET_ROLES[cfg.agents_preset];
  return (
    <fieldset className="space-y-2" data-testid="agents-settings">
      <legend className="mb-1 font-medium">{t("agentsCfg.title")}</legend>
      <div className="flex flex-wrap gap-2">
        {(["fast", "balanced", "rigorous"] as AgentPreset[]).map((p) => (
          <label
            key={p}
            className={`flex-1 cursor-pointer rounded-lg border p-2 text-xs ${cfg.agents_preset === p ? "border-[var(--color-accent)]" : "border-base"}`}
          >
            <input
              type="radio"
              name="agents-preset"
              className="me-1"
              checked={cfg.agents_preset === p}
              onChange={() => void save({ agents_preset: p })}
              data-testid={`preset-${p}`}
            />
            <span className="font-medium">{t(`agentsCfg.presets.${p}`)}</span>
            <span className="block text-muted">{t(`agentsCfg.presets.${p}Hint`)}</span>
          </label>
        ))}
      </div>
      <table className="w-full text-start text-xs">
        <thead>
          <tr className="text-muted">
            <th className="text-start">{t("agentsCfg.agent")}</th>
            <th className="text-start">{t("agentsCfg.provider")}</th>
            <th className="text-start">{t("ai.model")}</th>
          </tr>
        </thead>
        <tbody>
          {AGENT_ROLES.filter((r) => speaking.includes(r)).map((r) => (
            <RoleModel key={r} cfg={cfg} role={r} save={save} />
          ))}
        </tbody>
      </table>
      <p className="text-xs text-muted">{t("agentsCfg.alwaysRules")}</p>
      <EstimateBox cfg={cfg} />
    </fieldset>
  );
}

export function CodingAgentSettings({ cfg, save }: { cfg: GuideSettings; save: Save }) {
  const { t } = useTranslation();
  const [suggested, setSuggested] = useState<string | null>(null);
  return (
    <details className="rounded-lg border border-base p-2 text-xs" data-testid="coding-agent-settings">
      <summary className="cursor-pointer font-medium">{t("agentsCfg.coding.title")}</summary>
      <div className="mt-2 space-y-2">
        <label className="block">
          <span className="text-muted">{t("agentsCfg.coding.path")}</span>
          <input
            className="input mt-0.5"
            defaultValue={cfg.opencode_path}
            placeholder={t("agentsCfg.coding.pathHint")}
            onBlur={(e) =>
              e.target.value !== cfg.opencode_path && void save({ opencode_path: e.target.value.trim() })
            }
            data-testid="opencode-path"
          />
        </label>
        <label className="block">
          <span className="text-muted">{t("agentsCfg.coding.model")}</span>
          <input
            className="input mt-0.5"
            defaultValue={cfg.opencode_model}
            key={cfg.opencode_model}
            placeholder="ollama/qwen2.5:7b"
            onBlur={(e) =>
              e.target.value !== cfg.opencode_model && void save({ opencode_model: e.target.value.trim() })
            }
            data-testid="opencode-model"
          />
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn !py-0.5 text-xs"
            onClick={async () => setSuggested((await api.agentsAutoSetup("balanced")).coding_agent)}
            data-testid="coding-suggest"
          >
            {t("agentsCfg.coding.suggest")}
          </button>
          {suggested !== null &&
            (suggested ? (
              <>
                <span className="font-mono">{suggested}</span>
                <button
                  type="button"
                  className="btn btn-primary !py-0.5 text-xs"
                  onClick={() => void save({ opencode_model: suggested })}
                  data-testid="coding-use"
                >
                  {t("agentsCfg.apply")}
                </button>
              </>
            ) : (
              <span className="text-muted">{t("agentsCfg.coding.noSuggestion")}</span>
            ))}
        </div>
        {suggested?.startsWith("opencode/") && <p className="text-muted">{t("agentsCfg.coding.lowRam")}</p>}
        <p className="text-muted">
          {cfg.opencode_hosted_consent
            ? t("agentsCfg.coding.consentGiven")
            : t("agentsCfg.coding.consentAsked")}
        </p>
      </div>
    </details>
  );
}
