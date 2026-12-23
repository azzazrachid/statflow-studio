import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import "../i18n";

const api = vi.hoisted(() => ({
  hub: vi.fn(),
  hubDetail: vi.fn(),
  hubInstall: vi.fn(),
  hubUninstall: vi.fn(),
}));
vi.mock("../api/client", () => ({ api, ApiError: class extends Error {} }));

import { HubPanel } from "./HubPanel";

const WORKFLOW = {
  id: "compare_groups",
  title: "Compare two groups",
  description: "A two-group comparison.",
  category: "means",
  methods: ["t-test"],
  keywords: [],
  author: "StatFlow Studio",
  version: "1.0.0",
  min_app_version: "",
  example_data: "sample://students.csv",
  expected_outputs: ["Box plot"],
  badges: ["official"],
  installed: false,
  installed_at: "",
};
const INDEX = { workflows: [WORKFLOW], categories: ["means"], methods: ["t-test"] };

beforeEach(() => {
  localStorage.setItem("statflow.hubOpen", "1");
  api.hub.mockReset().mockResolvedValue(INDEX);
  api.hubDetail.mockReset().mockResolvedValue({
    workflow: WORKFLOW,
    project: {
      format: "statflow-project",
      format_version: 1,
      title: "Compare groups",
      workflow: { nodes: [], edges: [] },
      result_hashes: {},
      ui: {},
    },
    missing_nodes: [],
  });
  api.hubInstall
    .mockReset()
    .mockResolvedValue({ installed: true, workflow: { ...WORKFLOW, installed: true } });
});

it("browses the hub and installs a workflow", async () => {
  render(<HubPanel />);
  fireEvent.click(await screen.findByTestId("hub-compare_groups"));
  expect(await screen.findByText("A two-group comparison.")).toBeTruthy();
  fireEvent.click(screen.getByTestId("hub-install-compare_groups"));
  await waitFor(() => expect(api.hubInstall).toHaveBeenCalledWith("compare_groups"));
});
