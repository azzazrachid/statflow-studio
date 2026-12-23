import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import { api } from "../api/client";
import type { ChangeSet, GuideResponse, GuideStreamEvent, NodeResult, ProviderStatus } from "../api/types";
import { MIN_HEIGHT, PRESETS, useDock } from "../store/dock";
import { useWorkflow, type FlowNode } from "../store/workflow";
import { Assistant, formatContext, splitNodeRefs } from "./Assistant";
import { collectIssues, countProblems } from "./Dock";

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

  it("lists an empty required setting as a choice to make, not a problem", () => {
    const results: Record<string, NodeResult> = {
      t: {
        node_id: "t",
        status: "error",
        hash: null,
        duration_ms: 1,
        warnings: [],
        error: { message: "Outcome is required", why: "", fix: "", code: "missing_parameter" },
        info: {},
      },
    };
    const issues = collectIssues(
      [node("t")],
      results,
      {},
      {
        t: [{ param: "outcome", code: "required", message: "Choose a value", severity: "error", values: {} }],
      },
    );
    // the run stopped only because the setting is empty: one item, marked as a choice to make
    expect(issues.map((i) => [i.kind, i.todo])).toEqual([["validation", true]]);
    expect(countProblems(issues)).toEqual({ problems: 0, todo: 1 });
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

describe("node interaction", () => {
  const HIST = {
    id: "viz.histogram",
    name: "Histogram",
    category: "viz",
    inputs: [],
    outputs: [],
    parameters: [
      { id: "column", type: "column", label: "Variable" },
      { id: "show_grid", type: "boolean", label: "Grid", default: true },
    ],
  };
  const hist = (id: string, column: string): FlowNode => ({
    id,
    type: "statflow",
    position: { x: 0, y: 0 },
    data: { type: "viz.histogram", params: { column } },
  });
  const changeSet = (impact: "cosmetic" | "data" = "cosmetic"): ChangeSet => ({
    valid: true,
    intent: "@hist_1 no grid",
    explanation: "",
    impact,
    actor: "parser",
    changes: [
      {
        op: "set",
        node_id: "hist_1",
        param: "show_grid",
        label: "Grid",
        from: true,
        to: false,
        impact,
        ok: true,
      },
    ],
    issues: [],
    downstream: impact === "data" ? ["hist_2"] : [],
    summary: {},
    extend: { nodes: ["hist_2"], changes: [{ node_id: "hist_2", param: "show_grid", to: false }] },
  });

  beforeEach(() => {
    localStorage.clear();
    useDock.setState({ autoCosmetic: false, pulse: [], highlight: null });
    useWorkflow.setState({
      nodes: [
        node("read", { path: "sample://students.csv" }),
        hist("hist_1", "final_grade"),
        hist("hist_2", "age"),
      ],
      edges: [],
      ui: {},
      past: [],
      future: [],
      manifests: {
        "io.read_csv": {
          id: "io.read_csv",
          name: "Read CSV",
          category: "io",
          inputs: [],
          outputs: [],
          parameters: [],
        },
        "viz.histogram": HIST,
      } as never,
    });
    vi.restoreAllMocks();
    vi.spyOn(api, "providerStatus").mockResolvedValue({
      ...STATUS,
      provider: "off",
      status: "off",
      mode: "off",
    });
    vi.spyOn(api, "providerModels").mockResolvedValue({ available: false, models: [] });
  });

  const askWith = async (result: GuideResponse, text = "@hist_1 no grid") => {
    vi.spyOn(api, "guideAskStream").mockImplementation(async (_b, onEvent) => {
      onEvent({ type: "done", result });
    });
    fireEvent.change(screen.getByTestId("guide-question"), { target: { value: text } });
    fireEvent.click(screen.getByTestId("guide-ask"));
  };

  it("applies a change set as one undoable step and reports it", async () => {
    render(<Assistant onSettings={() => undefined} />);
    await askWith(response("Here is the change.", { change_set: changeSet(), mode: "parser" }));
    expect(await screen.findByTestId("change-card")).toHaveAttribute("data-impact", "cosmetic");
    expect(screen.getByTestId("change-impact")).toHaveTextContent("Cosmetic");
    // nothing changes before Apply
    expect(useWorkflow.getState().nodes[1].data.params.show_grid).toBeUndefined();
    fireEvent.click(screen.getByTestId("change-apply"));
    const n = useWorkflow.getState().nodes[1];
    expect(n.data.params.show_grid).toBe(false);
    expect(n.data.provenance?.show_grid?.by).toBe("parser");
    expect(useWorkflow.getState().past.at(-1)).toMatchObject({
      label: "change:@hist_1 no grid",
      actor: "parser",
    });
    expect(useWorkflow.getState().nodes[2].data.params.show_grid).toBeUndefined(); // not the other one
    expect(screen.getByTestId("guide-message")).toHaveTextContent("Changed: Grid: true → false");
    // offered, never applied by itself
    expect(screen.getByTestId("change-extend")).toHaveTextContent("Histogram (age)");
    fireEvent.click(screen.getByTestId("change-undo"));
    expect(useWorkflow.getState().nodes[1].data.params.show_grid).toBeUndefined();
    expect(screen.getByTestId("change-card")).toHaveAttribute("data-status", "pending");
  });

  it("asks for confirmation before changing the data, and rejects cleanly", async () => {
    render(<Assistant onSettings={() => undefined} />);
    await askWith(response("Here is the change.", { change_set: changeSet("data") }));
    fireEvent.click(await screen.findByTestId("change-apply"));
    expect(screen.getByTestId("change-confirm-text")).toBeInTheDocument();
    expect(useWorkflow.getState().nodes[1].data.params.show_grid).toBeUndefined();
    fireEvent.click(screen.getByTestId("change-reject"));
    expect(screen.getByTestId("change-rejected")).toBeInTheDocument();
    expect(useWorkflow.getState().past).toHaveLength(0);
  });

  it("applies cosmetic changes directly when the user chose so", async () => {
    useDock.getState().setAutoCosmetic(true);
    render(<Assistant onSettings={() => undefined} />);
    await askWith(response("Here is the change.", { change_set: changeSet() }));
    expect(await screen.findByTestId("change-applied")).toBeInTheDocument();
    expect(useWorkflow.getState().nodes[1].data.params.show_grid).toBe(false);
  });

  it("edits a proposal and checks it again with the engine", async () => {
    const validate = vi.spyOn(api, "validateChanges").mockResolvedValue({
      ...changeSet(),
      changes: [{ ...changeSet().changes[0], to: true }],
    });
    render(<Assistant onSettings={() => undefined} />);
    await askWith(response("Here is the change.", { change_set: changeSet() }));
    fireEvent.click(await screen.findByTestId("change-edit"));
    fireEvent.change(screen.getByTestId("change-edit-show_grid"), { target: { value: "yes" } });
    fireEvent.click(screen.getByTestId("change-recheck"));
    await waitFor(() => expect(validate).toHaveBeenCalled());
    expect(validate.mock.calls[0][1].changes[0]).toMatchObject({ param: "show_grid", to: true });
    expect(validate.mock.calls[0][2]).toEqual(["hist_1"]); // only the nodes of the proposal
  });

  it("asks which node when a reference is ambiguous, then re-asks with the choice", async () => {
    render(<Assistant onSettings={() => undefined} />);
    await askWith(
      response("Which one do you mean by “@Histogram”?", {
        clarify: {
          phrase: "@Histogram",
          choices: [
            { id: "hist_1", type: "viz.histogram", label: "Histogram (final_grade)" },
            { id: "hist_2", type: "viz.histogram", label: "Histogram (age)" },
          ],
        },
      }),
      "@Histogram no grid",
    );
    const calls: string[] = [];
    vi.spyOn(api, "guideAskStream").mockImplementation(async (body, onEvent) => {
      calls.push(body.question);
      onEvent({ type: "done", result: response("Here is the change.", { change_set: changeSet() }) });
    });
    fireEvent.click(await screen.findByTestId("clarify-hist_2"));
    await waitFor(() => expect(calls).toEqual(["@hist_2 no grid"]));
  });

  it("completes @ mentions with node labels and inserts the stable id", async () => {
    render(<Assistant onSettings={() => undefined} />);
    const box = screen.getByTestId("guide-question") as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: "@hist", selectionStart: 5 } });
    const list = await screen.findByTestId("mention-list");
    expect(list).toHaveTextContent("Histogram (final_grade)");
    fireEvent.keyDown(box, { key: "ArrowDown" });
    expect(useDock.getState().highlight).toBe("hist_2");
    fireEvent.keyDown(box, { key: "Enter" });
    expect(box.value).toBe("@hist_2 ");
  });

  it("runs /undo from the assistant", async () => {
    const undo = vi.spyOn(useWorkflow.getState(), "undo");
    render(<Assistant onSettings={() => undefined} />);
    await askWith(response("Undoing the last change.", { command: "undo", provider: "off" }), "/undo");
    await waitFor(() => expect(undo).toHaveBeenCalled());
  });
});
