import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import "../i18n";
import { EquivalenceBadge, linesFor } from "./CodeInspector";

describe("code inspector", () => {
  it("highlights only the lines of the parameter under the pointer", () => {
    const lines = { test_size: [8, 9], seed: [7] };
    expect(linesFor(lines, "test_size")).toEqual([8, 9]);
    expect(linesFor(lines, "penalty")).toEqual([]);
    expect(linesFor(lines, null)).toEqual([]);
    expect(linesFor(undefined, "seed")).toEqual([]);
  });

  it("shows the tested level, its tolerance and why it is not exact", () => {
    render(
      <EquivalenceBadge
        claim={{ level: "tolerance", tolerance: 1e-6, note: "glm() stops at its own tolerance." }}
        lang="r"
      />,
    );
    const badge = screen.getByTestId("equivalence-r");
    expect(badge).toHaveAttribute("data-level", "tolerance");
    expect(badge.textContent).toContain("R · Tolerance 0.000001");
    expect(badge.getAttribute("title")).toContain("glm() stops");
  });

  it("never claims more than was tested", () => {
    render(<EquivalenceBadge claim={{ level: "unverified" }} lang="python" />);
    expect(screen.getByTestId("equivalence-python").textContent).toContain("Not verified yet");
  });
});
