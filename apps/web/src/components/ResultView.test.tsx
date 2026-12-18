import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import "../i18n";
import { formatCell, TableView } from "./ResultView";

describe("formatCell", () => {
  it("formats numbers for reading, not for computing", () => {
    expect(formatCell(null)).toBe("—");
    expect(formatCell(300)).toBe("300");
    expect(formatCell(12.3456)).toBe("12.35");
    expect(formatCell(0.04321)).toBe("0.043");
    expect(formatCell(0.0000123)).toBe("1.23e-5");
    expect(formatCell(1234.56)).toBe("1234.6");
    expect(formatCell("Day")).toBe("Day");
  });
});

describe("TableView", () => {
  it("renders headers, cells and row count", () => {
    render(
      <TableView
        preview={{
          kind: "table",
          n_rows: 300,
          n_cols: 2,
          truncated: true,
          columns: [
            { name: "track", dtype: "object", kind: "categorical", missing: 0 },
            { name: "grade", dtype: "float64", kind: "numeric", missing: 1 },
          ],
          rows: [
            ["Day", 12.5],
            ["Online", null],
          ],
        }}
      />,
    );
    expect(screen.getByText("track")).toBeInTheDocument();
    expect(screen.getByText("12.50")).toBeInTheDocument();
    expect(screen.getByText(/300 rows × 2 columns/)).toBeInTheDocument();
  });
});
