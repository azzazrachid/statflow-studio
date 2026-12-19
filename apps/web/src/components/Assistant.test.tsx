import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import { api } from "../api/client";
import type { GuideResponse, GuideStreamEvent, NodeResult, ProviderStatus } from "../api/types";
import { MIN_HEIGHT, PRESETS, useDock } from "../store/dock";
import { useWorkflow, type FlowNode } from "../store/workflow";
import { Assistant, formatContext, splitNodeRefs } from "./Assistant";
import { collectIssues } from "./Dock";

const node = (id: string, params: Record<string, unknown> = {}): FlowNode => ({
  id,
  type: "statflow",
  position: { x: 0, y: 0 },
  data: { type: "io.read_csv", params },
});

const STATUS: ProviderStatus = {
  provider: "ollama",
  model: "qwen2.5:3b",
  leaves_machine: false,
  status: "connected",
  capabilities: { context_window: 32768, tools: true, structured: true },
  mode: "tools",
};

function response(message: string, extra: Partial<GuideResponse> = {}): GuideResponse {
  return {
    provider: "ollama",
    model: "qwen2.5:3b",
    message,
    note: "",
    plan: null,
    recommendation: null,
    actions: [],
    workflow: { nodes: [], edges: [] },
    needs_approval: false,
    ran: false,
    grounding: {
      checked: 0,
      ungrounded_before: [],
      ungrounded_after: [],
      regenerated: false,
      fallback: false,
    },
    pitfalls: [],
    latency_ms: 1,
    mode: "tools",
    error: null,
    privacy: {},
    ...extra,
  };
}

describe("assistant helpers", () => {
  it("links node ids in answers, never parts of other words", () => {
    expect(splitNodeRefs("See t_test_1 and read; not t_test_10x.", ["t_test_1", "read"])).toEqual([
      { text: "See " },
      { text: "t_test_1", node: "t_test_1" },
      { text: " and " },
      { text: "read", node: "read" },
      { text: "; not t_test_10x." },
    ]);
    expect(splitNodeRefs("nothing here", [])).toEqual([{ text: "nothing here" }]);
  });

  it("shows context windows as people read them", () => {
    expect(formatContext(32768)).toBe("32k");
    expect(formatContext(1000000)).toBe("977k");
    expect(formatContext(null)).toBeNull();
  });

  it("collects validation problems, run errors, warnings and stale nodes, errors first", () => {
    const nodes = [node("a", { x: 1 }), node("b")];
    const results: Record<string, NodeResult> = {
      b: {
        node_id: "b",
        status: "error",
        hash: null,
        duration_ms: 1,
        warnings: ["small sample"],
        error: { message: "Column missing", why: "", fix: "Pick another column", code: "x" },
        info: {},
      },
    };
    const issues = collectIssues(
      nodes,
      results,
      { a: JSON.stringify({ x: 0 }) },
      {
        a: [{ param: "x", code: "minimum", message: "Too small", severity: "warning", values: {} }],
      },
    );
    expect(issues.map((i) => [i.node, i.kind])).toEqual([
      ["b", "error"],
      ["a", "validation"],
      ["b", "warning"],
      ["a", "stale"],
    ]);
  });
});

describe("dock", () => {
  beforeEach(() => localStorage.clear());

  it("remembers size and state, and presets choose the tab and room", () => {
    const d = useDock.getState();
    d.setHeight(10);
    expect(useDock.getState().height).toBe(MIN_HEIGHT);
    d.applyPreset("analyst", 1000);
    expect(useDock.getState()).toMatchObject({ tab: PRESETS.analyst.tab, open: true, height: 340 });
    expect(JSON.parse(localStorage.getItem("statflow.dock")!)).toMatchObject({ tab: "results", height: 340 });
    d.toggle();
    expect(useDock.getState().open).toBe(false);
    d.focusAssistant();
    expect(useDock.getState()).toMatchObject({ open: true, tab: "assistant" });
  });
});

