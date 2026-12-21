import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import type { AgentEstimate, GuideSettings, SavedDebate } from "../api/types";
import fixture from "./__fixtures__/debate.json";

const api = vi.hoisted(() => ({ agentsEstimate: vi.fn(), agentsAutoSetup: vi.fn() }));
vi.mock("../api/client", () => ({ api, ApiError: class extends Error {} }));

import { AgentsSettings, AiModeChooser, AutoSetupBox, EstimateBox } from "./AgentsSettings";
import { RecommendationCard } from "./RecommendationCard";

const CFG = {
  provider: "ollama",
  ollama_model: "qwen2.5:3b",
  ai_mode: "multi",
  agents_preset: "fast",
  agent_models: {},
  opencode_path: "",
  opencode_model: "",
  opencode_hosted_consent: false,
} as unknown as GuideSettings;
const GB = 1024 ** 3;
const EST: AgentEstimate = {
  mode: "multi",
  preset: "fast",
  rounds: 1,
  roles: [
    { role: "methodologist", model: "ollama:qwen2.5:3b", local: true, seconds: 36, source: "default" },
    { role: "critical_reviewer", model: "ollama:qwen2.5:3b", local: true, seconds: 36, source: "default" },
  ],
  seconds_min: 72,
  seconds_max: 144,
  model_calls_max: 4,
  tokens_in: 4000,
  tokens_out: 700,
  cost_usd: 0,
  prices_checked: "2026-12-21",
  leaves_machine: false,
  prompt_tokens: 2000,
  measured_prompt: true,
};

beforeEach(() => {
  api.agentsEstimate.mockReset().mockResolvedValue(EST);
  api.agentsAutoSetup.mockReset();
});

describe("AI mode and multi-agent settings", () => {
  it("saves the chosen mode", () => {
    const save = vi.fn().mockResolvedValue(undefined);
    render(<AiModeChooser cfg={CFG} save={save} />);
    fireEvent.click(screen.getByTestId("ai-mode-off"));
    expect(save).toHaveBeenCalledWith({ ai_mode: "off" });
  });

  it("shows presets and only the agents the preset lets speak; a role can get its own model", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    render(<AgentsSettings cfg={CFG} save={save} />);
    expect(screen.getByTestId("role-provider-methodologist")).toBeTruthy();
    expect(screen.queryByTestId("role-provider-data_analyst")).toBeNull(); // Fast: 2 agents
    fireEvent.change(screen.getByTestId("role-provider-critical_reviewer"), {
      target: { value: "anthropic" },
    });
    expect(save).toHaveBeenCalledWith({
      agent_models: { critical_reviewer: { provider: "anthropic", model: "" } },
    });
    fireEvent.click(screen.getByTestId("preset-rigorous"));
    expect(save).toHaveBeenCalledWith({ agents_preset: "rigorous" });
    expect(await screen.findByTestId("agents-estimate")).toBeTruthy();
  });

  it("is hidden unless multi-agent mode is on", () => {
    render(<AgentsSettings cfg={{ ...CFG, ai_mode: "single" }} save={vi.fn()} />);
    expect(screen.queryByTestId("agents-settings")).toBeNull();
  });

  it("states the estimate and where its numbers come from", async () => {
    render(<EstimateBox cfg={CFG} />);
    const box = await screen.findByTestId("agents-estimate");
    expect(box.textContent).toContain("about 72 s to 2 min (4 model calls at most)");
    expect(box.textContent).toContain("No cost: local models.");
    expect(box.textContent).toContain("not yet measured on this PC");
    expect(box.textContent).toContain("measured on your data");
  });

  it("shows cloud costs from published prices and warns that facts leave the PC", async () => {
    api.agentsEstimate.mockResolvedValue({
      ...EST,
      roles: EST.roles.map((r) => ({ ...r, local: false, source: "measured", runs: 3 })),
      cost_usd: 0.0024,
      leaves_machine: true,
    });
    render(<EstimateBox cfg={CFG} />);
    const box = await screen.findByTestId("agents-estimate");
    expect(box.textContent).toContain("$0.0024");
    expect(box.textContent).toContain("measured in your earlier debates");
    expect(box.textContent).toContain("never your rows");
  });

  it("auto setup explains its suggestion and applies it only on request", async () => {
    api.agentsAutoSetup.mockResolvedValue({
      ai_mode: "single",
      agents_preset: "fast",
      provider: "ollama",
      ollama_model: "qwen2.5:3b",
      reasons: ["cpu_only", "low_ram"],
      suggest_cloud: true,
      hardware: { ram: 8 * GB, vram: null, cores: 8 },
      ollama_running: true,
      coding_agent: "opencode/deepseek-v4.1-flash-free",
    });
    const save = vi.fn().mockResolvedValue(undefined);
    render(<AutoSetupBox save={save} />);
    fireEvent.click(screen.getByTestId("auto-run"));
    const result = await screen.findByTestId("auto-result");
    expect(result.textContent).toContain("8.0 GB memory, 8 cores");
    expect(result.textContent).toContain("Less than 12 GB");
    expect(result.textContent).toContain("never chosen for you");
    expect(save).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId("auto-apply"));
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith({
        ai_mode: "single",
        agents_preset: "fast",
        provider: "ollama",
        ollama_model: "qwen2.5:3b",
      }),
    );
  });

  it("the card says why only the rules spoke", () => {
    const debate = { ...(fixture as unknown as SavedDebate), mode_note: "multi_off" as const };
    render(<RecommendationCard debate={debate} inReport onReport={() => undefined} />);
    expect(screen.getByTestId("debate-mode-note").textContent).toContain("Multi-agent mode is off");
  });
});
