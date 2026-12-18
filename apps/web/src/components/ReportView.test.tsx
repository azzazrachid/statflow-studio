import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import "../i18n";
import type { ColumnInfo, Report } from "../api/types";
import { columnChoices, isVisible } from "./Inspector";
import { formatValue, ReportView, tableToCsv, tableToHtml } from "./ReportView";

const REPORT: Report = {
  kind: "report",
  title: "Compare two groups",
  method: "Welch two-sample t-test",
  answer: "Yes: students with tutoring scored higher.",
  explanation: "The difference is larger than chance would usually produce.",
  technical: "t(281.2) = 3.12, p = .002, d = 0.36",
  values: { t: 3.12, p: 0.002 },
  tables: [
    {
      title: "Group statistics",
      columns: [
        { key: "group", label: "Group", format: "text" },
        { key: "mean", label: "M", format: "num2" },
        { key: "p", label: "p", format: "p" },
      ],
      rows: [
        { group: "No", mean: 11.5, p: 0.0004 },
        { group: 'Yes, "often"', mean: 12.25, p: 0.2 },
      ],
      note: "Welch correction.",
    },
  ],
  assumptions: [
    { id: "normality", label: "Normality", status: "green", detail: "Shapiro–Wilk p > .05", fix: "" },
    {
      id: "outliers",
      label: "Extreme values",
      status: "red",
      detail: "3 extreme values",
      fix: "Check them.",
    },
  ],
  alternatives: [{ node: "stats.mann_whitney", label: "Mann–Whitney test", params: { outcome: "y" } }],
  warnings: [],
  citations: ["Welch, B. L. (1947). Biometrika, 34, 28–35."],
  charts: [],
};

describe("formatValue (APA)", () => {
  it("formats p-values, bounded statistics and percentages the APA way", () => {
    expect(formatValue(0.0004, "p")).toBe("< .001");
    expect(formatValue(0.0156, "p")).toBe(".016");
    expect(formatValue(-0.456, "bounded")).toBe("-.46");
    expect(formatValue(0.125, "pct")).toBe("12.5%");
    expect(formatValue(12, "int")).toBe("12");
    expect(formatValue(291, "df")).toBe("291");
    expect(formatValue(237.5412, "df")).toBe("237.54");
    expect(formatValue(3.14159, "num3")).toBe("3.142");
    expect(formatValue(null, "num2")).toBe("—");
    expect(formatValue(Number.NaN, "num2")).toBe("—");
    expect(formatValue("Day", "text")).toBe("Day");
  });
});

describe("table export", () => {
  it("CSV quotes cells that need it; HTML is an APA table with a note", () => {
    const tb = REPORT.tables[0];
    expect(tableToCsv(tb).split("\n")[2]).toBe('"Yes, ""often""",12.25,0.2');
    const html = tableToHtml(tb, 1);
    expect(html).toContain("<b>Table 1</b>");
    expect(html).toContain("&lt; .001");
    expect(html).toContain("<i>Note.</i> Welch correction.");
  });
});

describe("ReportView", () => {
  beforeEach(() => localStorage.clear());

  it("shows the answer, the explanation, assumption lights and alternatives", () => {
    render(<ReportView report={REPORT} dark={false} />);
    expect(screen.getByTestId("report-answer")).toHaveTextContent("tutoring scored higher");
    expect(screen.getByTestId("report-explanation")).toBeInTheDocument();
    expect(screen.getByText("Extreme values")).toBeInTheDocument();
    expect(screen.getByTestId("alt-stats.mann_whitney")).toHaveTextContent("Mann–Whitney");
    expect(screen.queryByTestId("report-technical")).not.toBeInTheDocument();
  });

  it("the explanation level hides or reveals layers and is remembered", () => {
    render(<ReportView report={REPORT} dark={false} />);
    fireEvent.click(screen.getByTestId("level-1"));
    expect(screen.queryByTestId("report-explanation")).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId("level-3"));
    expect(screen.getByTestId("report-technical")).toHaveTextContent("t(281.2) = 3.12");
    expect(screen.getByText("Group statistics")).toBeInTheDocument();
    expect(screen.getByText("< .001")).toBeInTheDocument();
    expect(localStorage.getItem("statflow.explanationLevel")).toBe("3");
  });
});

describe("inspector helpers", () => {
  it("visible_if accepts a value or a list of values", () => {
    const spec = { id: "mu", type: "number" as const, label: "mu", visible_if: { variant: ["student"] } };
    expect(isVisible(spec, { variant: "welch" })).toBe(false);
    expect(isVisible(spec, { variant: "student" })).toBe(true);
    expect(isVisible({ ...spec, visible_if: { trend: true } }, { trend: true })).toBe(true);
    expect(isVisible({ ...spec, visible_if: undefined }, {})).toBe(true);
  });

  it("categorical pickers also offer numeric codes with few distinct values", () => {
    const cols: ColumnInfo[] = [
      { name: "track", dtype: "str", kind: "categorical", missing: 0 },
      { name: "passed", dtype: "int64", kind: "numeric", missing: 0, levels: ["0", "1"] },
      { name: "age", dtype: "int64", kind: "numeric", missing: 0 },
    ];
    expect(columnChoices(cols, "categorical").map((c) => c.name)).toEqual(["track", "passed"]);
    expect(columnChoices(cols, "numeric").map((c) => c.name)).toEqual(["passed", "age"]);
    expect(columnChoices(cols, "any")).toHaveLength(3);
  });
});
