import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import type { AgentEvent, WsStatus } from "../api/types";

const api = vi.hoisted(() => ({
  agentStart: vi.fn(),
  agentStream: vi.fn(),
  agentDecide: vi.fn(),
  agentCancel: vi.fn(),
  saveGuideSettings: vi.fn(),
  wsStatus: vi.fn(),
}));
vi.mock("../api/client", () => ({
  api,
  ApiError: class ApiError extends Error {
    constructor(
      message: string,
      public status: number,
    ) {
      super(message);
    }
  },
}));

import { AgentPanel } from "./AgentPanel";

const STATUS: WsStatus = {
  folder: "C:/data/workspace/ws1",
  python_running: false,
  rscript: null,
  opencode: { found: true, path: "opencode", version: "2.6.6", tested: true },
  opencode_model: "",
  hosted_consent: false,
  agent_running: false,
  terms_checked: "2026-12-20",
};
const MODELS = [
  { id: "ollama/qwen2.5:7b", name: "Qwen local", terms: "local" },
  { id: "opencode/deepseek-v4.1-flash-free", name: "DeepSeek free", terms: "zero_retention" },
  { id: "opencode/iceman-free", name: "Iceman free", terms: "check_terms" },
];

function panel(status: WsStatus = STATUS) {
  return render(
    <AgentPanel ws="ws1" status={status} onStatus={() => undefined} onFilesChanged={() => undefined} />,
  );
}

beforeEach(() => {
  Object.values(api).forEach((f) => f.mockReset());
  api.agentStart.mockResolvedValue({ models: MODELS, model: "" });
  api.saveGuideSettings.mockResolvedValue({});
  api.agentDecide.mockResolvedValue({ decided: true });
});

describe("OpenCode agent panel", () => {
  it("explains how to install OpenCode when it is missing, and offers nothing it cannot do", () => {
    panel({ ...STATUS, opencode: { found: false } });
    expect(screen.getByTestId("agent-missing").textContent).toContain("opencode.ai");
    expect(screen.queryByTestId("agent-prompt")).toBeNull();
  });

  it("refuses OpenCode versions whose permission rules StatFlow cannot enforce", () => {
    panel({ ...STATUS, opencode: { found: true, version: "1.19.3", supported: false } });
    expect(screen.getByTestId("agent-unsupported").textContent).toContain("1.19.3");
    expect(screen.queryByTestId("agent-start")).toBeNull();
  });

  it("hides models whose terms allow retention until asked, and asks consent for hosted models", async () => {
    panel();
    fireEvent.click(screen.getByTestId("agent-start"));
    const select = (await screen.findByTestId("agent-model")) as HTMLSelectElement;
    const ids = () => [...select.options].map((o) => o.value).filter(Boolean);
    expect(ids()).toEqual(["ollama/qwen2.5:7b", "opencode/deepseek-v4.1-flash-free"]);
    fireEvent.click(screen.getByLabelText("Show all models"));
    expect(ids()).toContain("opencode/iceman-free");

    fireEvent.change(select, { target: { value: "opencode/deepseek-v4.1-flash-free" } });
    expect(await screen.findByTestId("agent-consent")).toBeTruthy();
    expect((screen.getByTestId("agent-prompt") as HTMLTextAreaElement).disabled).toBe(true);
    expect(screen.getByTestId("agent-terms").textContent).toContain("no retention and no training");
    fireEvent.click(screen.getByTestId("agent-agree"));
    await waitFor(() =>
      expect(api.saveGuideSettings).toHaveBeenCalledWith({ opencode_hosted_consent: true }),
    );
  });

  it("a local model needs no consent", async () => {
    panel();
    fireEvent.click(screen.getByTestId("agent-start"));
    fireEvent.change(await screen.findByTestId("agent-model"), { target: { value: "ollama/qwen2.5:7b" } });
    expect(screen.queryByTestId("agent-consent")).toBeNull();
    expect(screen.getByTestId("agent-terms").textContent).toContain("nothing leaves it");
  });

  it("turns each file change into an approval card: allow once or refuse, never always", async () => {
    let emit: (e: AgentEvent) => void = () => undefined;
    let finish: () => void = () => undefined;
    api.agentStream.mockImplementation((_b: unknown, onEvent: (e: AgentEvent) => void) => {
      emit = onEvent;
      return new Promise<void>((resolve) => (finish = resolve));
    });
    panel({ ...STATUS, opencode_model: "ollama/qwen2.5:7b" });
    fireEvent.click(screen.getByTestId("agent-start"));
    const prompt = await screen.findByTestId("agent-prompt");
    fireEvent.change(prompt, { target: { value: "write helpers.py" } });
    fireEvent.click(screen.getByTestId("agent-send"));
    await waitFor(() => expect(api.agentStream).toHaveBeenCalled());
    expect(api.agentStream.mock.calls[0][0]).toMatchObject({
      ws: "ws1",
      model: "ollama/qwen2.5:7b",
      sharing: "metadata",
    });
    act(() =>
      emit({
        type: "permission",
        id: "p7",
        kind: "edit",
        title: "helpers.py",
        detail: { path: "helpers.py", content: "def f():\n    return 1\n" },
      }),
    );
    const card = screen.getByTestId("agent-permission");
    expect(card.textContent).toContain("helpers.py");
    expect(card.textContent).toContain("return 1");
    expect(card.textContent).not.toMatch(/always/i);
    fireEvent.click(screen.getByTestId("agent-allow"));
    await waitFor(() => expect(api.agentDecide).toHaveBeenCalledWith("ws1", "p7", true));
    expect(screen.getByTestId("agent-permission").textContent).toContain("Answered");
    act(() =>
      emit({
        type: "permission",
        id: "p8",
        kind: "execute",
        title: "python",
        detail: { command: "python helpers.py" },
      }),
    );
    expect(screen.getAllByTestId("agent-permission")[1].textContent).toContain("wants to run a command");
    fireEvent.click(screen.getByTestId("agent-refuse"));
    await waitFor(() => expect(api.agentDecide).toHaveBeenCalledWith("ws1", "p8", false));
    await act(async () => {
      emit({ type: "done", stop_reason: "end_turn" });
      finish();
    });
    expect(screen.getByText("Finished (end_turn).")).toBeTruthy();
  });
});