describe("assistant conversation", () => {
  beforeEach(() => {
    localStorage.clear();
    useWorkflow.setState({
      nodes: [node("read", { path: "sample://students.csv" })],
      edges: [],
      ui: {},
      manifests: {
        "io.read_csv": {
          id: "io.read_csv",
          name: "Read CSV",
          category: "io",
          inputs: [],
          outputs: [],
          parameters: [],
        } as never,
      },
    });
    vi.restoreAllMocks();
    vi.spyOn(api, "providerStatus").mockResolvedValue(STATUS);
    vi.spyOn(api, "providerModels").mockResolvedValue({ available: true, models: ["qwen2.5:3b"] });
  });

  it("streams checked text, sends the history and keeps the conversation when the provider changes", async () => {
    const calls: Parameters<typeof api.guideAskStream>[0][] = [];
    vi.spyOn(api, "guideAskStream").mockImplementation(async (body, onEvent) => {
      calls.push(body);
      const events: GuideStreamEvent[] = [
        { type: "start", turn_id: "x" },
        { type: "step", tool: "profile_data" },
        { type: "delta", text: "The data has read. " },
        { type: "done", result: response(`Answer ${calls.length} about read.`) },
      ];
      events.forEach(onEvent);
    });
    render(<Assistant onSettings={() => undefined} />);
    expect(await screen.findByTestId("context-window")).toHaveTextContent("32k");
    expect(screen.getByTestId("assistant-mode")).toHaveAttribute("data-mode", "tools");

    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: "First question" } });
    fireEvent.click(screen.getByTestId("guide-ask"));
    await waitFor(() => expect(screen.getByTestId("guide-message")).toHaveTextContent("Answer 1"));
    expect(screen.getByTestId("node-ref-read")).toBeInTheDocument();
    expect(calls[0].history).toEqual([]);
    expect(calls[0].sharing).toBe("metadata");

    // switching provider (here: to AI off) keeps what was said
    vi.spyOn(api, "providerStatus").mockResolvedValue({
      ...STATUS,
      provider: "off",
      status: "off",
      mode: "off",
    });
    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: "Second question" } });
    fireEvent.click(screen.getByTestId("guide-ask"));
    await waitFor(() => expect(screen.getByTestId("guide-message")).toHaveTextContent("Answer 2"));
    expect(calls[1].history).toEqual([
      { role: "user", content: "First question" },
      { role: "assistant", content: "Answer 1 about read." },
    ]);
    // not kept in the project unless asked
    expect(useWorkflow.getState().toProject().ui?.conversation).toBeUndefined();
    fireEvent.click(screen.getByTestId("keep-conversation"));
    expect((useWorkflow.getState().toProject().ui?.conversation as unknown[]).length).toBe(4);
  });

  it("stops a turn and offers the fix for a provider error", async () => {
    let release: () => void = () => undefined;
    vi.spyOn(api, "guideCancel").mockResolvedValue({ cancelled: true });
    vi.spyOn(api, "guideAskStream").mockImplementation(
      (_b, onEvent, signal) =>
        new Promise<void>((resolve) => {
          release = () => {
            onEvent({
              type: "done",
              result: response("Rules answer.", {
                provider: "off",
                error: { message: "Ollama is not reachable", code: "offline", fix: "open_settings" },
              }),
            });
            resolve();
          };
          signal?.addEventListener("abort", () => resolve());
        }),
    );
    const onSettings = vi.fn();
    render(<Assistant onSettings={onSettings} />);
    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: "Q" } });
    fireEvent.click(screen.getByTestId("guide-ask"));
    fireEvent.click(await screen.findByTestId("assistant-stop"));
    await waitFor(() => expect(api.guideCancel).toHaveBeenCalled());
    await waitFor(() => expect(screen.getByTestId("guide-ask")).toBeInTheDocument());

    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: "Again" } });
    fireEvent.click(screen.getByTestId("guide-ask"));
    await act(async () => release());
    expect(await screen.findByTestId("assistant-error")).toHaveAttribute("data-code", "offline");
    fireEvent.click(screen.getByTestId("assistant-fix"));
    expect(onSettings).toHaveBeenCalled();
  });

  it("asks before sharing rows and shows what was masked", async () => {
    vi.spyOn(api, "guideAskStream").mockImplementation(async (_b, onEvent) => {
      onEvent({
        type: "done",
        result: response("Done.", {
          privacy: { masked: { email: 2 }, hidden_columns: ["Nom"], instruction_like: [] },
        }),
      });
    });
    render(<Assistant onSettings={() => undefined} />);
    fireEvent.change(screen.getByTestId("sharing-select"), { target: { value: "sample" } });
    expect(useWorkflow.getState().ui.sharing).toBeUndefined();
    fireEvent.click(screen.getByTestId("sharing-allow"));
    expect(useWorkflow.getState().ui.sharing).toBe("sample");

    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: "Q" } });
    fireEvent.click(screen.getByTestId("guide-ask"));
    expect(await screen.findByTestId("privacy-note")).toHaveTextContent("emails: 2");
    expect(screen.getByTestId("privacy-note")).toHaveTextContent("Nom");
  });
});
