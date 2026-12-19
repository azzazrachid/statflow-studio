import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import "../i18n";
import { formatCell, previewToClipboard, TableView } from "./ResultView";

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

describe("previewToClipboard", () => {
  it("gives an HTML table for Word and tab-separated text for Excel", () => {
    const { html, text } = previewToClipboard({
      kind: "table",
      n_rows: 2,
      n_cols: 2,
      truncated: false,
      columns: [
        { name: "groupe", dtype: "object", kind: "categorical", missing: 0 },
        { name: "score", dtype: "float64", kind: "numeric", missing: 1 },
      ],
      rows: [
        ["A <b>", 12.345],
        ["B", null],
      ],
    });
    expect(text).toBe("groupe\tscore\nA <b>\t12.35\nB\t");
    expect(html).toContain("<th");
    expect(html).toContain("A &lt;b&gt;");
    expect(html.match(/<tr>/g)).toHaveLength(3);
  });
});
