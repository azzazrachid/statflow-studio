import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import "../i18n";
import type { Preview } from "../api/types";

const api = vi.hoisted(() => ({ dataEdit: vi.fn() }));
vi.mock("../api/client", () => ({ api, ApiError: class extends Error {} }));

import { EditableTable } from "./EditableTable";

const PREVIEW: Preview = {
  kind: "table",
  n_rows: 2,
  n_cols: 2,
  columns: [
    { name: "name", dtype: "object", kind: "categorical", missing: 0 },
    { name: "score", dtype: "float64", kind: "numeric", missing: 0 },
  ],
  rows: [
    ["a", 1],
    ["b", 2],
  ],
  truncated: false,
};

beforeEach(() => {
  api.dataEdit.mockReset().mockResolvedValue({
    path: "C:/data/edited.csv",
    changed: 1,
    node: { type: "io.read_csv", params: { path: "C:/data/edited.csv" } },
    preview: PREVIEW,
  });
});

it("edits a cell and saves it as a new node", async () => {
  render(<EditableTable preview={PREVIEW} nodeId="read" />);
  fireEvent.change(screen.getByLabelText("score 1"), { target: { value: "10" } });
  const save = screen.getByTestId("data-edit-save") as HTMLButtonElement;
  expect(save.disabled).toBe(false);
  fireEvent.click(save);
  await waitFor(() => expect(api.dataEdit).toHaveBeenCalled());
  const body = api.dataEdit.mock.calls[0][0] as {
    node_id: string;
    edits: Record<string, unknown>[];
  };
  expect(body.node_id).toBe("read");
  expect(body.edits).toEqual([{ op: "set", row: 0, column: "score", value: "10" }]);
});
