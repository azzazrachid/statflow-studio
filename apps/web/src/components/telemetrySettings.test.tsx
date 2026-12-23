import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import "../i18n";

const api = vi.hoisted(() => ({
  telemetrySettings: vi.fn(),
  setTelemetry: vi.fn(),
  telemetrySummary: vi.fn(),
  telemetryExport: vi.fn(),
  telemetryClear: vi.fn(),
}));
vi.mock("../api/client", () => ({ api, ApiError: class extends Error {} }));
vi.mock("../lib/platform", () => ({ downloadText: vi.fn() }));

import { TelemetrySettings } from "./TelemetrySettings";

beforeEach(() => {
  api.telemetrySettings.mockReset().mockResolvedValue({ enabled: false, events: 0, path: "x" });
  api.setTelemetry.mockReset().mockResolvedValue({ enabled: true });
  api.telemetrySummary.mockReset().mockResolvedValue({
    events: 0,
    days: 0,
    by_event: {},
    features: [],
    runs: 0,
    runs_with_errors: 0,
    node_errors: 0,
    median_time_to_first_value_ms: null,
  });
});

it("is off by default and can be turned on", async () => {
  render(<TelemetrySettings />);
  const toggle = (await screen.findByTestId("telemetry-toggle")) as HTMLInputElement;
  expect(toggle.checked).toBe(false);
  expect(screen.getByText("Nothing recorded yet.")).toBeTruthy();
  fireEvent.click(toggle);
  await waitFor(() => expect(api.setTelemetry).toHaveBeenCalledWith(true));
});
