import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import type { ChecksCardData, NodeResult, ReportOutline } from "../api/types";
import { useWorkflow, type FlowNode } from "../store/workflow";
import { ChecksCard } from "./ChecksCard";
import { addNode, defaultOutline, moveItem, ReportTab } from "./ReportTab";

const CARD: ChecksCardData = {
  node_id: "logit",
  method: "Logistic regression",
  title: "Checks",
  answer: "Checks for Logistic regression, computed on your data:",
  items: [
    { id: "events_per_variable", label: "Events per variable", status: "amber", detail: "6.2 per predictor" },
    { id: "separation", label: "Separation", status: "green", detail: "none" },
    {
      id: "independence",
      label: "Independence",
      status: "grey",
      detail: "cannot be checked",
      fix: "Name a cluster.",
    },
  ],
  counts: { green: 1, amber: 1, red: 0, grey: 1 },
  advisor: "The knowledge base lists logistic regression for this goal.",
  alternatives: [
    { name: "Penalised logistic regression", verified: false, available: true, because: "" },
    { name: "Firth regression", verified: false, available: false, because: "" },
  ],
  add: { intent: "add checks", changes: [], impact: "structural", valid: true, issues: [] } as never,
};

describe("checks card", () => {
  it("shows each computed check with its light, the alternatives' status, and changes nothing", () => {
    const onAdd = vi.fn();
    render(<ChecksCard data={CARD} onAdd={onAdd} />);
    const card = screen.getByTestId("checks-card");
    expect(card.dataset.amber).toBe("1");
    expect(screen.getByTestId("check-events_per_variable").dataset.status).toBe("amber");
    expect(screen.getByText(/Name a cluster/)).toBeTruthy();
    const alts = screen.getAllByTestId("check-alternative");
    expect(alts).toHaveLength(2);
    expect(alts[0].textContent).toMatch(/not in (the )?knowledge base/i);
    expect(screen.getByText(/Nothing was changed/i)).toBeTruthy();
    fireEvent.click(screen.getByTestId("checks-add"));
    expect(onAdd).toHaveBeenCalledOnce();
  });
});

describe("report outline", () => {
  it("adding a chosen result replaces 'all results' and never duplicates", () => {
    const o = defaultOutline();
    const r = o.sections.findIndex((s) => s.kind === "results");
    const once = addNode(o, r, "ttest");
    expect(once.sections[r].items).toEqual([{ type: "node", node_id: "ttest" }]);
    const twice = addNode(addNode(once, r, "anova"), r, "ttest");
    expect(twice.sections[r].items.map((i) => (i.type === "node" ? i.node_id : i.type))).toEqual([
      "anova",
      "ttest",
    ]);
    const disc = o.sections.findIndex((s) => s.kind === "discussion");
    expect(addNode(o, disc, "box").sections[r].items).toEqual([{ type: "auto" }]); // other sections untouched
    expect(moveItem(twice, r, 1, -1).sections[r].items[0]).toEqual({ type: "node", node_id: "ttest" });
    expect(moveItem(twice, r, 0, -1)).toEqual(twice);
  });
});

const n = (id: string, type: string): FlowNode => ({
  id,
  type: "statflow",
  position: { x: 0, y: 0 },
  data: { type, params: {}, label: id === "tt" ? "Tutoring t-test" : undefined },
});
const done = (kind: "report" | "chart"): NodeResult =>
  ({
    status: "done",
    outputs: { out: kind === "report" ? { kind: "report" } : { kind: "chart", spec: {} } },
  }) as never;

describe("report tab", () => {
  beforeEach(() => {
    useWorkflow.setState({
      nodes: [n("read", "io.read_csv"), n("tt", "stats.t_test_independent"), n("box", "viz.box_plot")],
      results: { tt: done("report"), box: done("chart") },
      ui: {},
    });
  });

  it("adds results from the keyboard, edits text and marks AI drafts until reviewed", () => {
    render(<ReportTab onExport={() => undefined} />);
    expect(screen.queryByTestId("report-source-read")).toBeNull(); // only results can be added
    fireEvent.click(screen.getByTestId("report-add-tt"));
    const outline = () => useWorkflow.getState().ui.report as ReportOutline;
    const results = outline().sections.find((s) => s.kind === "results")!;
    expect(results.items).toEqual([{ type: "node", node_id: "tt" }]);
    expect(screen.getByTestId("report-item-results-0").textContent).toContain("Tutoring t-test");
    fireEvent.click(screen.getByTestId("report-addtext-intro"));
    fireEvent.change(screen.getByLabelText(/Text for Introduction/), { target: { value: "Why tutoring." } });
    expect(outline().sections.find((s) => s.kind === "intro")!.items).toEqual([
      { type: "text", text: "Why tutoring." },
    ]);
    // an AI draft (as the draft button adds it) shows its badge until the author reviews it
    const o = outline();
    act(() =>
      useWorkflow.getState().setUi({
        report: {
          sections: o.sections.map((s) =>
            s.kind === "discussion"
              ? { ...s, items: [{ type: "text", text: "Draft.", ai: true, reviewed: false }] }
              : s,
          ),
        },
      }),
    );
    expect(screen.getByTestId("report-ai-badge").textContent).toMatch(/not reviewed/);
    fireEvent.click(screen.getByTestId("report-reviewed"));
    expect(screen.getByTestId("report-ai-badge").textContent).toMatch(/reviewed/);
    fireEvent.click(screen.getByTestId("report-reset"));
    expect(useWorkflow.getState().ui.report).toBeUndefined();
  });
});

describe("command palette order", () => {
  it("puts names that start with the query first", async () => {
    const { rank } = await import("./CommandPalette");
    expect(rank("logistic", "Logistic regression (yes/no outcome)")).toBe(0);
    expect(rank("logistic", "Check a logistic regression")).toBe(1);
    expect(rank("régression", "Check a logistic regression")).toBe(1); // accents do not matter
    expect(rank("gist", "Check a logistic regression")).toBe(2);
  });
});
